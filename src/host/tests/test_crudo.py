"""El crudo a Parquet por tramos (ADR-055)."""

import hashlib

import numpy as np
import pyarrow.parquet as pq
import pytest
from apoyo import muestras

from contratos import crudo, muestra
from host.crudo import EscritorCrudo, leer


def escritor(carpeta, segundos=3.0):
    return EscritorCrudo(carpeta, "paciente", "sesion", "insole_left", "1.0.0", round(segundos * 1e6))


def de_a_cuatro(e, todas):
    return [t for i in range(0, len(todas), 4) if (t := e.agregar(todas[i : i + 4]))]


def test_los_tramos_juntos_son_lo_que_llego(tmp_path):
    todas, e = muestras(1000), escritor(tmp_path)
    tramos = [*de_a_cuatro(e, todas), e.cerrar()]
    assert [(t.numero, t.filas) for t in tramos] == [(0, 300), (1, 300), (2, 300), (3, 100)]
    assert np.concatenate([leer(tmp_path / t.ruta) for t in tramos]).tobytes() == todas.tobytes()
    assert e.cerrar() is None


def test_cada_archivo_dice_que_es(tmp_path):
    e = escritor(tmp_path)
    e.agregar(muestras(50, desde=100))
    tramo = e.cerrar()
    archivo = tmp_path / tramo.ruta
    assert tramo.ruta == "raw/paciente/sesion/insole_left/samples/00000.parquet"
    assert tramo.sha256 == hashlib.sha256(archivo.read_bytes()).hexdigest()
    esquema = pq.read_schema(archivo)
    assert esquema.names == list(muestra.COLUMNAS)
    m = crudo.Metadatos.del_pie(esquema.metadata)
    assert (m.session_id, m.equipo, m.tramo, m.seq, m.firmware) == ("sesion", "insole_left", 0, (100, 149), "1.0.0")
    assert m.escalas == muestra.ESCALAS


def test_un_hueco_largo_no_deja_tramos_vacios(tmp_path):
    todas = np.concatenate([muestras(100), muestras(100, desde=1000)])  # faltan 9 s: tres tramos enteros
    e = escritor(tmp_path)
    tramos = [*de_a_cuatro(e, todas), e.cerrar()]
    assert [(t.numero, t.filas) for t in tramos] == [(0, 100), (1, 100)]


def test_si_el_disco_falla_se_guarda_despues(tmp_path, monkeypatch):
    todas, e = muestras(400), escritor(tmp_path)
    original, fallas = pq.write_table, iter([True, True])

    def a_veces(*args, **kwargs):
        if next(fallas, False):
            raise OSError("disco lleno")
        original(*args, **kwargs)

    monkeypatch.setattr(pq, "write_table", a_veces)
    tramos = []
    for i in range(0, 400, 4):
        try:
            tramos.append(e.agregar(todas[i : i + 4]))
        except OSError:
            tramos.append("falló")
    assert tramos.count("falló") == 2
    tramos = [t for t in tramos if t not in (None, "falló")] + [e.cerrar()]
    assert np.concatenate([leer(tmp_path / t.ruta) for t in tramos]).tobytes() == todas.tobytes()


@pytest.mark.parametrize("n", [1, 3])
def test_tramos_de_pocas_muestras(tmp_path, n):
    e = escritor(tmp_path)
    e.agregar(muestras(n))
    assert e.cerrar().filas == n
