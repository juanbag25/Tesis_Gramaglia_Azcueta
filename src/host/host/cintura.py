"""La cintura vista desde el host: rearma mensajes, los decodifica y manda comandos (SPEC-11).

Está entre la fuente, que mueve paquetes, y la sesión, que decide. No sabe si del otro lado hay un
equipo o una reproducción, ni qué se hace con lo que llega.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Protocol

import numpy as np
from google.protobuf.message import DecodeError

from contratos import ble, muestra
from contratos import mensajes_pb2 as pb
from host.fuente import CONTROL, ESTADO, STREAM, ZANCADAS, Fuente

log = logging.getLogger(__name__)

ESPERA_S = 5.0


class ComandoRechazado(Exception):
    """La cintura contestó, y contestó que no."""

    def __init__(self, resultado: int, detalle: str) -> None:
        self.resultado = resultado
        super().__init__(detalle or pb.Resultado.Name(resultado))


class Receptor(Protocol):
    """Quien recibe lo que manda la cintura. Se lo llama desde el lazo de asyncio, en orden de llegada."""

    def muestras(self, arreglo: np.ndarray) -> None: ...
    def evento(self, evento: pb.Evento) -> None: ...
    def reporte(self, reporte: pb.ReporteEstado) -> None: ...
    def info(self, info: pb.InfoEquipos) -> None: ...
    def corte(self) -> None: ...


@dataclass(frozen=True)
class Par:
    """Un intercambio de hora: la misma cosa vista por los dos relojes (ADR-056, punto 2)."""

    t_device: int
    utc_us: int  # punto medio entre el pedido y la respuesta
    incertidumbre_us: float  # la mitad de la ida y vuelta


class Cintura:
    def __init__(self, fuente: Fuente, receptor: Receptor) -> None:
        self.fuente = fuente
        self.receptor = receptor
        self.descartados = 0  # paquetes ilegibles
        self._armadores = {canal: ble.Armador() for canal in (ZANCADAS, ESTADO, CONTROL)}
        self._turno = asyncio.Lock()  # un comando por vez
        self._id = 0
        self._pendiente: asyncio.Future[tuple[pb.Respuesta, int]] | None = None

    async def conectar(self) -> None:
        await self.fuente.abrir(self._recibir, self._cortarse)

    async def desconectar(self) -> None:
        await self.fuente.cerrar()
        self._soltar_pendiente()

    async def pedir(self, espera_s: float = ESPERA_S, **cuerpo: Any) -> pb.Respuesta:
        """Manda un comando y espera su respuesta: `pedir(armar=pb.Armar(...))`.

        Falla con ComandoRechazado, con TimeoutError si nadie contesta o con ConnectionError si se corta.
        """
        return (await self._intercambiar(espera_s, cuerpo))[0]

    async def hora(self) -> Par:
        respuesta, t1, t2 = await self._intercambiar(ESPERA_S, {"pedido_hora": pb.PedidoHora()})
        return Par(respuesta.hora.t_device, (t1 + t2) // 2, (t2 - t1) / 2)

    async def _intercambiar(self, espera_s: float, cuerpo: dict[str, Any]) -> tuple[pb.Respuesta, int, int]:
        async with self._turno:
            self._id += 1
            paquetes = ble.fragmentar(pb.Comando(id=self._id, **cuerpo).SerializeToString(), self._id)
            self._pendiente = asyncio.get_running_loop().create_future()
            salida = self.fuente.ahora_us()
            try:
                async with asyncio.timeout(espera_s):
                    for paquete in paquetes:
                        await self.fuente.escribir(paquete)
                    respuesta, llegada = await self._pendiente
            except TimeoutError:
                raise TimeoutError(f"la cintura no contestó {next(iter(cuerpo))} en {espera_s:g} s") from None
            finally:
                self._pendiente = None
        if respuesta.resultado != pb.RESULTADO_OK:
            raise ComandoRechazado(respuesta.resultado, respuesta.detalle)
        return respuesta, salida, llegada

    def _recibir(self, canal: str, paquete: bytes) -> None:
        # La hora de llegada se toma acá y no cuando se despierta quien espera la respuesta: lo que
        # tarde el lazo en volver a él no es demora del enlace.
        llegada = self.fuente.ahora_us()
        try:
            if canal == STREAM:
                self.receptor.muestras(_muestras(paquete))
            elif (mensaje := self._armadores[canal].agregar(bytes(paquete))) is not None:
                self._repartir(canal, mensaje, llegada)
        except (ValueError, DecodeError) as e:
            self.descartados += 1
            log.warning("paquete ilegible en %s: %s", canal, e)
        except Exception:
            # Uno que no se pudo procesar no frena a los que siguen.
            self.descartados += 1
            log.exception("no se pudo procesar un paquete de %s", canal)

    def _repartir(self, canal: str, mensaje: bytes, llegada: int) -> None:
        if canal == CONTROL:
            respuesta = pb.Respuesta.FromString(mensaje)
            if self._pendiente and not self._pendiente.done() and respuesta.id == self._id:
                self._pendiente.set_result((respuesta, llegada))
            else:
                log.warning("respuesta que nadie espera: %s", respuesta.id)
        elif canal == ZANCADAS:
            m = pb.MensajeZancadas.FromString(mensaje)
            if m.WhichOneof("cuerpo") == "evento":
                if m.evento.pie not in (1, 2) or m.evento.tipo not in (1, 2, 3):
                    raise ValueError(f"evento sin pie o sin tipo: {m.evento}")
                self.receptor.evento(m.evento)
        else:
            m = pb.MensajeEstado.FromString(mensaje)
            cuerpo = m.WhichOneof("cuerpo")
            if cuerpo == "reporte":
                if m.reporte.equipo not in (1, 2, 3):
                    raise ValueError(f"reporte de un equipo desconocido: {m.reporte.equipo}")
                self.receptor.reporte(m.reporte)
            elif cuerpo == "info":
                self.receptor.info(m.info)
            # El registro de la sincronización (ADR-061) y el indicador de quietud (ADR-062) entran
            # con el firmware que los manda, en la etapa 4 del plan.

    def _cortarse(self) -> None:
        self._soltar_pendiente()
        self.receptor.corte()

    def _soltar_pendiente(self) -> None:
        if self._pendiente and not self._pendiente.done():
            self._pendiente.set_exception(ConnectionError("se cortó el enlace con la cintura"))


def _muestras(paquete: bytes) -> np.ndarray:
    ble.leer_cabecera(paquete)
    contenido = bytes(paquete[ble.CABECERA_BYTES :])
    if not contenido or len(contenido) % muestra.BYTES:
        raise ValueError(f"{len(contenido)} bytes no son un número entero de muestras")
    arreglo = np.frombuffer(contenido, dtype=muestra.DTYPE)
    if not np.isin(arreglo["device_id"], (1, 2, 3)).all():
        raise ValueError(f"device_id inválido: {arreglo['device_id']}")
    return arreglo
