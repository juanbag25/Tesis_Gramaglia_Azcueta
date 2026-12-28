"""La base local con una sesión recién grabada, para los tests de integración (test_base.py).

La graba el host, con su programa y su entorno, como lo haría una persona desde la terminal: así la
cadena de la etapa 2 del plan se prueba entera. Si la base no responde, esos tests se saltean; con
MARCHA_EXIGIR_BASE=1 (CI) fallan.
"""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from supabase import Client

from worker.base import Base, Sesion

HOST = Path(__file__).parents[2] / "host"
DURACION_S, PERDIDAS = 60.0, 0.01


@pytest.fixture(scope="session")
def base() -> Base:
    try:
        base = Base.conectar()
        url = httpx.URL(str(base._cliente.supabase_url))
        assert url.host == "127.0.0.1"  # estos tests graban y borran
        httpx.get(url, timeout=5)  # cualquier respuesta sirve: está levantada
    except (RuntimeError, httpx.HTTPError, AssertionError) as e:
        if os.environ.get("MARCHA_EXIGIR_BASE") == "1":
            pytest.fail(f"no está la base local: {e!r}")
        pytest.skip("no está la base local (src/db/scripts/db.py levantar)")
    return base


@pytest.fixture(scope="session")
def admin(base: Base) -> Client:
    return base._cliente


@pytest.fixture(scope="session")
def sesion(base: Base, admin: Client, tmp_path_factory: pytest.TempPathFactory) -> Iterator[Sesion]:
    entorno = {c: v for c, v in os.environ.items() if c != "VIRTUAL_ENV"}  # el del worker no le sirve al host
    entorno |= {"MARCHA_DATOS": str(tmp_path_factory.mktemp("datos")), "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run(
        [os.environ.get("UV", "uv"), "run", "--locked", "--project", str(HOST), "python", "-m", "host", "sintetica",
         "--duracion", str(DURACION_S), "--perdidas", str(PERDIDAS)],
        env=entorno, capture_output=True, encoding="utf-8", timeout=120)
    grabada = re.search(r"Sesión (\S+) de SINTETICO-SANO", r.stdout)
    assert r.returncode == 0 and grabada, r.stdout + r.stderr
    yield base.sesion(grabada[1])

    archivos = admin.table("raw_blobs").select("storage_url").eq("session_id", grabada[1]).execute().data
    admin.storage.from_("raw").remove([a["storage_url"].removeprefix("raw/") for a in archivos])
    for tabla in ("raw_blobs", "gait_events", "strides", "device_status"):  # en el orden que piden las FK
        admin.table(tabla).delete().eq("session_id", grabada[1]).execute()
    admin.table("sessions").delete().eq("id", grabada[1]).execute()
