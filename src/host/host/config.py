"""De dónde saca el host la dirección de la base, el usuario y la carpeta de datos.

Mandan las variables de entorno; las que falten se buscan en el archivo que deja `db.py levantar`
para la base local (src/db/.env.local, que git ignora). Para la base remota (compuerta G1) se
definen las variables o se apunta MARCHA_ENTORNO a otro archivo.

    SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY    la base; la clave publicable no es secreta
    MARCHA_USUARIO, MARCHA_CLAVE              el investigador; sin ellas, el panel las pide
    MARCHA_DATOS                              carpeta de la cola y del crudo (src/host/data)

El host no lee nunca la clave secreta: escribe con el usuario del investigador, y la RLS decide qué
puede tocar (ADR-032, ADR-047).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from importlib.metadata import version
from pathlib import Path

HOST = Path(__file__).resolve().parents[1]
ENTORNO_LOCAL = HOST.parent / "db" / ".env.local"
VERSION = version("marcha-host")  # sessions.host_app_version (ADR-034)


@dataclass(frozen=True)
class Config:
    url: str
    clave_publicable: str
    usuario: str = ""
    clave: str = field(default="", repr=False)
    datos: Path = HOST / "data"


def leer() -> Config:
    archivo = Path(os.environ.get("MARCHA_ENTORNO") or ENTORNO_LOCAL)
    valores: dict[str, str] = {}
    if archivo.exists():
        lineas = archivo.read_text(encoding="utf-8").splitlines()
        valores = dict(l.split("=", 1) for l in lineas if "=" in l and not l.startswith("#"))
    valores |= {c: v for c, v in os.environ.items() if v}
    faltan = [c for c in ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY") if not valores.get(c)]
    if faltan:
        raise SystemExit(f"Falta {' y '.join(faltan)}. Para la base local: uv run src/db/scripts/db.py levantar")
    return Config(
        url=valores["SUPABASE_URL"],
        clave_publicable=valores["SUPABASE_PUBLISHABLE_KEY"],
        usuario=valores.get("MARCHA_USUARIO", ""),
        clave=valores.get("MARCHA_CLAVE", ""),
        datos=Path(valores.get("MARCHA_DATOS") or HOST / "data"),
    )
