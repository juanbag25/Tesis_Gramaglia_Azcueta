"""La interfaz que separa al host de dónde vienen los datos (maestro §2.3, plan etapa 2).

Una fuente es la cintura vista desde el BLE: avisa cada paquete que llega por una característica,
con la cabecera de fragmentación puesta, y acepta escrituras en `control` (ADR-051). Todo lo demás
—rearmar mensajes, decodificarlos, guardarlos— es el mismo código para las dos que hay:

    fuente_ble.CinturaBLE              la real, con bleak
    reproduccion.CinturaSimulada       el generador sintético o una sesión ya grabada
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from collections.abc import Callable

STREAM, ZANCADAS, ESTADO, CONTROL = CANALES = ("stream", "zancadas", "estado", "control")

AlRecibir = Callable[[str, bytes], None]  # (canal, paquete)
AlCortarse = Callable[[], None]  # el enlace se perdió sin que nadie lo cerrara


class Fuente(ABC):
    nombre: str = ""
    simulada: bool = False  # reproduce datos: no hay ninguna persona del otro lado

    @abstractmethod
    async def abrir(self, al_recibir: AlRecibir, al_cortarse: AlCortarse) -> None:
        """Conecta y empieza a avisar. Falla con ConnectionError si no puede."""

    @abstractmethod
    async def escribir(self, paquete: bytes) -> None:
        """Manda un paquete por `control` y vuelve cuando el otro lado lo recibió."""

    @abstractmethod
    async def cerrar(self) -> None:
        """Desconecta. No llama a al_cortarse."""

    def ahora_us(self) -> int:
        """La hora del host: UTC en µs. Una reproducción acelerada trae su propio reloj."""
        return time.time_ns() // 1000
