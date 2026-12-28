"""La base local de verdad, para los tests de integración (test_base.py).

Se levanta con `uv run src/db/scripts/db.py levantar`. Si no responde, esos tests se saltean; con
MARCHA_EXIGIR_BASE=1 (CI) fallan.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Iterator
from uuid import uuid4

import httpx
import pytest
from supabase import Client, create_client

from host import config
from host.base import Base

# En el orden que piden las FK.
TABLAS = ("raw_blobs", "gait_events", "strides", "device_status", "sessions", "patient_access")


@pytest.fixture(scope="session")
def entorno() -> config.Config:
    try:
        c = config.leer()
        httpx.get(f"{c.url}/auth/v1/health", headers={"apikey": c.clave_publicable}, timeout=5).raise_for_status()
        assert c.usuario and c.clave and httpx.URL(c.url).host == "127.0.0.1"
    except (SystemExit, httpx.HTTPError, AssertionError) as e:
        if os.environ.get("MARCHA_EXIGIR_BASE") == "1":
            pytest.fail(f"no está la base local: {e!r}")
        pytest.skip("no está la base local (src/db/scripts/db.py levantar)")
    return c


@pytest.fixture(scope="session")
def admin(entorno: config.Config) -> Client:
    """service_role, sólo para mirar y limpiar: el host no usa nunca esta clave."""
    lineas = config.ENTORNO_LOCAL.read_text(encoding="utf-8").splitlines()
    return create_client(entorno.url, dict(l.split("=", 1) for l in lineas if "=" in l)["SUPABASE_SECRET_KEY"])


@pytest.fixture
def paciente(entorno: config.Config, admin: Client) -> Iterator[str]:
    """Un paciente nuevo, que después se borra con todo lo suyo."""
    async def crear() -> str:
        base = await Base.entrar(entorno, entorno.usuario, entorno.clave)
        try:
            return await base.crear_paciente(f"PRUEBA-{uuid4().hex[:8]}", "affected", "right")
        finally:
            await base.salir()

    id_ = asyncio.run(crear())
    yield id_
    archivos = [f["storage_url"].removeprefix("raw/") for f in
                admin.table("raw_blobs").select("storage_url, sessions!inner(patient_id)")
                .eq("sessions.patient_id", id_).execute().data]
    if archivos:
        admin.storage.from_("raw").remove(archivos)
    sesiones = [s["id"] for s in admin.table("sessions").select("id").eq("patient_id", id_).execute().data]
    for tabla in TABLAS:
        if tabla == "raw_blobs":
            admin.table(tabla).delete().in_("session_id", sesiones).execute()
        else:
            admin.table(tabla).delete().eq("patient_id", id_).execute()
    admin.table("patients").delete().eq("id", id_).execute()
