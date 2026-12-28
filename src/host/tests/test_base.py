"""De punta a punta contra la base local: es el «listo cuando» de la etapa 2 del plan."""

import asyncio
import hashlib
import time
from dataclasses import replace

import pytest
from apoyo import hasta_grabar

from contratos import sintetico
from contratos.hora import de_fecha
from host.base import CLAVES, Base
from host.cola import Operacion, Rechazada
from host.reproduccion import CinturaSimulada, Grabacion
from host.sesion import Orquestador


@pytest.fixture(scope="module")
def marcha():
    return Grabacion.sintetica(sintetico.Parametros(duracion_s=20.0, fraccion_perdidas=0.01))


@pytest.fixture
def config(entorno, tmp_path):
    return replace(entorno, datos=tmp_path)


def todo(admin, tabla, sesion):
    """Todas las filas de la sesión, de a páginas: la API corta en 1000."""
    columna, orden = ("id" if tabla == "sessions" else "session_id"), CLAVES[tabla].split(",")
    filas = []
    while True:
        consulta = admin.table(tabla).select("*").eq(columna, sesion)
        for c in orden:
            consulta = consulta.order(c)
        pagina = consulta.range(len(filas), len(filas) + 999).execute().data
        filas += pagina
        if len(pagina) < 1000:
            return filas


def test_la_cadena_completa_y_reenviar_no_duplica(config, admin, paciente, marcha):
    async def grabar():
        host = Orquestador(config, tramo_s=8.0)
        await host.arrancar()
        aplicadas, aplicar = [], host.base.aplicar

        async def anotar(operacion):
            await aplicar(operacion)
            aplicadas.append(operacion)

        host.despachador.conectar(anotar)
        cintura = CinturaSimulada(marcha, velocidad=None, deriva_ppm=20.0)
        sesion = await hasta_grabar(host, cintura, paciente)
        await cintura.terminada.wait()
        await host.cerrar()
        assert await host.despachador.vaciar(60)
        assert host.cola.cuenta() == (0, 0)
        mandadas = {rol: c for rol, c in host.ultima["muestras"].items()}

        tablas = [t for t in CLAVES if t != "devices"]
        antes = {t: todo(admin, t, sesion) for t in tablas}
        for operacion in aplicadas:  # el mismo lote otra vez, entero
            await aplicar(operacion)
        assert {t: todo(admin, t, sesion) for t in tablas} == antes
        await host.apagar()
        return antes, mandadas

    base, mandadas = asyncio.run(grabar())
    (s,) = base["sessions"]
    assert (s["patient_id"], s["end_reason"], s["reference_foot"]) == (paciente, "normal", "right")
    assert de_fecha(s["ended_at"]) - de_fecha(s["started_at"]) == pytest.approx(20e6, abs=0.3e6)
    assert s["clock_t0_device"] > 0 and s["clock_t0_utc"]

    verdad = {(e.pie, e.stride_seq, e.tipo) for e in marcha.sesion.eventos}
    assert {(e["foot"], e["stride_seq"], e["type"]) for e in base["gait_events"]} == verdad
    assert {(z["foot"], z["stride_seq"]) for z in base["strides"]} == {(p, n) for p, n, _ in verdad}
    assert sum(z["ended_at"] is None for z in base["strides"]) == 2  # la última de cada pie

    equipos = {d["id"]: d["role"] for d in admin.table("devices").select("id, role").execute().data}
    for rol, n in mandadas.items():
        tramos = [t for t in base["raw_blobs"] if equipos[t["device_id"]] == rol]
        assert [t["chunk_index"] for t in tramos] == [0, 1, 2]
        assert sum(t["n_samples"] for t in tramos) == n
        for t in tramos:
            guardado = admin.storage.from_("raw").download(t["storage_url"].removeprefix("raw/"))
            assert hashlib.sha256(guardado).hexdigest() == t["checksum"]
            assert guardado == (config.datos / t["storage_url"]).read_bytes()
    assert {e["device_role"] for e in base["device_status"]} == set(mandadas)


def test_la_sesion_que_quedo_abierta_se_cierra_al_arrancar(config, admin, paciente, marcha):
    async def main():
        host = Orquestador(config)
        await host.arrancar()
        cintura = CinturaSimulada(marcha, velocidad=None)
        sesion = await hasta_grabar(host, cintura, paciente)
        fin = cintura.ahora_us() + 9e6
        while cintura.ahora_us() < fin:
            await asyncio.sleep(0)
        for tarea in host._tareas:  # se cae el programa
            tarea.cancel()
        await cintura.cerrar()
        host.cola.cerrar()

        otro = Orquestador(config)
        await otro.arrancar()
        assert otro.sucias == 1
        assert await otro.despachador.vaciar(30)
        assert otro.cola.cuenta() == (0, 0)
        await otro.apagar()
        return sesion

    sesion = asyncio.run(main())
    (s,) = todo(admin, "sessions", sesion)
    assert s["end_reason"] == "unclean"
    assert de_fecha(s["ended_at"]) - de_fecha(s["started_at"]) == pytest.approx(8e6, abs=1.2e6)
    assert todo(admin, "strides", sesion)


def test_lo_que_la_base_rechaza_se_aparta(config, paciente):
    zancada = {"session_id": paciente, "patient_id": paciente, "session_started_at": "2026-12-27T00:00:00+00:00",
               "foot": "left", "stride_seq": 1, "device_id": paciente, "started_at": "2026-12-27T00:00:00+00:00"}

    async def main():
        host = Orquestador(config)
        await host.arrancar()
        host.cola.agregar([
            Operacion("upsert", "strides", [zancada]),  # de una sesión que no existe
            Operacion("actualizar", "sessions", {"id": paciente, "valores": {"end_reason": "normal"}}),
            Operacion("subir", "raw/no/esta.parquet", str(config.datos / "no_esta")),
        ])
        host.despachador.avisar()
        assert await host.despachador.vaciar(20)
        assert host.cola.cuenta() == (0, 3)
        fk, inexistente, archivo = host.cola.errores()
        assert "23503" in fk and "no existe" in inexistente and "falta el archivo" in archivo
        with pytest.raises(Rechazada, match="ya hay un paciente con el código SINTETICO-SANO"):
            await host.base.crear_paciente("SINTETICO-SANO", "healthy")
        await host.apagar()

    asyncio.run(main())


def test_el_permiso_se_renueva_solo(config):
    """Vale una hora, y una sesión puede durar más."""
    async def main():
        base = await Base.entrar(config, config.usuario, config.clave)
        auth = base._cliente.auth
        vencida = await auth.get_session()
        await auth._save_session(vencida.model_copy(update={"expires_at": round(time.time()) - 60}))
        await asyncio.sleep(1.1)  # dos permisos del mismo segundo salen iguales
        assert len(await base.pacientes()) >= 3
        nueva = await auth.get_session()
        assert nueva.access_token != vencida.access_token
        assert base._cliente.options.headers["Authorization"] == f"Bearer {nueva.access_token}"
        await base.salir()

    asyncio.run(main())


def test_no_poder_entrar_dice_por_que(config):
    with pytest.raises(PermissionError, match="no se pudo entrar"):
        asyncio.run(Base.entrar(config, config.usuario, "otra-clave"))
    with pytest.raises(ConnectionError, match="no responde"):
        asyncio.run(Base.entrar(replace(config, url="http://127.0.0.1:9"), config.usuario, config.clave))
