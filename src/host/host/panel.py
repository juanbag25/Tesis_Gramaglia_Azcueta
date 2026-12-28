"""El panel: la interfaz del operador, servida en esta computadora (ADR-033).

El navegador recibe todo por un solo canal de eventos, /api/vivo: el estado cada vez que cambia y,
de a tandas, las muestras y los eventos de la marcha. Los pedidos son las operaciones del
Orquestador; lo que ahora no corresponde vuelve con el motivo, para mostrarlo donde se apretó.

Escucha sólo en 127.0.0.1 y no acepta pedidos de otras páginas: del otro lado hay datos de salud.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator, Callable, Iterator
from pathlib import Path
from typing import Any, Literal

import numpy as np
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from contratos import crudo, muestra
from host import config
from host.cintura import ComandoRechazado
from host.cola import Rechazada, Reintentable
from host.fuente import Fuente
from host.fuente_ble import CinturaBLE
from host.reproduccion import CinturaSimulada, Grabacion
from host.sesion import FueraDeLugar, Orquestador

WEB = Path(__file__).parent / "web"
TANDA_S = 0.05
ESTADO_S = 0.2  # el estado no se manda más seguido que esto

# Qué código HTTP le toca a cada motivo. El navegador muestra el texto tal cual.
ERRORES = {
    FueraDeLugar: 409, ComandoRechazado: 409, Rechazada: 409, FileNotFoundError: 409,
    PermissionError: 401, ConnectionError: 503, Reintentable: 503, TimeoutError: 504,
}


class Difusor:
    """El Oyente del orquestador: junta lo que pasa y lo reparte entre los navegadores abiertos."""

    def __init__(self) -> None:
        self._navegadores: set[asyncio.Queue[ServerSentEvent]] = set()
        self._muestras: list[np.ndarray] = []
        self._eventos: list[dict[str, Any]] = []
        self._hay_cambio = False

    def cambio(self) -> None:
        self._hay_cambio = True

    def muestras(self, arreglo: np.ndarray) -> None:
        if self._navegadores:
            self._muestras.append(arreglo)

    def evento(self, fila: dict[str, Any]) -> None:
        if self._navegadores:
            self._eventos.append(fila)

    @contextlib.contextmanager
    def navegador(self) -> Iterator[asyncio.Queue[ServerSentEvent]]:
        cola: asyncio.Queue[ServerSentEvent] = asyncio.Queue(maxsize=200)
        self._navegadores.add(cola)
        try:
            yield cola
        finally:
            self._navegadores.discard(cola)

    async def correr(self, estado: Callable[[], dict[str, Any]]) -> None:
        falta = 0.0
        while True:
            await asyncio.sleep(TANDA_S)
            falta -= TANDA_S
            if self._muestras or self._eventos:
                self._repartir("datos", self._tanda())
            if self._hay_cambio and falta <= 0:
                self._hay_cambio, falta = False, ESTADO_S
                self._repartir("estado", estado())

    def _repartir(self, que: str, datos: dict[str, Any]) -> None:
        mensaje = ServerSentEvent(event=que, raw_data=json.dumps(datos, ensure_ascii=False))
        for cola in self._navegadores:
            if cola.full():  # un navegador trabado: se saltea lo viejo y recibe el estado de nuevo
                while not cola.empty():
                    cola.get_nowait()
                self._hay_cambio = True
            cola.put_nowait(mensaje)

    def _tanda(self) -> dict[str, Any]:
        equipos = {}
        if self._muestras:
            filas = np.concatenate(self._muestras)
            for equipo, rol in crudo.ROLES.items():
                propias = filas[filas["device_id"] == equipo]
                if len(propias):
                    equipos[rol] = _senales(propias, con_fsr=rol != "waist")
        eventos = [{"t": e["t_device"] // 1000, "pie": e["foot"], "tipo": e["type"], "zancada": e["stride_seq"],
                    "confianza": e["confidence"], "marcas": e["flags"], "hora": e["time"]} for e in self._eventos]
        self._muestras, self._eventos = [], []
        return {"equipos": equipos, "eventos": eventos}


def _senales(filas: np.ndarray, con_fsr: bool) -> dict[str, list]:
    """Lo que se dibuja: t en ms de la cuenta de la cintura, los FSR en cuentas y el módulo de la
    aceleración en g. Un valor que el equipo no pudo leer va como null."""
    fisicas = muestra.a_unidades_fisicas(filas)
    modulo = np.sqrt(fisicas["ax"] ** 2 + fisicas["ay"] ** 2 + fisicas["az"] ** 2)
    senales = {"t": (filas["t_device"] // 1000).tolist(),
               "acel": [None if np.isnan(v) else round(float(v), 3) for v in modulo]}
    if con_fsr:
        senales |= {"punta": fisicas["fsr1"].round().astype(int).tolist(),
                    "talon": fisicas["fsr2"].round().astype(int).tolist()}
    return senales


class Entrada(BaseModel):
    usuario: str = ""
    clave: str = Field(default="", repr=False)


class PacienteNuevo(BaseModel):
    codigo: str = Field(min_length=1, max_length=40)
    cohorte: Literal["healthy", "affected"]
    lado: Literal["left", "right"] | None = None
    nacimiento: int | None = None
    sexo: str | None = None


class Conexion(BaseModel):
    fuente: Literal["ble", "sintetica", "grabacion"]
    duracion_s: float = Field(default=120, ge=5, le=3600)
    perdidas: float = Field(default=0, ge=0, le=0.5)
    sin_cruce: Literal["left", "right"] | None = None
    velocidad: float = Field(default=1, ge=0.1, le=20)
    grabacion: str = ""


class Preparacion(BaseModel):
    paciente: str
    modo: Literal["exploratory", "operational", "edge"]
    entorno: Literal["lab", "clinic", "home"] = "lab"


class Pose(BaseModel):
    pose: Literal["sentado", "parado"]


def crear(host: Orquestador, difusor: Difusor) -> FastAPI:
    @contextlib.asynccontextmanager
    async def vida(_: FastAPI) -> AsyncIterator[None]:
        reparto = asyncio.create_task(difusor.correr(host.estado))
        await host.arrancar()
        yield
        await host.apagar()
        reparto.cancel()

    app = FastAPI(title="Host de marcha", lifespan=vida, docs_url=None, redoc_url=None, openapi_url=None)

    async def con_motivo(_: Request, e: Exception) -> JSONResponse:
        codigo = next(c for tipo, c in ERRORES.items() if isinstance(e, tipo))
        return JSONResponse({"detail": str(e)}, codigo)

    for tipo in ERRORES:
        app.add_exception_handler(tipo, con_motivo)

    @app.middleware("http")
    async def solo_desde_aca(pedido: Request, seguir: Callable) -> Any:
        origen = pedido.headers.get("origin")
        if origen and origen != f"{pedido.url.scheme}://{pedido.headers.get('host')}":
            return JSONResponse({"detail": "pedido de otra página"}, 403)
        respuesta = await seguir(pedido)
        respuesta.headers["Cache-Control"] = "no-cache"  # después de actualizar el host, nada viejo
        return respuesta

    # Con un nombre ajeno en Host, una página de internet podría hacerse pasar por ésta.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    def base() -> Any:
        if host.base is None:
            raise FueraDeLugar("primero hay que entrar a la base")
        return host.base

    def grabaciones() -> dict[str, Path]:
        """Las sesiones guardadas en esta computadora, de la más nueva a la más vieja."""
        raiz = host.config.datos / crudo.BUCKET
        carpetas = [c for c in raiz.glob("*/*") if all((c / rol).is_dir() for rol in crudo.ROLES.values())]
        carpetas.sort(key=lambda c: c.stat().st_mtime, reverse=True)
        return {f"{c.parent.name}/{c.name}": c for c in carpetas}

    @app.get("/api/vivo", response_class=EventSourceResponse)
    async def vivo() -> AsyncIterator[ServerSentEvent]:
        with difusor.navegador() as cola:
            yield ServerSentEvent(event="estado", raw_data=json.dumps(host.estado(), ensure_ascii=False))
            while True:
                yield await cola.get()

    @app.post("/api/entrar", status_code=204)
    async def entrar(datos: Entrada) -> None:
        await host.entrar(datos.usuario, datos.clave)

    @app.get("/api/pacientes")
    async def pacientes() -> list[dict[str, Any]]:
        return await base().pacientes()

    @app.post("/api/pacientes")
    async def paciente_nuevo(p: PacienteNuevo) -> dict[str, str]:
        if (p.cohorte == "affected") != (p.lado is not None):
            raise FueraDeLugar("el lado afectado va si, y sólo si, el paciente es afectado")
        return {"id": await base().crear_paciente(p.codigo.strip(), p.cohorte, p.lado, p.nacimiento, p.sexo)}

    @app.get("/api/grabaciones")
    async def lista_de_grabaciones() -> list[dict[str, Any]]:
        return [{"id": id_, "paciente": c.parent.name, "fecha": c.stat().st_mtime}
                for id_, c in list(grabaciones().items())[:30]]

    @app.post("/api/conectar", status_code=204)
    async def conectar(c: Conexion) -> None:
        fuente: Fuente
        if c.fuente == "ble":
            fuente = CinturaBLE()
        elif c.fuente == "sintetica":
            marcha = await asyncio.to_thread(Grabacion.de_marcha, c.duracion_s, c.perdidas, c.sin_cruce)
            fuente = CinturaSimulada(marcha, c.velocidad)
        else:
            if (carpeta := grabaciones().get(c.grabacion)) is None:
                raise FueraDeLugar("falta elegir la grabación")
            fuente = CinturaSimulada(await asyncio.to_thread(Grabacion.de_tramos, carpeta), c.velocidad)
        await host.conectar(fuente)

    @app.post("/api/desconectar", status_code=204)
    async def desconectar() -> None:
        await host.desconectar()

    @app.post("/api/preparar", status_code=204)
    async def preparar(p: Preparacion) -> None:
        await host.preparar(p.paciente, p.modo, p.entorno)

    @app.post("/api/calibrar", status_code=204)
    async def calibrar(p: Pose) -> None:
        await host.calibrar(p.pose)

    @app.post("/api/iniciar", status_code=204)
    async def iniciar() -> None:
        await host.iniciar()

    @app.post("/api/cerrar", status_code=204)
    async def cerrar() -> None:
        await host.cerrar()

    @app.post("/api/reintentar", status_code=204)
    async def reintentar() -> None:
        host.cola.reintentar_apartadas()
        host.despachador.avisar()
        difusor.cambio()

    app.mount("/", StaticFiles(directory=WEB, html=True))
    return app


def servir(puerto: int) -> None:
    difusor = Difusor()
    app = crear(Orquestador(config.leer(), difusor), difusor)
    print(f"Panel en http://127.0.0.1:{puerto} (Ctrl+C para cerrarlo)")
    # Los navegadores abiertos no sueltan nunca /api/vivo: al cerrar se los espera poco.
    uvicorn.run(app, host="127.0.0.1", port=puerto, log_level="warning", timeout_graceful_shutdown=2)
