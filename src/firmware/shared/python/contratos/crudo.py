"""El crudo en Parquet: lo que acuerdan el host, que lo escribe, y el worker, que lo lee (ADR-055).

Hay un archivo por sesión, equipo, tipo y tramo de unos minutos, con las columnas de la muestra tal
como llegaron (muestra.COLUMNAS, enteros). Lo que hace falta para interpretarlo viaja en el pie del
archivo, en una sola clave de metadatos, `marcha`, con un JSON:

    formato                versión de este acuerdo
    tipo                   "samples"; el registro de la sincronización ("sync", ADR-061) usa el
                           mismo pie y define sus columnas en la etapa 4
    session_id, equipo     el equipo, con el nombre que usa la base (insole_left...)
    firmware               versión que corría la placa
    tramo                  el chunk_index de raw_blobs; arranca en 0
    seq                    [menor, mayor]
    escalas                {columna: [factor, unidad]}: valor físico = entero * factor

La ruta es la misma en la carpeta del host y en el storage, y empieza por el bucket.
Acá no se abre ningún Parquet: este paquete no depende de pyarrow.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field

from contratos import muestra
from contratos.muestra import Equipo

FORMATO = 1
CLAVE = b"marcha"
BUCKET = "raw"
MUESTRAS, SYNC = TIPOS = ("samples", "sync")  # raw_blobs.kind

# Cómo se llama cada equipo en la base (devices.role, device_status.device_role) y en las rutas.
ROLES = {
    Equipo.PLANTILLA_IZQUIERDA: "insole_left",
    Equipo.PLANTILLA_DERECHA: "insole_right",
    Equipo.CINTURA: "waist",
}


def ruta(patient_id: str, session_id: str, rol: str, tramo: int, tipo: str = MUESTRAS) -> str:
    """raw/{patient_id}/{session_id}/{equipo}/{kind}/{tramo}.parquet (ADR-055, punto 5)."""
    if rol not in ROLES.values() or tipo not in TIPOS:
        raise ValueError(f"equipo o tipo desconocido: {rol}, {tipo}")
    return f"{BUCKET}/{patient_id}/{session_id}/{rol}/{tipo}/{tramo:05d}.parquet"


@dataclass(frozen=True)
class Metadatos:
    session_id: str
    equipo: str
    tramo: int
    seq: tuple[int, int]
    firmware: str = ""
    tipo: str = MUESTRAS
    escalas: Mapping[str, tuple[float, str]] = field(default_factory=lambda: dict(muestra.ESCALAS))
    formato: int = FORMATO

    def a_pie(self) -> dict[bytes, bytes]:
        datos = {**self.__dict__, "seq": list(self.seq), "escalas": {c: list(e) for c, e in self.escalas.items()}}
        return {CLAVE: json.dumps(datos, ensure_ascii=False).encode()}

    @classmethod
    def del_pie(cls, pie: Mapping[bytes, bytes] | None) -> Metadatos:
        if not pie or CLAVE not in pie:
            raise ValueError("el archivo no trae los metadatos del crudo: no lo escribió el host")
        datos = json.loads(pie[CLAVE])
        if datos["formato"] != FORMATO:
            raise ValueError(f"formato de crudo {datos['formato']}; este programa lee el {FORMATO}")
        datos["seq"] = tuple(datos["seq"])
        datos["escalas"] = {c: (float(f), u) for c, (f, u) in datos["escalas"].items()}
        return cls(**datos)
