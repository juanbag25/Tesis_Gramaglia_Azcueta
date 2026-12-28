"""Lo que comparten los tests: una base de mentira y el recorrido del operador."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np

from contratos import mensajes_pb2 as pb
from contratos import muestra
from host.base import CLAVES
from host.cola import Operacion
from host.config import Config
from host.ingesta import EquipoRegistrado
from host.reproduccion import CinturaSimulada
from host.sesion import Orquestador

SANO = "00000000-0000-4000-8000-0000000000a1"
DERECHO = "00000000-0000-4000-8000-0000000000a2"


class BaseFalsa:
    """La base en memoria: pisa las filas por las mismas claves que la de verdad."""

    es_local = True
    usuario = "prueba"

    def __init__(self) -> None:
        self.tablas: dict[str, dict[tuple, dict[str, Any]]] = defaultdict(dict)
        self.archivos: dict[str, bytes] = {}
        self.aplicadas: list[Operacion] = []

    def filas(self, tabla: str, **filtros: Any) -> list[dict[str, Any]]:
        return [f for f in self.tablas[tabla].values() if all(f[c] == v for c, v in filtros.items())]

    async def pacientes(self) -> list[dict[str, Any]]:
        await asyncio.sleep(0)
        return [{"id": SANO, "external_code": "SANO", "cohort": "healthy", "affected_side": None},
                {"id": DERECHO, "external_code": "DERECHO", "cohort": "affected", "affected_side": "right"}]

    async def registrar_equipos(self, equipos: Iterable[pb.InfoEquipo]) -> dict[str, EquipoRegistrado]:
        await asyncio.sleep(0)
        return {e.hw_uid: EquipoRegistrado(f"id-{e.hw_uid}", e.firmware_version) for e in equipos}

    async def aplicar(self, operacion: Operacion) -> None:
        await asyncio.sleep(0)
        self.aplicadas.append(operacion)
        if operacion.tipo == "upsert":
            columnas = CLAVES[operacion.destino].split(",")
            claves = [tuple(f[c] for c in columnas) for f in operacion.datos]
            assert len(set(claves)) == len(claves), "Postgres no acepta dos filas iguales en un mismo upsert"
            for clave, fila in zip(claves, operacion.datos, strict=True):
                self.tablas[operacion.destino].setdefault(clave, {}).update(fila)
        elif operacion.tipo == "actualizar":
            self.tablas[operacion.destino][(operacion.datos["id"],)].update(operacion.datos["valores"])
        else:
            self.archivos[operacion.destino] = Path(operacion.datos).read_bytes()

    async def salir(self) -> None: ...


async def host_de_prueba(datos: Path, base: BaseFalsa, **opciones: Any) -> Orquestador:
    host = Orquestador(Config("http://127.0.0.1:1", "", datos=datos), **opciones)
    await host.arrancar()
    host.base = base
    host.despachador.conectar(base.aplicar)
    return host


async def hasta_grabar(host: Orquestador, cintura: CinturaSimulada, paciente: str = SANO,
                       modo: str = "exploratory") -> str:
    """Las fases 1 a 7 como las recorre el operador. Devuelve el id de la sesión."""
    await host.conectar(cintura)
    await host.preparar(paciente, modo)
    await host.calibrar("sentado")
    await host.calibrar("parado")
    return await host.iniciar()


def muestras(n: int, desde: int = 0, equipo: int = 1, t0: int = 5_000_000) -> np.ndarray:
    """n muestras a 100 Hz con contenido al azar."""
    azar = np.random.default_rng(desde + equipo)
    a = np.frombuffer(azar.bytes(n * muestra.BYTES), dtype=muestra.DTYPE).copy()
    a["device_id"] = equipo
    a["seq"] = np.arange(desde, desde + n)
    a["t_device"] = t0 + 10_000 * np.arange(desde, desde + n)
    return a
