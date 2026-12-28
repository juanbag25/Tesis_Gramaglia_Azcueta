#!/usr/bin/env python3
"""La base local en un comando: levantarla, rehacerla, probarla y sacar el snapshot (ADR-045).

    uv run src/db/scripts/db.py levantar        # base, login, API y storage, en Docker
    uv run src/db/scripts/db.py resetear        # rehace la base: todas las migraciones y el seed
    uv run src/db/scripts/db.py probar          # la suite pgTAP de supabase/tests
    uv run src/db/scripts/db.py snapshot        # regenera schema.sql; con --verificar, falla si difiere
    uv run src/db/scripts/db.py migracion NOMBRE  # crea supabase/migrations/<fecha>_NOMBRE.sql, vacía
    uv run src/db/scripts/db.py apagar          # frena los contenedores; los datos quedan (--borrar los tira)

Hace falta Docker andando y la CLI de Supabase en la versión anclada: npm ci --prefix src/db.
Todo corre contra la base local: ningún comando de acá toca la nube.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DB = Path(__file__).resolve().parents[1]
SNAPSHOT = DB / "schema.sql"
SEED = DB / "supabase" / "seed.sql"
ENTORNO = DB / ".env.local"  # git lo ignora
CLI = DB / "node_modules" / ".bin" / ("supabase.cmd" if sys.platform == "win32" else "supabase")

ENCABEZADO = """\
-- GENERADO: no editar a mano (ADR-045).
--
-- Foto del esquema que arman las migraciones de src/db/supabase/migrations/, para leerlo de un
-- vistazo. La regenera `uv run src/db/scripts/db.py snapshot`, y CI falla si no coincide con las
-- migraciones. Para cambiar el esquema se agrega una migracion (src/db/README.md).
--
-- Lo que no aparece aca esta en las migraciones, junto con los comentarios que explican cada tabla:
-- las particiones de cada mes (sus nombres dependen de la fecha), las extensiones, la configuracion
-- de pg_partman, los trabajos de pg_cron y los buckets del storage con sus politicas.
"""


def entorno() -> dict[str, str]:
    env = {**os.environ, "DO_NOT_TRACK": "1"}  # la CLI manda telemetría si no se le dice que no
    if not env.get("CI"):
        # Las imágenes reducidas pesan la quinta parte; CI prueba con las normales.
        env.setdefault("SUPABASE_USE_SLIM_IMAGES", "true")
    return env


def cli(*args: str, **kw) -> subprocess.CompletedProcess:
    if not CLI.exists():
        sys.exit("No está la CLI de Supabase. Instalarla con: npm ci --prefix src/db")
    if not shutil.which("docker") or subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        sys.exit("Docker no responde. Abrir Docker Desktop, esperar a que arranque y repetir.")
    print("+ supabase", " ".join(args), file=sys.stderr, flush=True)
    # Sin entrada estándar: `migration new` se quedaría esperando que le escriban el SQL.
    return subprocess.run([str(CLI), "--workdir", str(DB), *args], stdin=subprocess.DEVNULL, env=entorno(), **kw)


def sentencias(sql: str) -> list[str]:
    """Separa el volcado en sentencias; los cuerpos de función ($$ ... $$) quedan enteros."""
    salida: list[str] = []
    actual: list[str] = []
    en_cuerpo = False
    for linea in sql.splitlines():
        if not actual and not linea.strip():
            continue
        actual.append(linea.rstrip())
        if len(re.findall(r"\$\w*\$", linea)) % 2:
            en_cuerpo = not en_cuerpo
        if not en_cuerpo and linea.rstrip().endswith(";"):
            salida.append("\n".join(actual))
            actual = []
    if actual:
        raise ValueError(f"sentencia sin terminar en el volcado: {actual[0]}")
    return salida


def sin_comillas(sentencia: str) -> str:
    """"strides" -> strides, salvo adentro de un literal o del cuerpo de una función."""
    return re.sub(
        r"""\$(\w*)\$.*?\$\1\$|'(?:[^']|'')*'|"([a-z_][a-z0-9_]*)\"""",
        lambda m: m.group(2) or m.group(0),
        sentencia,
        flags=re.S,
    )


def limpiar(volcado: str) -> str:
    """El volcado de la CLI sin las particiones hijas ni las líneas que no dicen nada del esquema."""
    hijas = set(re.findall(r'ATTACH PARTITION "public"\."([^"]+)"', volcado))  # tablas e índices
    partes = [ENCABEZADO]
    anterior = ""
    for s in sentencias(volcado):
        if hijas.intersection(re.findall(r'"([^"]+)"', s)):
            continue
        if re.match(r"SET |SELECT pg_catalog\.set_config|ALTER .* OWNER TO ", s):
            continue
        s = sin_comillas(s)
        # Las de una línea del mismo tipo van juntas; el resto, separadas por un renglón.
        juntas = "\n" not in s + anterior and s.split()[:1] == anterior.split()[:1]
        partes.append(s if juntas else "\n" + s)
        anterior = s
    return "\n".join(partes) + "\n"


def snapshot(verificar: bool) -> None:
    r = cli("db", "dump", "--schema", "public,private", capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        sys.exit(f"No se pudo volcar el esquema (¿está levantada la base?):\n{r.stderr}")
    nuevo = limpiar(r.stdout)
    if not verificar:
        SNAPSHOT.write_text(nuevo, encoding="utf-8", newline="\n")
        print(f"{SNAPSHOT.name}: {len(nuevo.splitlines())} líneas")
        return
    actual = SNAPSHOT.read_text(encoding="utf-8")
    if actual == nuevo:
        print(f"{SNAPSHOT.name} coincide con las migraciones")
        return
    diferencia = difflib.unified_diff(actual.splitlines(), nuevo.splitlines(), "schema.sql", "migraciones", lineterm="")
    print("\n".join(list(diferencia)[:80]))
    sys.exit("schema.sql no coincide con las migraciones: correr `uv run src/db/scripts/db.py snapshot` y commitearlo.")


def anotar_entorno() -> None:
    """Deja en .env.local cómo entrar a la base local: de ahí lo leen el host y el worker."""
    r = cli("status", "-o", "json", capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        sys.exit(f"La base arrancó, pero no informa sus claves:\n{r.stderr}")
    estado = json.loads(r.stdout)
    usuario = re.search(r"'([^']+@[^']+)',\s*extensions\.crypt\('([^']+)'", SEED.read_text(encoding="utf-8"))
    lineas = [
        "# GENERADO por `db.py levantar`: la base LOCAL, con las claves públicas de desarrollo de Supabase",
        "# y el usuario del seed. No sirven para ninguna otra base.",
        f"SUPABASE_URL={estado['API_URL']}",
        f"SUPABASE_PUBLISHABLE_KEY={estado['PUBLISHABLE_KEY']}",
        f"SUPABASE_SECRET_KEY={estado['SECRET_KEY']}",
        f"MARCHA_USUARIO={usuario[1]}",
        f"MARCHA_CLAVE={usuario[2]}",
    ]
    ENTORNO.write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")
    print(f"Cómo entrar a la base local: {ENTORNO.relative_to(DB.parents[1]).as_posix()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="orden", required=True)
    sub.add_parser("levantar", help="arranca los contenedores; la primera vez aplica las migraciones y el seed")
    sub.add_parser("resetear", help="borra la base local y la rehace desde las migraciones y el seed")
    p = sub.add_parser("probar", help="corre la suite pgTAP")
    p.add_argument("archivos", nargs="*", help="sólo estos tests (por omisión, todos)")
    p = sub.add_parser("snapshot", help="regenera schema.sql desde la base local")
    p.add_argument("--verificar", action="store_true", help="no escribe: falla si schema.sql no coincide")
    p = sub.add_parser("migracion", help="crea una migración vacía con la fecha y hora de ahora")
    p.add_argument("nombre", help="en minúsculas y con guiones bajos, p. ej. agrega_columna_x")
    p = sub.add_parser("apagar", help="frena los contenedores")
    p.add_argument("--borrar", action="store_true", help="tira también los datos de la base local")
    args = parser.parse_args()

    if args.orden == "snapshot":
        snapshot(args.verificar)
        return
    ordenes = {
        "levantar": lambda: ("start",),
        "resetear": lambda: ("db", "reset"),
        "probar": lambda: ("test", "db", *(str(Path(a).resolve()) for a in args.archivos)),
        "migracion": lambda: ("migration", "new", args.nombre),
        "apagar": lambda: ("stop", *(["--no-backup"] if args.borrar else [])),
    }
    codigo = cli(*ordenes[args.orden]()).returncode
    if args.orden == "levantar" and codigo == 0:
        anotar_entorno()
    sys.exit(codigo)


if __name__ == "__main__":
    main()
