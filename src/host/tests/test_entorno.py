"""El entorno del host: sin TensorFlow, con los contratos y lo que la ingesta va a usar."""

import importlib.util

import numpy as np
import pyarrow as pa

from contratos import ble, muestra, sintetico


def test_sin_tensorflow():
    assert importlib.util.find_spec("tensorflow") is None


def test_lee_el_stream_ble_sintetico_y_arma_una_tabla():
    s = sintetico.generar(sintetico.Parametros(duracion_s=2.0))
    filas = b"".join(n[ble.CABECERA_BYTES:] for n in sintetico.notificaciones_stream(s))
    arreglo = np.frombuffer(filas, dtype=muestra.DTYPE)
    assert len(arreglo) == 3 * 200
    tabla = pa.table({c: arreglo[c] for c in muestra.COLUMNAS})  # las columnas del Parquet (ADR-055)
    assert tabla.num_rows == 600
    assert tabla.schema.field("t_device").type == pa.uint64()
