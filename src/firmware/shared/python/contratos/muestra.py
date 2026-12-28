"""Contrato de la muestra de 100 Hz: 39 bytes fijos, little-endian y sin relleno.

Lado Python; el lado C es shared/muestra/muestra.h, que tiene la tabla de campos. Escalas
decididas con Juan el 2026-12-01:

    ax ay az        1 cuenta = 1 mg           aceleración lineal sin gravedad, marco del sensor
    gx gy gz        1 cuenta = 0,1 °/s        velocidad angular calibrada, marco del sensor
    pitch roll yaw  1 cuenta = 0,01°          orientación de Fusion (AHRS)
    fsr1..fsr4      suma de las 10 lecturas de 12 bits de la decimación (÷10 = cuentas del ADC)

El micro manda los enteros y Python los guarda tal cual (ADR-055); ESCALAS dice cómo pasar cada
columna a unidades físicas y es lo que el host escribe en los metadatos del Parquet.
`cuantizar` reproduce bit a bit la cuantización del micro: el golden vector de
shared/tests/golden/cuantizar.csv lo verifica contra el C.
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from enum import IntEnum
from typing import Iterable, Mapping, Sequence

import numpy as np

BYTES = 39
VERSION_FORMATO = 1
N_FSR = 4
LECTURAS_POR_FSR = 10

FACTOR_ACEL = 1000.0  # cuentas por g
FACTOR_GIRO = 10.0  # cuentas por °/s
FACTOR_ANGULO = 100.0  # cuentas por grado

SIN_DATO = -32768  # valor no disponible (NaN o lectura fallida)
MAXIMO = 32767


class Equipo(IntEnum):
    """Códigos de device_id: los mismos que el enum Equipo de mensajes.proto."""

    INVALIDO = 0
    PLANTILLA_IZQUIERDA = 1
    PLANTILLA_DERECHA = 2
    CINTURA = 3


_FORMATO = struct.Struct("<BIQ3h3h3h4H")
assert _FORMATO.size == BYTES

# Columnas del Parquet del crudo, en el orden del paquete (ADR-055, punto 2).
COLUMNAS = (
    "device_id", "seq", "t_device",
    "ax", "ay", "az",
    "gx", "gy", "gz",
    "pitch", "roll", "yaw",
    "fsr1", "fsr2", "fsr3", "fsr4",
)

# Para leer muchas muestras de una vez (p. ej. un tramo de crudo) con numpy.
DTYPE = np.dtype(
    [
        ("device_id", "u1"), ("seq", "<u4"), ("t_device", "<u8"),
        ("ax", "<i2"), ("ay", "<i2"), ("az", "<i2"),
        ("gx", "<i2"), ("gy", "<i2"), ("gz", "<i2"),
        ("pitch", "<i2"), ("roll", "<i2"), ("yaw", "<i2"),
        ("fsr1", "<u2"), ("fsr2", "<u2"), ("fsr3", "<u2"), ("fsr4", "<u2"),
    ]
)
assert DTYPE.itemsize == BYTES

# Valor físico = entero × escala. Para los FSR la "unidad" son cuentas del ADC: no hay curva de
# fuerza (ADR-058).
ESCALAS: dict[str, tuple[float, str]] = {
    "t_device": (1.0, "us"),
    **{c: (1.0 / FACTOR_ACEL, "g") for c in ("ax", "ay", "az")},
    **{c: (1.0 / FACTOR_GIRO, "deg/s") for c in ("gx", "gy", "gz")},
    **{c: (1.0 / FACTOR_ANGULO, "deg") for c in ("pitch", "roll", "yaw")},
    **{c: (1.0 / LECTURAS_POR_FSR, "cuentas_adc") for c in ("fsr1", "fsr2", "fsr3", "fsr4")},
}


@dataclass(frozen=True, slots=True)
class Muestra:
    device_id: int
    seq: int
    t_device: int
    acel: tuple[int, int, int]  # ax, ay, az
    giro: tuple[int, int, int]  # gx, gy, gz
    angulo: tuple[int, int, int]  # pitch, roll, yaw
    fsr: tuple[int, int, int, int]


def empaquetar(m: Muestra) -> bytes:
    return _FORMATO.pack(m.device_id, m.seq, m.t_device, *m.acel, *m.giro, *m.angulo, *m.fsr)


def leer(datos: bytes | bytearray | memoryview) -> Muestra:
    """Lee 39 bytes. Falla si el largo o el device_id no son válidos."""
    if len(datos) != BYTES:
        raise ValueError(f"una muestra tiene {BYTES} bytes, no {len(datos)}")
    c = _FORMATO.unpack(datos)
    if c[0] not in (Equipo.PLANTILLA_IZQUIERDA, Equipo.PLANTILLA_DERECHA, Equipo.CINTURA):
        raise ValueError(f"device_id inválido: {c[0]}")
    return Muestra(c[0], c[1], c[2], tuple(c[3:6]), tuple(c[6:9]), tuple(c[9:12]), tuple(c[12:16]))


def leer_varias(datos: bytes | bytearray | memoryview) -> list[Muestra]:
    if len(datos) % BYTES:
        raise ValueError(f"{len(datos)} bytes no son un número entero de muestras de {BYTES}")
    return [leer(datos[i : i + BYTES]) for i in range(0, len(datos), BYTES)]


def a_float32(x: float) -> float:
    """Redondea un número a float32, como lo guarda el micro (lo que no entra pasa a ±inf)."""
    try:
        return struct.unpack("<f", struct.pack("<f", x))[0]
    except OverflowError:
        return math.copysign(math.inf, x)


def cuantizar(valor: float, factor: float) -> int:
    """Valor físico (unidades de Fusion) -> entero de la muestra, igual que muestra_cuantizar() en C.

    El producto se hace en float32: el producto exacto de dos float32 entra en un float64, así que
    redondearlo a float32 da el mismo resultado que la multiplicación del micro. El redondeo final
    es a la unidad más cercana con las mitades lejos de cero (lroundf); el round() de Python, que
    lleva las mitades al par, daría otro resultado en los casos x,5.
    """
    v, k = a_float32(valor), a_float32(factor)
    if math.isnan(v) or math.isnan(k):
        return SIN_DATO
    x = a_float32(v * k)
    if x >= 32766.5:
        return MAXIMO
    if x <= -32766.5:
        return -MAXIMO
    return int(math.copysign(math.floor(abs(x) + 0.5), x))


def cuantizar_arreglo(valores: np.ndarray, factor: float) -> np.ndarray:
    """La misma cuantización que `cuantizar`, sobre un arreglo (para generar muchas muestras)."""
    with np.errstate(over="ignore", invalid="ignore"):
        v = np.asarray(valores, dtype=np.float32)  # lo que no entra en float32 pasa a ±inf, como en C
        x = (v * np.float32(factor)).astype(np.float64)  # producto en float32; el paso a float64 es exacto
        redondeado = np.copysign(np.floor(np.abs(x) + 0.5), x)
    salida = np.clip(np.nan_to_num(redondeado, nan=0.0, posinf=MAXIMO, neginf=-MAXIMO), -MAXIMO, MAXIMO)
    salida = salida.astype(np.int16)
    salida[np.isnan(x)] = SIN_DATO
    return salida


def desde_fisico(
    device_id: int,
    seq: int,
    t_device: int,
    acel_g: Sequence[float],
    giro_dps: Sequence[float],
    angulo_deg: Sequence[float],
    fsr: Sequence[int] = (0, 0, 0, 0),
) -> Muestra:
    """Arma la muestra como el micro: cuantiza IMU y orientación; los FSR ya vienen como enteros."""
    if len(fsr) != N_FSR:
        raise ValueError(f"van {N_FSR} casilleros de FSR (los que no tienen sensor en 0)")
    return Muestra(
        device_id,
        seq,
        t_device,
        tuple(cuantizar(a, FACTOR_ACEL) for a in acel_g),
        tuple(cuantizar(g, FACTOR_GIRO) for g in giro_dps),
        tuple(cuantizar(a, FACTOR_ANGULO) for a in angulo_deg),
        tuple(int(f) for f in fsr),
    )


def sumar_fsr(lecturas: Iterable[int]) -> int:
    """La decimación de un FSR: suma de las lecturas, saturada en 65.535 (muestra_sumar_fsr en C)."""
    return min(sum(lecturas), 0xFFFF)


def a_unidades_fisicas(
    arreglo: np.ndarray, escalas: Mapping[str, tuple[float, str]] = ESCALAS
) -> dict[str, np.ndarray]:
    """Columnas de un arreglo con DTYPE pasadas a unidades físicas, con -32768 como NaN.

    Un tramo de crudo trae sus propias escalas en el pie: para leerlo van ésas (ADR-055).
    """
    salida: dict[str, np.ndarray] = {}
    for columna, (escala, _) in escalas.items():
        valores = arreglo[columna].astype(np.float64)
        if columna not in ("t_device",) and not columna.startswith("fsr"):
            valores[arreglo[columna] == SIN_DATO] = np.nan
        salida[columna] = valores * escala
    return salida
