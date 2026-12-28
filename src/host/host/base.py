"""La base vista desde el host: entra con el usuario del investigador, y la RLS decide qué puede tocar
(ADR-032, ADR-047). El resto del programa no sabe que del otro lado hay un Supabase.
"""

from __future__ import annotations

import contextlib
from collections.abc import Awaitable, Callable, Iterable
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
from postgrest import APIError
from postgrest.types import ReturnMethod
from storage3.exceptions import StorageApiError
from supabase import AsyncClient, AsyncClientOptions, acreate_client
from supabase_auth.errors import AuthApiError, AuthError, AuthRetryableError

from contratos import crudo
from contratos import mensajes_pb2 as pb
from contratos.muestra import Equipo
from host.cola import Operacion, Rechazada, Reintentable
from host.config import Config
from host.ingesta import EquipoRegistrado

# La clave de cada upsert: la que hace que reenviar no duplique (ADR-046, ADR-055).
CLAVES = {
    "devices": "hw_uid",
    "sessions": "id",
    "strides": "session_id,foot,stride_seq,session_started_at",
    "gait_events": "session_id,foot,stride_seq,type,session_started_at",
    "device_status": "session_id,device_role,t_device,session_started_at",
    "raw_blobs": "session_id,device_id,kind,chunk_index",
}


class Base:
    def __init__(self, cliente: AsyncClient, url: str, usuario: str) -> None:
        self._cliente = cliente
        self.usuario = usuario
        self.es_local = urlsplit(url).hostname in ("127.0.0.1", "localhost", "::1")

    @classmethod
    async def entrar(cls, config: Config, usuario: str, clave: str) -> Base:
        cliente = await acreate_client(config.url, config.clave_publicable,
                                       AsyncClientOptions(postgrest_client_timeout=20, storage_client_timeout=60))
        try:
            await cliente.auth.sign_in_with_password({"email": usuario, "password": clave})
        except (httpx.TransportError, AuthRetryableError) as e:
            raise ConnectionError(f"la base no responde en {config.url}") from e
        except AuthApiError as e:
            raise PermissionError(f"no se pudo entrar como {usuario}: {e.message}") from e
        return cls(cliente, config.url, usuario)

    async def salir(self) -> None:
        with contextlib.suppress(httpx.TransportError, AuthError):
            await self._cliente.auth.sign_out({"scope": "local"})

    # --- lo que se necesita antes de grabar: si falla, se ve en pantalla ----------------------------

    async def pacientes(self) -> list[dict[str, Any]]:
        return await self._llamar(lambda: self._cliente.table("patients").select(
            "id, external_code, cohort, affected_side").order("external_code").execute())

    async def crear_paciente(self, codigo: str, cohorte: str, lado_afectado: str | None = None,
                             nacimiento: int | None = None, sexo: str | None = None) -> str:
        """El alta va por la función de la base, que crea el paciente y el acceso en un paso (ADR-059)."""
        try:
            return await self._llamar(lambda: self._cliente.rpc("create_patient", {
                "p_external_code": codigo, "p_cohort": cohorte, "p_affected_side": lado_afectado,
                "p_birth_year": nacimiento, "p_sex": sexo}).execute())
        except Rechazada as e:
            if e.codigo == "23505":  # unique_violation
                raise Rechazada(f"ya hay un paciente con el código {codigo}", e.codigo) from e
            raise

    async def registrar_equipos(self, equipos: Iterable[pb.InfoEquipo]) -> dict[str, EquipoRegistrado]:
        """Qué fila de `devices` es cada placa, por su hw_uid (ADR-059)."""
        filas = [{"role": crudo.ROLES[Equipo(e.equipo)], "hw_uid": e.hw_uid, "hw_revision": e.hw_revision,
                  "firmware_version": e.firmware_version} for e in equipos]
        guardadas = await self._llamar(lambda: self._cliente.table("devices").upsert(
            filas, on_conflict=CLAVES["devices"]).execute())
        return {f["hw_uid"]: EquipoRegistrado(f["id"], f["firmware_version"]) for f in guardadas}

    # --- lo que sale de la cola -------------------------------------------------------------------

    async def aplicar(self, operacion: Operacion) -> None:
        destino, datos = operacion.destino, operacion.datos
        if operacion.tipo == "upsert":
            await self._llamar(lambda: self._cliente.table(destino).upsert(
                datos, on_conflict=CLAVES[destino], returning=ReturnMethod.minimal).execute())
        elif operacion.tipo == "actualizar":
            filas = await self._llamar(lambda: self._cliente.table(destino).update(
                datos["valores"]).eq("id", datos["id"]).execute())
            if not filas:  # para la base, no encontrar qué cambiar no es un error
                raise Rechazada(f"no existe {datos['id']}")
        else:
            archivo = Path(datos)
            if not archivo.exists():
                raise Rechazada(f"falta el archivo {archivo}")
            bucket, _, nombre = destino.partition("/")
            await self._llamar(lambda: self._cliente.storage.from_(bucket).upload(
                nombre, archivo.read_bytes(), {"upsert": "true", "content-type": "application/vnd.apache.parquet"}))

    async def _llamar(self, hacer: Callable[[], Awaitable[Any]]) -> Any:
        """Separa lo que se arregla solo (sin red, base reiniciándose) de lo que no."""
        try:
            # Renueva el permiso si venció: el aviso automático de la librería se pierde si justo no
            # había red, y una sesión dura más que la hora que vale cada uno.
            if await self._cliente.auth.get_session() is None:
                raise Reintentable("hay que volver a entrar a la base")
            respuesta = await hacer()
        except (httpx.TransportError, AuthRetryableError) as e:
            raise Reintentable("la base no responde") from e
        except AuthError as e:
            raise Reintentable(f"hay que volver a entrar a la base ({e.message})") from e
        except APIError as e:
            raise _error(str(e.code or ""), e.message) from e
        except StorageApiError as e:
            raise _error(str(e.status), e.message) from e
        return getattr(respuesta, "data", None)


def _error(codigo: str, mensaje: str | None) -> Reintentable | Rechazada:
    """El código es de PostgREST (PGRST...), de Postgres (cinco caracteres) o de HTTP."""
    pasajero = (
        codigo.startswith(("PGRST00", "PGRST3"))  # sin conexión a la base; permiso vencido
        or (len(codigo) == 5 and codigo[:2] in ("08", "40", "53", "57"))  # conexión, bloqueos, recursos, reinicio
        or codigo in ("401", "408", "429")
        or (len(codigo) == 3 and codigo.startswith("5"))
    )
    texto = f"{mensaje} ({codigo})"
    return Reintentable(texto) if pasajero else Rechazada(texto, codigo)
