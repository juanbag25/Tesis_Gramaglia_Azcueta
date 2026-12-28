"""El lector del crudo, sin base: tramos armados acá, con el mismo pie que les pone el host."""

import io

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from contratos import muestra, sintetico
from contratos.crudo import Metadatos
from contratos.hora import Recta, a_fecha
from contratos.muestra import Equipo
from worker import crudo
from worker.base import Sesion

RECTA = Recta(t0_device=5_000_000, t0_utc_us=1_800_000_000_000_000, deriva_ppm=20.0)
SESION = Sesion("s", "PRUEBA", a_fecha(RECTA.t0_utc_us).isoformat(), RECTA, {"notes": None})


@pytest.fixture(scope="module")
def filas():
    parametros = sintetico.Parametros(duracion_s=10.0, fraccion_perdidas=0.05)
    return sintetico.generar(parametros).muestras[Equipo.PLANTILLA_IZQUIERDA]


def archivo(filas, numero=0, equipo="insole_left", **otros):
    metadatos = Metadatos("s", equipo, numero, (int(filas["seq"].min()), int(filas["seq"].max())), **otros)
    tabla = pa.table({c: np.ascontiguousarray(filas[c]) for c in muestra.COLUMNAS})
    salida = io.BytesIO()
    pq.write_table(tabla.replace_schema_metadata(metadatos.a_pie()), salida, compression="zstd")
    return salida.getvalue()


def test_junta_los_tramos_en_orden_y_sin_repetidas(filas):
    filas = filas.copy()
    filas["ax"][7] = muestra.SIN_DATO
    a, b, c = (archivo(parte, n) for n, parte in enumerate(np.array_split(filas, 3)))
    tabla = crudo.juntar(crudo.leer(t) for t in (c, a, b, a))
    assert tabla["seq"].tolist() == filas["seq"].tolist()
    assert tabla["t_device"].tolist() == filas["t_device"].tolist()
    for columna, valores in muestra.a_unidades_fisicas(filas).items():
        assert np.array_equal(tabla[columna], valores, equal_nan=True), columna
    assert np.isnan(tabla["ax"][7])


def test_lee_de_una_carpeta(filas, tmp_path):
    (tmp_path / "00000.parquet").write_bytes(archivo(filas))
    metadatos, leidas = crudo.leer(tmp_path / "00000.parquet")
    assert (metadatos.equipo, metadatos.tramo) == ("insole_left", 0)
    assert np.array_equal(leidas, filas)


def test_las_escalas_salen_del_archivo(filas):
    """Si un firmware nuevo cambia una escala, lo que ya está grabado se sigue leyendo bien."""
    otras = {**muestra.ESCALAS, "gy": (0.5, "deg/s")}
    tabla = crudo.juntar([crudo.leer(archivo(filas, escalas=otras))])
    assert np.allclose(tabla["gy"], filas["gy"] * 0.5)
    assert np.allclose(tabla["gz"], filas["gz"] * 0.1)


def test_pone_la_hora_con_la_recta_de_la_sesion(filas):
    tabla = SESION.ubicar(crudo.juntar([crudo.leer(archivo(filas))]))
    assert tabla.index[-1].to_pydatetime() == RECTA.a_fecha(int(filas["t_device"][-1]))
    segundos = (int(filas["t_device"][-1]) - RECTA.t0_device) / 1e6
    assert tabla["t_s"].iloc[-1] == pytest.approx(segundos * (1 + 20e-6), abs=1e-6)


def test_lo_que_se_perdio_se_ve_y_no_se_inventa(filas):
    tabla = SESION.ubicar(crudo.juntar([crudo.leer(archivo(filas))]))
    faltan = sorted(set(range(filas["seq"][0], filas["seq"][-1] + 1)) - set(filas["seq"].tolist()))
    assert len(faltan) > 20
    cortes = crudo.huecos(tabla)
    assert [n for c in cortes.itertuples() for n in range(c.seq, c.seq + c.faltan)] == faltan

    completa = crudo.con_huecos(tabla)
    vacias = completa["t_device"].isna()
    assert completa["seq"][vacias].tolist() == faltan
    assert completa.loc[vacias, ["ax", "gy", "fsr1"]].isna().all(axis=None)
    assert np.allclose(np.diff(completa["t_s"]), 0.01, atol=1e-5)


def test_un_equipo_sin_crudo_da_una_tabla_vacia(filas):
    vacia, llena = crudo.juntar([]), crudo.juntar([crudo.leer(archivo(filas))])
    pd.testing.assert_series_equal(vacia.dtypes, llena.dtypes)
    vacia = SESION.ubicar(vacia)
    assert crudo.huecos(vacia).empty and crudo.con_huecos(vacia).empty


def test_no_mezcla_equipos_ni_lee_cualquier_archivo(filas):
    with pytest.raises(ValueError, match="distintos"):
        crudo.juntar(crudo.leer(archivo(filas, equipo=e)) for e in ("insole_left", "insole_right"))
    ajeno = io.BytesIO()
    pq.write_table(pa.table({"seq": [1]}), ajeno)
    with pytest.raises(ValueError, match="metadatos"):
        crudo.leer(ajeno.getvalue())
