"""La base vista desde el worker: lo que grabó el host, en tablas de pandas.

Entra con la clave secreta (service_role), que saltea la RLS y abre los datos de todos los pacientes:
vive en el worker y nunca va en un cliente (ADR-032, ADR-047). Las columnas llevan los nombres del
esquema (src/db/schema.sql), y todo lo que tiene t_device se ubica en el tiempo con la misma recta,
la de la sesión, así el crudo y los eventos caen exactamente en el mismo eje (ADR-056).

    SUPABASE_URL, SUPABASE_SECRET_KEY    en el entorno o, para la base local, en src/db/.env.local
    MARCHA_ENTORNO                       otro archivo de donde sacarlas
"""

from __future__ import annotations

import hashlib
import os
import warnings
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from supabase import Client, create_client

from contratos.crudo import MUESTRAS, ROLES
from contratos.hora import Recta, de_fecha
from worker import crudo

ENTORNO_LOCAL = Path(__file__).resolve().parents[2] / "db" / ".env.local"
PAGINA = 1000


@dataclass(frozen=True)
class Sesion:
    id: str
    paciente: str  # external_code
    inicio: str  # started_at como lo da la base: es la columna por la que están partidas las series
    recta: Recta
    fila: dict[str, Any] = field(repr=False)  # la de `sessions`, completa

    @property
    def titulo(self) -> str:
        """Para los gráficos. Una reproducción lo dice: que nunca pase por una captura real."""
        local = datetime.fromisoformat(self.inicio).astimezone()
        partes = (self.paciente, f"{local:%d/%m/%Y %H:%M}", self.fila["notes"])
        return " · ".join(p for p in partes if p)

    def ubicar(self, tabla: pd.DataFrame) -> pd.DataFrame:
        """Traduce t_device: la hora UTC queda de índice y los segundos desde el inicio, en t_s."""
        utc = self.recta.a_utc_us(tabla["t_device"].to_numpy(dtype="int64"))
        tabla = tabla.set_index(pd.DatetimeIndex(pd.to_datetime(utc, unit="us", utc=True), name="hora"))
        tabla.insert(0, "t_s", (utc - de_fecha(self.inicio)) / 1e6)
        return tabla


class Base:
    def __init__(self, cliente: Client) -> None:
        self._cliente = cliente

    @classmethod
    def conectar(cls) -> Base:
        archivo = Path(os.environ.get("MARCHA_ENTORNO") or ENTORNO_LOCAL)
        valores: dict[str, str] = {}
        if archivo.exists():
            lineas = archivo.read_text(encoding="utf-8").splitlines()
            valores = dict(l.split("=", 1) for l in lineas if "=" in l and not l.startswith("#"))
        valores |= {c: v for c, v in os.environ.items() if v}
        faltan = [c for c in ("SUPABASE_URL", "SUPABASE_SECRET_KEY") if not valores.get(c)]
        if faltan:
            raise RuntimeError(f"falta {' y '.join(faltan)}; para la base local: uv run src/db/scripts/db.py levantar")
        return cls(create_client(valores["SUPABASE_URL"], valores["SUPABASE_SECRET_KEY"]))

    # --- sesiones ---------------------------------------------------------------------------------

    def sesiones(self, limite: int = 20) -> pd.DataFrame:
        """Las últimas sesiones, para elegir una. La hora es la de esta computadora."""
        filas = self._cliente.table("sessions").select(
            "id, mode, started_at, ended_at, end_reason, notes, patients(external_code), raw_blobs(count)"
        ).order("started_at", desc=True).limit(limite).execute().data
        tabla = pd.DataFrame([{
            "id": f["id"], "paciente": f["patients"]["external_code"], "modo": f["mode"],
            "inicio": datetime.fromisoformat(f["started_at"]).astimezone().replace(microsecond=0),
            "segundos": (de_fecha(f["ended_at"]) - de_fecha(f["started_at"])) / 1e6 if f["ended_at"] else None,
            "cierre": f["end_reason"], "tramos": f["raw_blobs"][0]["count"], "notas": f["notes"],
        } for f in filas])
        return tabla.set_index("id") if filas else tabla

    def sesion(self, id: str | None = None) -> Sesion:
        """Una sesión por su id o, sin id, la última que ya se cerró y tiene crudo."""
        consulta = self._cliente.table("sessions")
        if id is None:
            consulta = (consulta.select("*, patients(external_code), raw_blobs!inner(id)")
                        .not_.is_("clock_t0_device", "null").order("started_at", desc=True).limit(1))
        else:
            consulta = consulta.select("*, patients(external_code)").eq("id", id)
        filas = consulta.execute().data
        if not filas:
            raise LookupError(f"no hay ninguna sesión {id}" if id else "todavía no hay ninguna sesión con crudo")
        fila = {c: v for c, v in filas[0].items() if c not in ("patients", "raw_blobs")}
        return Sesion(fila["id"], filas[0]["patients"]["external_code"], fila["started_at"], Recta.de_sesion(fila), fila)

    # --- lo que se grabó en una sesión ------------------------------------------------------------

    def crudo(self, sesion: Sesion, equipo: str) -> pd.DataFrame:
        """Todas las muestras de un equipo (insole_left, insole_right o waist) en unidades físicas."""
        if equipo not in ROLES.values():
            raise ValueError(f"equipo desconocido: {equipo}; están: {', '.join(ROLES.values())}")
        filas = self._todas("raw_blobs", "chunk_index, storage_url, checksum, devices!inner(role)", ("chunk_index",),
                            {"session_id": sesion.id, "kind": MUESTRAS, "devices.role": equipo})
        numeros = {f["chunk_index"] for f in filas}
        if faltan := sorted(set(range(max(numeros, default=0) + 1)) - numeros):
            warnings.warn(f"{equipo}: su crudo no está completo en la base; tramos que faltan: "
                          f"{', '.join(map(str, faltan))}", stacklevel=2)
        return sesion.ubicar(crudo.juntar(crudo.leer(self._bajar(f)) for f in filas))

    def eventos(self, sesion: Sesion) -> pd.DataFrame:
        """Los IC, MS y TO de los dos pies, por orden de tiempo."""
        return self._serie("gait_events", sesion, "foot, stride_seq, type, t_device, confidence, flags",
                           ("t_device", "foot", "type"))

    def estado(self, sesion: Sesion) -> pd.DataFrame:
        """El canal de estado de los tres equipos, por orden de tiempo."""
        return self._serie("device_status", sesion, "device_role, t_device, battery_mv, imu_temp_c, uptime_s, "
                           "packets_lost, sync_error_us", ("t_device", "device_role"))

    def zancadas(self, sesion: Sesion) -> pd.DataFrame:
        """Las zancadas de los dos pies. La última de cada pie no tiene final: lo pone el IC siguiente."""
        filas = self._todas("strides", "foot, stride_seq, started_at, ended_at, flags", ("foot", "stride_seq"),
                            {"session_id": sesion.id, "session_started_at": sesion.inicio})
        tabla = pd.DataFrame(filas, columns=["foot", "stride_seq", "started_at", "ended_at", "flags"])
        for columna in ("started_at", "ended_at"):
            tabla[columna] = pd.to_datetime(tabla[columna], utc=True, format="ISO8601")
        return tabla

    def _serie(self, tabla: str, sesion: Sesion, columnas: str, orden: tuple[str, ...]) -> pd.DataFrame:
        # Con la fecha de la sesión la base va directo a su partición (ADR-044).
        filas = self._todas(tabla, columnas, orden, {"session_id": sesion.id, "session_started_at": sesion.inicio})
        return sesion.ubicar(pd.DataFrame(filas, columns=columnas.split(", ")))

    def _todas(self, tabla: str, columnas: str, orden: tuple[str, ...], iguales: dict[str, str]) -> list[dict]:
        """La API corta cada respuesta en 1000 filas sin avisar: se piden más hasta tener las que la
        base dice que hay."""
        filas: list[dict] = []
        while True:
            consulta = self._cliente.table(tabla).select(columnas, count="exact")
            for columna, valor in iguales.items():
                consulta = consulta.eq(columna, valor)
            for columna in orden:
                consulta = consulta.order(columna)
            respuesta = consulta.range(len(filas), len(filas) + PAGINA - 1).execute()
            filas += respuesta.data
            if len(filas) >= respuesta.count or not respuesta.data:
                return filas

    def _bajar(self, blob: dict[str, Any]) -> bytes:
        bucket, _, nombre = blob["storage_url"].partition("/")
        datos = self._cliente.storage.from_(bucket).download(nombre)
        if hashlib.sha256(datos).hexdigest() != blob["checksum"]:
            raise ValueError(f"{blob['storage_url']} no es el archivo que registró el host: no coincide su huella")
        return datos
