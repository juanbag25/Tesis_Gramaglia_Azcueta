"""El crudo de un equipo a Parquet, un archivo por tramo (ADR-055). El formato está en contratos.crudo."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from contratos import crudo, muestra


@dataclass(frozen=True)
class Tramo:
    ruta: str  # la misma en la carpeta del host y en el storage
    equipo: str
    numero: int
    filas: int
    t_inicio: int  # t_device de la primera y la última muestra
    t_fin: int
    sha256: str


def leer(archivo: Path) -> np.ndarray:
    """Las muestras de un tramo, tal como llegaron."""
    tabla = pq.read_table(archivo, columns=list(muestra.COLUMNAS))
    filas = np.zeros(tabla.num_rows, muestra.DTYPE)
    for columna in muestra.COLUMNAS:
        filas[columna] = tabla[columna].to_numpy()
    return filas


class EscritorCrudo:
    """Junta las muestras de un equipo y baja un archivo cada vez que se completa un tramo.

    Los tramos de los tres equipos duran lo mismo y arrancan juntos. Lo que está en memoria se
    pierde si el programa se cae: a lo sumo el tramo en curso (ADR-055).
    """

    def __init__(self, carpeta: Path, patient_id: str, session_id: str, equipo: str, firmware: str,
                 duracion_us: int) -> None:
        self._carpeta, self._patient_id, self._session_id = carpeta, patient_id, session_id
        self._equipo, self._firmware, self._duracion_us = equipo, firmware, duracion_us
        self._juntadas: list[np.ndarray] = []
        self._numero = 0
        self._limite: int | None = None  # t_device donde termina el tramo en curso

    def agregar(self, muestras: np.ndarray) -> Tramo | None:
        """Suma muestras en el orden en que llegaron; devuelve el tramo si con ellas se completó."""
        self._juntadas.append(muestras)
        ultima = int(muestras["t_device"][-1])
        if self._limite is None:
            self._limite = int(muestras["t_device"][0]) + self._duracion_us
        if ultima < self._limite:
            return None
        filas = np.concatenate(self._juntadas)
        corte = int(np.argmax(filas["t_device"] >= self._limite))
        tramo = self._escribir(filas[:corte])
        # Se suelta recién con el archivo escrito: si el disco falla, se vuelve a intentar con las próximas.
        self._juntadas = [filas[corte:]]
        while self._limite <= ultima:
            self._limite += self._duracion_us
        return tramo

    def cerrar(self) -> Tramo | None:
        """Baja lo que haya, aunque el tramo no esté completo."""
        if not self._juntadas:
            return None
        tramo = self._escribir(np.concatenate(self._juntadas))
        self._juntadas = []
        return tramo

    def _escribir(self, filas: np.ndarray) -> Tramo:
        seq, t = filas["seq"], filas["t_device"]
        metadatos = crudo.Metadatos(self._session_id, self._equipo, self._numero, (int(seq.min()), int(seq.max())),
                                    self._firmware)
        ruta = crudo.ruta(self._patient_id, self._session_id, self._equipo, self._numero)
        archivo = self._carpeta / ruta
        tabla = pa.table({c: np.ascontiguousarray(filas[c]) for c in muestra.COLUMNAS})
        archivo.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(tabla.replace_schema_metadata(metadatos.a_pie()), archivo, compression="zstd",
                       row_group_size=len(filas))
        self._numero += 1
        with archivo.open("rb") as f:
            huella = hashlib.file_digest(f, "sha256").hexdigest()
        return Tramo(ruta, self._equipo, metadatos.tramo, len(filas), int(t.min()), int(t.max()), huella)
