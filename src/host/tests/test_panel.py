"""El panel por su API: la sesión entera con pedidos HTTP, y lo que tiene que rechazar."""

import asyncio
import contextlib
import json

import httpx
import pytest
from apoyo import DERECHO, BaseFalsa, muestras

from contratos import muestra
from host.config import Config
from host.panel import Difusor, crear
from host.sesion import Orquestador


@contextlib.asynccontextmanager
async def panel(datos, base=None):
    difusor = Difusor()
    host = Orquestador(Config("http://127.0.0.1:1", "clave", datos=datos), difusor)
    app = crear(host, difusor)
    async with app.router.lifespan_context(app):
        if base:
            host.base = base
            host.despachador.conectar(base.aplicar)
        transporte = httpx.ASGITransport(app)
        async with httpx.AsyncClient(transport=transporte, base_url="http://127.0.0.1:8000") as http:
            yield host, difusor, http


async def hasta(condicion, espera_s=10):
    async with asyncio.timeout(espera_s):
        while not condicion():
            await asyncio.sleep(0.01)


def test_una_sesion_entera_desde_el_navegador(tmp_path):
    async def main():
        base = BaseFalsa()
        async with panel(tmp_path, base) as (host, difusor, http):
            async def pedir(ruta, **cuerpo):
                r = await http.post(f"/api/{ruta}", json=cuerpo)
                assert r.status_code == 204, r.text

            assert [p["external_code"] for p in (await http.get("/api/pacientes")).json()] == ["SANO", "DERECHO"]
            with difusor.navegador() as cola:
                await pedir("conectar", fuente="sintetica", duracion_s=5, velocidad=20)
                await pedir("preparar", paciente=DERECHO, modo="operational", entorno="clinic")
                await pedir("calibrar", pose="sentado")
                await pedir("calibrar", pose="parado")
                await pedir("iniciar")
                await hasta(host.cintura.fuente.terminada.is_set)
                await pedir("cerrar")
                await asyncio.sleep(0.3)
                mensajes = [cola.get_nowait() for _ in range(cola.qsize())]
            tandas = [json.loads(m.raw_data) for m in mensajes if m.event == "datos"]
            assert sum(len(t["equipos"].get("insole_left", {}).get("t", [])) for t in tandas) == 500
            assert {e["tipo"] for t in tandas for e in t["eventos"]} == {"IC", "MS", "TO"}
            assert "punta" not in tandas[0]["equipos"]["waist"]
            ultimo = json.loads([m for m in mensajes if m.event == "estado"][-1].raw_data)
            assert (ultimo["fase"], ultimo["ultima"]["motivo"]) == (2, "normal")
            await host.despachador.vaciar(5)
            (s,) = base.filas("sessions")
            assert (s["mode"], s["environment"], s["reference_foot"]) == ("operational", "clinic", "right")
            (grabada,) = (await http.get("/api/grabaciones")).json()
            assert grabada["id"] == f"{DERECHO}/{s['id']}"
            await pedir("desconectar")
            await pedir("conectar", fuente="grabacion", grabacion=grabada["id"])
            assert host.estado()["fuente"].startswith("grabación")

    asyncio.run(main())


def test_lo_que_no_corresponde_vuelve_con_el_motivo(tmp_path):
    async def main():
        async with panel(tmp_path) as (host, _, http):
            async def motivo(esperado, ruta, **cuerpo):
                r = await http.post(f"/api/{ruta}", json=cuerpo)
                assert r.status_code == esperado, r.text
                return r.json()["detail"]

            assert "fase 0" in await motivo(409, "iniciar")
            assert "entrar a la base" in await motivo(409, "conectar", fuente="sintetica", duracion_s=5)
            assert "no responde" in await motivo(503, "entrar", usuario="a@b.c", clave="x")
            assert host.estado()["sin_base"]
            host.base = BaseFalsa()
            assert "falta elegir la grabación" in await motivo(409, "conectar", fuente="grabacion", grabacion="../../x")
            assert "lado afectado" in await motivo(409, "pacientes", codigo="X", cohorte="affected")
            await motivo(422, "conectar", fuente="otra")

    asyncio.run(main())


def test_no_atiende_a_otras_paginas(tmp_path):
    async def main():
        async with panel(tmp_path, BaseFalsa()) as (_, _, http):
            ajeno = {"origin": "https://otra.pagina"}
            assert (await http.post("/api/cerrar", headers=ajeno)).status_code == 403
            assert (await http.get("/api/pacientes", headers={"host": "otra.pagina"})).status_code == 400
            propio = {"origin": "http://127.0.0.1:8000"}
            assert (await http.get("/api/pacientes", headers=propio)).status_code == 200
            pagina = await http.get("/")
            assert pagina.status_code == 200 and "panel.js" in pagina.text
            assert pagina.headers["cache-control"] == "no-cache"

    asyncio.run(main())


def test_un_navegador_trabado_no_junta_sin_limite_ni_se_queda_con_un_estado_viejo():
    async def main():
        difusor = Difusor()
        tarea = asyncio.create_task(difusor.correr(lambda: {"fase": 7}))
        with difusor.navegador() as cola:
            for i in range(250):
                difusor.muestras(muestras(1, desde=i))
                difusor._repartir("datos", difusor._tanda())
            assert cola.qsize() <= 200
            await asyncio.sleep(0.5)
            assert any(cola.get_nowait().event == "estado" for _ in range(cola.qsize()))
        tarea.cancel()

    asyncio.run(main())


def test_un_valor_sin_leer_va_como_null():
    difusor = Difusor()
    a = muestras(3)
    a["ax"][1] = muestra.SIN_DATO
    with difusor.navegador():
        difusor.muestras(a)
        senales = difusor._tanda()["equipos"]["insole_left"]
    assert [v is None for v in senales["acel"]] == [False, True, False]
    assert senales["t"] == [5000, 5010, 5020]


@pytest.mark.parametrize("archivo", ["index.html", "panel.js", "panel.css"])
def test_no_pide_nada_a_internet(archivo):
    """Tiene que andar sin conexión, y ninguna página ajena se entera de que hay una sesión."""
    from host.panel import WEB

    texto = (WEB / archivo).read_text(encoding="utf-8")
    assert "http://" not in texto and "https://" not in texto
