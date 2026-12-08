"""Marco de los mensajes en TCP (ADR-050, punto 5): cada mensaje va precedido por su largo en
varint, el formato "delimited" de Protocol Buffers. En el C es pb_encode_ex / pb_decode_ex con
PB_ENCODE_DELIMITED y PB_DECODE_DELIMITED de nanopb.
"""

from __future__ import annotations

from typing import Iterator

from google.protobuf.message import Message


def varint(n: int) -> bytes:
    if n < 0:
        raise ValueError("el largo no puede ser negativo")
    salida = bytearray()
    while True:
        byte = n & 0x7F
        n >>= 7
        if n:
            salida.append(byte | 0x80)
        else:
            salida.append(byte)
            return bytes(salida)


def leer_varint(datos: bytes, desde: int = 0) -> tuple[int, int]:
    """Devuelve (valor, posición siguiente)."""
    valor, corrimiento, i = 0, 0, desde
    while True:
        if i >= len(datos):
            raise ValueError("varint incompleto")
        byte = datos[i]
        valor |= (byte & 0x7F) << corrimiento
        i += 1
        if not byte & 0x80:
            return valor, i
        corrimiento += 7
        if corrimiento > 63:
            raise ValueError("varint demasiado largo")


def con_largo(mensaje: Message) -> bytes:
    cuerpo = mensaje.SerializeToString()
    return varint(len(cuerpo)) + cuerpo


def separar(datos: bytes) -> Iterator[bytes]:
    """Separa una secuencia de mensajes con largo; falla si el último quedó cortado."""
    i = 0
    while i < len(datos):
        largo, i = leer_varint(datos, i)
        if i + largo > len(datos):
            raise ValueError("mensaje cortado")
        yield datos[i : i + largo]
        i += largo
