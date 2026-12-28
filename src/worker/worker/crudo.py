"""El crudo de un equipo, listo para analizar (ADR-055, punto 8).

Junta los tramos en una sola tabla y los pasa a unidades físicas con las escalas que trae cada
archivo; la hora la pone la sesión (worker.base). El IMU llega con el AHRS ya aplicado en el micro:
acá no se vuelve a procesar (ADR-042).
"""

from __future__ import annotations

import io
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from contratos import muestra
from contratos.crudo import Metadatos


def leer(archivo: Path | bytes) -> tuple[Metadatos, np.ndarray]:
    """Un tramo: lo que dice su pie y las muestras tal como salieron del equipo, en enteros."""
    tabla = pq.read_table(io.BytesIO(archivo) if isinstance(archivo, bytes) else archivo)
    metadatos = Metadatos.del_pie(tabla.schema.metadata)
    filas = np.empty(tabla.num_rows, muestra.DTYPE)
    for columna in muestra.COLUMNAS:
        filas[columna] = tabla[columna].to_numpy()
    return metadatos, filas


def juntar(tramos: Iterable[tuple[Metadatos, np.ndarray]]) -> pd.DataFrame:
    """Los tramos de un equipo en una tabla: seq, t_device y cada señal en su unidad, por orden de seq.

    Las muestras que se perdieron no se inventan: se ven como saltos en seq (ADR-055, punto 7).
    """
    tramos = list(tramos)
    if len({(m.session_id, m.equipo, m.tipo) for m, _ in tramos}) > 1:
        raise ValueError("los tramos son de sesiones o de equipos distintos")
    partes = [_tabla(m, filas) for m, filas in tramos] or [_tabla(None, np.empty(0, muestra.DTYPE))]
    return pd.concat(partes).drop_duplicates("seq").sort_values("seq", ignore_index=True)


def _tabla(metadatos: Metadatos | None, filas: np.ndarray) -> pd.DataFrame:
    escalas = metadatos.escalas if metadatos else muestra.ESCALAS
    fisicas = muestra.a_unidades_fisicas(filas, escalas)
    enteras = {c: filas[c].astype(np.int64) for c in ("seq", "t_device")}
    return pd.DataFrame({**enteras, **{c: v for c, v in fisicas.items() if c not in enteras}})


def huecos(tabla: pd.DataFrame) -> pd.DataFrame:
    """Cada corte del crudo: desde qué instante, cuál es la primera muestra que falta y cuántas son.

    Las que se perdieron antes de la primera que llegó, o después de la última, no se ven en el seq.
    """
    seq = tabla["seq"].to_numpy()
    antes = np.flatnonzero(np.diff(seq) > 1)
    return pd.DataFrame({
        "t_s": tabla["t_s"].to_numpy()[antes],
        "seq": seq[antes] + 1,
        "faltan": np.diff(seq)[antes] - 1,
    })


def con_huecos(tabla: pd.DataFrame) -> pd.DataFrame:
    """La misma tabla con una fila vacía por cada muestra que falta; sólo t_s se completa.

    Es para graficar: la línea se corta donde no hay datos en vez de unir los dos extremos.
    """
    if tabla.empty:
        return tabla
    todas = pd.RangeIndex(tabla["seq"].iloc[0], tabla["seq"].iloc[-1] + 1, name="seq")
    completa = tabla.set_index("seq").reindex(todas).reset_index()
    completa["t_s"] = completa["t_s"].interpolate()  # el muestreo es parejo, a 100 Hz
    return completa
