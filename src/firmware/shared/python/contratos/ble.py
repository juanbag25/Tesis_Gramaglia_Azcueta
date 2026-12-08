"""Cabecera de fragmentación del enlace BLE (ADR-051, punto 3). Lado Python; el lado C es
shared/ble/fragmentos.h, que tiene el detalle.

Cada notificación o escritura empieza con 3 bytes: número de mensaje, índice del fragmento y
total de fragmentos. Con el MTU de diseño (185 B) quedan 179 B de contenido por fragmento.
En `stream`, una notificación es un mensaje de un fragmento con hasta 4 muestras de 39 B.
Los UUID del servicio están en ble_uuids.py, que se genera desde el .gatt de la cintura.
"""

from __future__ import annotations

from dataclasses import dataclass

from contratos import muestra

MTU_DISENO = 185
BYTES_UTILES = MTU_DISENO - 3  # 182: el ATT se lleva 3
CABECERA_BYTES = 3
CONTENIDO_MAX = BYTES_UTILES - CABECERA_BYTES  # 179
MUESTRAS_POR_NOTIFICACION = 4
FRAGMENTOS_MAX = 255


@dataclass(frozen=True, slots=True)
class Cabecera:
    mensaje: int
    indice: int
    total: int


def leer_cabecera(paquete: bytes) -> Cabecera:
    if len(paquete) < CABECERA_BYTES:
        raise ValueError("paquete más corto que la cabecera")
    c = Cabecera(paquete[0], paquete[1], paquete[2])
    if c.total < 1 or c.indice >= c.total:
        raise ValueError(f"cabecera incoherente: {c}")
    return c


def fragmentar(mensaje: bytes, numero: int, contenido_max: int = CONTENIDO_MAX) -> list[bytes]:
    """Parte un mensaje en paquetes con cabecera (un mensaje vacío ocupa un paquete)."""
    partes = [mensaje[i : i + contenido_max] for i in range(0, len(mensaje), contenido_max)] or [b""]
    if len(partes) > FRAGMENTOS_MAX:
        raise ValueError(f"el mensaje necesita {len(partes)} fragmentos; el máximo es {FRAGMENTOS_MAX}")
    return [bytes((numero & 0xFF, i, len(partes))) + p for i, p in enumerate(partes)]


class Armador:
    """Rearma mensajes con fragmentos que llegan en orden (BLE no reordena dentro de un enlace)."""

    def __init__(self) -> None:
        self._partes: list[bytes] = []
        self._actual: Cabecera | None = None

    def agregar(self, paquete: bytes) -> bytes | None:
        """Devuelve el mensaje completo cuando llega su último fragmento; si no, None."""
        c = leer_cabecera(paquete)
        if c.indice == 0:
            self._partes, self._actual = [], c
        elif (
            self._actual is None
            or c.mensaje != self._actual.mensaje
            or c.total != self._actual.total
            or c.indice != len(self._partes)
        ):
            self._partes, self._actual = [], None
            raise ValueError(f"fragmento fuera de orden: {c}")
        self._partes.append(paquete[CABECERA_BYTES:])
        if c.indice + 1 == c.total:
            mensaje, self._partes, self._actual = b"".join(self._partes), [], None
            return mensaje
        return None


def notificacion_stream(muestras: list[muestra.Muestra], numero: int) -> bytes:
    """Arma una notificación de `stream`: cabecera + hasta 4 muestras."""
    if not 1 <= len(muestras) <= MUESTRAS_POR_NOTIFICACION:
        raise ValueError(f"van de 1 a {MUESTRAS_POR_NOTIFICACION} muestras por notificación")
    (paquete,) = fragmentar(b"".join(muestra.empaquetar(m) for m in muestras), numero)
    return paquete


def muestras_de_notificacion(paquete: bytes) -> tuple[Cabecera, list[muestra.Muestra]]:
    """Lee una notificación de `stream`."""
    c = leer_cabecera(paquete)
    if c.total != 1:
        raise ValueError("una notificación de stream es un mensaje de un solo fragmento")
    return c, muestra.leer_varias(paquete[CABECERA_BYTES:])
