"""Contrato de la muestra de 39 B, lado Python."""

import csv
import math
import random
import struct
from pathlib import Path

import numpy as np
import pytest

from contratos import muestra
from contratos.muestra import Equipo, Muestra

GOLDEN = Path(__file__).resolve().parents[2] / "tests/golden/cuantizar.csv"


def test_formato():
    assert muestra.BYTES == 39
    assert muestra.DTYPE.itemsize == 39
    assert muestra.COLUMNAS == muestra.DTYPE.names
    assert set(muestra.ESCALAS) == set(muestra.COLUMNAS) - {"device_id", "seq"}


def test_bytes_exactos():
    """Los mismos bytes que test_muestra.c: posiciones y orden little-endian."""
    m = Muestra(2, 0x04030201, 0x0C0B0A0908070605, (1, -1, 32767), (-32768, 256, -256), (0x1234, -2, 0),
                (40950, 1, 0, 0xFFFF))
    esperado = bytes.fromhex(
        "02" "01020304" "05060708090a0b0c" "0100ffffff7f" "0080000100ff" "3412feff0000" "f69f01000000ffff"
    )
    assert muestra.empaquetar(m) == esperado
    assert muestra.leer(esperado) == m
    arr = np.frombuffer(esperado, dtype=muestra.DTYPE)
    assert arr["seq"][0] == 0x04030201 and arr["gx"][0] == -32768 and arr["fsr1"][0] == 40950


def test_leer_rechaza():
    m = Muestra(1, 0, 0, (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0, 0))
    datos = bytearray(muestra.empaquetar(m))
    with pytest.raises(ValueError):
        muestra.leer(bytes(datos[:-1]))
    datos[0] = 0
    with pytest.raises(ValueError):
        muestra.leer(bytes(datos))


def test_cuantizar_mitades_lejos_de_cero():
    # 0,25 x 10 = 2,5 exacto: lroundf da 3; el round() de Python daría 2.
    assert muestra.cuantizar(0.25, muestra.FACTOR_GIRO) == 3
    assert muestra.cuantizar(-0.25, muestra.FACTOR_GIRO) == -3
    assert round(2.5) == 2  # por eso no se usa round()
    assert muestra.cuantizar(0.125, muestra.FACTOR_ANGULO) == 13
    assert muestra.cuantizar(-0.0, muestra.FACTOR_ACEL) == 0


def test_cuantizar_saturacion_y_sin_dato():
    assert muestra.cuantizar(40.0, muestra.FACTOR_ACEL) == 32767
    assert muestra.cuantizar(-40.0, muestra.FACTOR_ACEL) == -32767
    assert muestra.cuantizar(math.inf, muestra.FACTOR_GIRO) == 32767
    assert muestra.cuantizar(1e39, muestra.FACTOR_GIRO) == 32767  # no entra en float32: inf
    assert muestra.cuantizar(math.nan, muestra.FACTOR_ANGULO) == muestra.SIN_DATO
    assert muestra.cuantizar(17.0, muestra.FACTOR_ACEL) == 17000  # ±16 g + 1 g entra
    assert muestra.cuantizar(-2000.0, muestra.FACTOR_GIRO) == -20000


def test_cuantizar_arreglo_igual_al_escalar():
    rng = random.Random(7)
    valores = [rng.uniform(-40, 40) for _ in range(2000)] + [0.25, -0.25, math.nan, math.inf, -math.inf, 1e39]
    for factor in (muestra.FACTOR_ACEL, muestra.FACTOR_GIRO, muestra.FACTOR_ANGULO):
        esperado = [muestra.cuantizar(v, factor) for v in valores]
        with np.errstate(over="ignore"):
            arreglo = np.array(valores, dtype=np.float64)
        assert muestra.cuantizar_arreglo(arreglo, factor).tolist() == esperado


def test_golden_en_python():
    """La función pura de ejemplo pasa su golden vector en Python (el C, en test_golden.c)."""
    filas = 0
    with open(GOLDEN, newline="") as f:
        for fila in csv.DictReader(f):
            valor = struct.unpack("<f", struct.pack("<I", int(fila["valor_bits"], 16)))[0]
            assert muestra.cuantizar(valor, float(fila["factor"])) == int(fila["esperado"]), fila
            filas += 1
    assert filas > 1000


def test_desde_fisico_y_unidades():
    m = muestra.desde_fisico(Equipo.CINTURA, 5, 123, (1.0, -0.5, 0.0), (250.0, 0.0, -0.05), (10.0, -5.25, 180.0))
    assert m.acel == (1000, -500, 0)
    assert m.giro == (2500, 0, -1)  # -0,05 x 10 = -0,5 -> -1 (lejos de cero)
    assert m.angulo == (1000, -525, 18000)
    arr = np.frombuffer(muestra.empaquetar(m), dtype=muestra.DTYPE).copy()
    fis = muestra.a_unidades_fisicas(arr)
    assert fis["ax"][0] == pytest.approx(1.0)
    assert fis["gx"][0] == pytest.approx(250.0)
    assert fis["yaw"][0] == pytest.approx(180.0)
    arr["az"] = muestra.SIN_DATO
    assert math.isnan(muestra.a_unidades_fisicas(arr)["az"][0])


def test_sumar_fsr():
    assert muestra.sumar_fsr([4095] * 10) == 40950
    assert muestra.sumar_fsr([4095] * 20) == 65535
