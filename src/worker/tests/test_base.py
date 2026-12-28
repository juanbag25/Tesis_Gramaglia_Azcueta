"""De la base al notebook, con una sesión que grabó el host: la punta de llegada de la etapa 2 del plan."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import nbformat
import numpy as np
import pytest
from conftest import DURACION_S, PERDIDAS
from nbclient import NotebookClient
from test_notebooks import NOTEBOOKS

from contratos import muestra, sintetico
from contratos.crudo import ROLES
from worker import base as modulo
from worker.crudo import huecos


def test_se_lee_lo_mismo_que_se_genero(base, sesion):
    """Los números del generador, bit a bit, después de pasar por el host, la base y el storage."""
    verdad = sintetico.generar(sintetico.Parametros(duracion_s=DURACION_S, fraccion_perdidas=PERDIDAS))
    corrimientos = set()  # el host los graba con la cuenta de la cintura en ese momento
    for equipo, rol in ROLES.items():
        leido, generado = base.crudo(sesion, rol), verdad.muestras[equipo]
        for columna, valores in muestra.a_unidades_fisicas(generado).items():
            if columna != "t_device":
                assert np.array_equal(leido[columna], valores, equal_nan=True), (rol, columna)
        assert np.array_equal(np.diff(leido["seq"]), np.diff(generado["seq"].astype(np.int64)))
        assert 0 < huecos(leido)["faltan"].sum() == generado["seq"].max() + 1 - len(generado)
        corrimientos |= set((leido["t_device"] - generado["t_device"].astype(np.int64)).tolist())

    (corrimiento,) = corrimientos
    eventos = base.eventos(sesion)
    assert sorted(zip(eventos["foot"], eventos["stride_seq"], eventos["type"], eventos["t_device"])) == sorted(
        (e.pie, e.stride_seq, e.tipo, e.t_device + corrimiento) for e in verdad.eventos)

    zancadas = base.zancadas(sesion)
    ic = eventos[(eventos["type"] == "IC") & (eventos["foot"] == "left")]
    suyas = zancadas[zancadas["foot"] == "left"]
    assert suyas["started_at"].tolist() == ic.index.tolist()  # la base y la recta dan la misma hora
    assert suyas["ended_at"].tolist()[:-1] == ic.index.tolist()[1:]

    estado = base.estado(sesion)
    assert set(estado["device_role"]) == set(ROLES.values())
    assert estado["t_s"].between(0, DURACION_S + 2).all()


def test_la_sesion_recien_grabada_es_la_que_se_abre(base, sesion):
    assert base.sesion().id == sesion.id
    assert "sintética" in sesion.titulo
    fila = base.sesiones().loc[sesion.id]
    assert (fila["paciente"], fila["cierre"], fila["tramos"]) == ("SINTETICO-SANO", "normal", 3)
    with pytest.raises(LookupError, match="no hay ninguna sesión"):
        base.sesion(str(uuid4()))


@pytest.mark.parametrize("pagina", [1000, 5000])
def test_trae_todas_las_filas_aunque_la_api_corte_en_1000(base, sesion, admin, monkeypatch, pagina):
    monkeypatch.setattr(modulo, "PAGINA", pagina)
    antes, desde = len(base.estado(sesion)), 10**15  # más allá de cualquier reporte de verdad
    fila = {"session_id": sesion.id, "patient_id": sesion.fila["patient_id"], "session_started_at": sesion.inicio,
            "device_role": "waist", "time": sesion.inicio}
    try:
        admin.table("device_status").insert([{**fila, "t_device": desde + i} for i in range(1200)]).execute()
        t = base.estado(sesion)["t_device"]
        assert len(t) == antes + 1200
        assert t.tolist()[-1200:] == list(range(desde, desde + 1200))
    finally:
        admin.table("device_status").delete().eq("session_id", sesion.id).gte("t_device", desde).execute()


def test_un_tramo_que_falta_o_que_cambio_se_avisa(base, sesion, admin):
    (blob,) = [b for b in admin.table("raw_blobs").select("id, chunk_index, checksum, devices(role)")
               .eq("session_id", sesion.id).execute().data if b["devices"]["role"] == "waist"]

    def cambiar(**valores):
        admin.table("raw_blobs").update(valores).eq("id", blob["id"]).execute()

    try:
        cambiar(chunk_index=2)
        with pytest.warns(UserWarning, match="waist: .* tramos que faltan: 0, 1"):
            assert len(base.crudo(sesion, "waist")) > 5000
        cambiar(chunk_index=0, checksum="0" * 64)
        with pytest.raises(ValueError, match="no coincide su huella"):
            base.crudo(sesion, "waist")
    finally:
        cambiar(chunk_index=blob["chunk_index"], checksum=blob["checksum"])
    with pytest.raises(ValueError, match="equipo desconocido"):
        base.crudo(sesion, "left")


def test_una_sesion_que_quedo_sin_datos(base, sesion, admin):
    """Un cierre sucio puede dejar la sesión sin crudo: se lee igual, con las tablas vacías."""
    fila = {**sesion.fila, "id": str(uuid4()), "end_reason": "unclean"}
    admin.table("sessions").insert(fila).execute()
    try:
        vacia = base.sesion(fila["id"])
        with pytest.warns(UserWarning, match="tramos que faltan: 0"):
            assert base.crudo(vacia, "insole_left").empty
        for tabla, llena in ((base.eventos(vacia), base.eventos(sesion)), (base.estado(vacia), base.estado(sesion)),
                             (base.zancadas(vacia), base.zancadas(sesion))):
            assert tabla.empty and list(tabla.columns) == list(llena.columns)
        correr(vacia.id)
    finally:
        admin.table("sessions").delete().eq("id", fila["id"]).execute()


def test_los_notebooks_grafican_la_sesion(sesion):
    for nombre, celdas in correr(sesion.id).items():
        salidas = [s for c in celdas for s in c.get("outputs", [])]
        assert any("image/png" in s.get("data", {}) for s in salidas), f"{nombre} no graficó nada"
        assert not [s["text"] for s in salidas if s.get("name") == "stderr"], nombre


def correr(session_id):
    """Los tres a la vez, cada uno en su kernel. Si una celda falla, nbclient levanta su error."""
    def uno(ruta):
        notebook = nbformat.read(ruta, as_version=4)
        for celda in notebook.cells:
            if "parametros" in celda.metadata.get("tags", []):
                celda.source += f"\nSESION = {session_id!r}"
        NotebookClient(notebook, timeout=90, kernel_name="python3").execute()
        return ruta.stem, notebook.cells

    with ThreadPoolExecutor() as hilos:
        return dict(hilos.map(uno, NOTEBOOKS))
