#!/usr/bin/env python3
"""Regenera el código generado de los contratos y los golden vectors.

El código generado no se edita a mano: se regenera con este script, y CI lo corre con
--verificar, que falla si algo difiere de lo que está en el repo (plan, §2; ADR-050, ADR-054).

Genera:
  shared/generado/catalogo_features.{h,c}     tabla del catálogo, desde shared/catalogo/features.toml
  shared/generado/mensajes.pb.{h,c}           nanopb, desde shared/mensajes/mensajes.proto (+ .options)
  shared/python/contratos/mensajes_pb2.py{,i} protobuf de Python, desde el mismo .proto
  shared/python/contratos/ble_uuids.py        UUID del servicio de la cintura, desde waist/cintura.gatt
  shared/tests/golden/cuantizar.csv           golden vector de la cuantización de la muestra

Se corre con el entorno de `contratos`, que tiene los generadores anclados:
  uv run --project src/firmware/shared/python python src/firmware/tools/generar.py
  uv run --project src/firmware/shared/python python src/firmware/tools/generar.py --verificar
"""

from __future__ import annotations

import argparse
import math
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
CABECERA = "GENERADO por src/firmware/tools/generar.py: no editar a mano."

ARCHIVOS = (
    "shared/generado/catalogo_features.h",
    "shared/generado/catalogo_features.c",
    "shared/generado/mensajes.pb.h",
    "shared/generado/mensajes.pb.c",
    "shared/python/contratos/mensajes_pb2.py",
    "shared/python/contratos/mensajes_pb2.pyi",
    "shared/python/contratos/ble_uuids.py",
    "shared/tests/golden/cuantizar.csv",
)


def escribir(ruta: Path, texto: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8", newline="\n")


# --- Catálogo -----------------------------------------------------------------------------------

def gen_catalogo(raiz: Path) -> None:
    from contratos import catalogo

    cat = catalogo.cargar(FW / "shared/catalogo/features.toml")
    bits = "\n".join(
        f"#define FEATURE_{b.upper():<16} (1u << {i})" for i, b in enumerate(catalogo.BANDERAS)
    )
    instancias = ",\n".join(
        f"    FEATURE_INSTANCIAS_{nombre.upper()} = {i}" for i, nombre in enumerate(catalogo.INSTANCIAS)
    )
    h = f"""/* {CABECERA}
 * Fuente: shared/catalogo/features.toml (ADR-021, ADR-054). La ficha de cada feature, no su
 * matemática: cada feature se implementa en C y en Python y se reconcilia con golden vectors.
 */
#ifndef MARCHA_CATALOGO_FEATURES_H
#define MARCHA_CATALOGO_FEATURES_H

#include <stdint.h>

#define CATALOGO_FORMATO {catalogo.FORMATO}
#define CATALOGO_N_FEATURES {len(cat.features)}

typedef enum {{
    FEATURE_SCOPE_FOOT = 0,
    FEATURE_SCOPE_BILATERAL = 1,
    FEATURE_SCOPE_TRUNK = 2
}} feature_scope_t;

typedef enum {{
{instancias}
}} feature_instancias_t;

/* Banderas: requisitos (eventos y módulos de cómputo) y entradas (señales del crudo). */
{bits}

typedef struct {{
    uint8_t id;
    char bloque;
    uint8_t scope;      /* feature_scope_t */
    uint8_t instancias; /* feature_instancias_t */
    uint32_t banderas;
    uint64_t depende_de; /* bit i = la feature i */
}} feature_ficha_t;

extern const feature_ficha_t CATALOGO_FEATURES[CATALOGO_N_FEATURES];

/* La ficha de una feature, o NULL si el id no existe. */
const feature_ficha_t *catalogo_buscar(uint8_t id);

#endif /* MARCHA_CATALOGO_FEATURES_H */
"""
    filas = []
    for f in cat.features:
        depende = sum(1 << d for d in f.depende_de)
        filas.append(
            f"    {{{f.id:>2}, '{f.bloque}', FEATURE_SCOPE_{f.scope.upper()}, "
            f"FEATURE_INSTANCIAS_{f.instancias.upper()}, 0x{f.banderas:05x}u, 0x{depende:016x}ull}}, /* {f.nombre} */"
        )
    c = f"""/* {CABECERA}
 * Fuente: shared/catalogo/features.toml.
 */
#include "catalogo_features.h"

#include <stddef.h>

const feature_ficha_t CATALOGO_FEATURES[CATALOGO_N_FEATURES] = {{
{chr(10).join(filas)}
}};

const feature_ficha_t *catalogo_buscar(uint8_t id) {{
    for (size_t i = 0; i < CATALOGO_N_FEATURES; i++) {{
        if (CATALOGO_FEATURES[i].id == id) {{
            return &CATALOGO_FEATURES[i];
        }}
    }}
    return NULL;
}}
"""
    escribir(raiz / "shared/generado/catalogo_features.h", h)
    escribir(raiz / "shared/generado/catalogo_features.c", c)


# --- Mensajes -----------------------------------------------------------------------------------

def gen_nanopb(raiz: Path) -> None:
    salida = raiz / "shared/generado"
    salida.mkdir(parents=True, exist_ok=True)
    origen = FW / "shared/mensajes"
    subprocess.run(
        [sys.executable, "-m", "nanopb.generator.nanopb_generator", "-q",
         "-I", str(origen), "-D", str(salida), str(origen / "mensajes.proto")],
        check=True,
    )


def gen_python_pb(raiz: Path) -> None:
    salida = raiz / "shared/python/contratos"
    salida.mkdir(parents=True, exist_ok=True)
    origen = FW / "shared/mensajes"
    subprocess.run(
        [sys.executable, "-m", "grpc_tools.protoc", f"-I{origen}",
         f"--python_out={salida}", f"--pyi_out={salida}", str(origen / "mensajes.proto")],
        check=True,
    )


# --- UUID del enlace BLE --------------------------------------------------------------------------

NOMBRES_BLE = ("marcha", "stream", "zancadas", "estado", "control", "ota")


def gen_ble_uuids(raiz: Path) -> None:
    uuid = r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
    encontrados: dict[str, tuple[str, str]] = {}
    nombre = None
    for linea in (FW / "waist/cintura.gatt").read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if m := re.match(r"//\s*(\w+):", linea):
            nombre = m.group(1)
            continue
        if m := re.match(rf"(PRIMARY_SERVICE|CHARACTERISTIC),\s*{uuid}\s*(?:,\s*(.*?))?,?\s*$", linea):
            if nombre is None:
                sys.exit(f"cintura.gatt: falta el comentario '// <nombre>:' antes de {m.group(2)}")
            encontrados[nombre] = (m.group(2).lower(), (m.group(3) or "").rstrip(", "))
            nombre = None
    if tuple(encontrados) != NOMBRES_BLE:
        sys.exit(f"cintura.gatt: se esperaban {NOMBRES_BLE} en ese orden y hay {tuple(encontrados)}")
    servicio = encontrados["marcha"][0]
    caracteristicas = {n: v for n, v in encontrados.items() if n != "marcha"}
    lineas = [
        f'"""{CABECERA}',
        "",
        "UUID del servicio propio de la cintura (ADR-051), desde src/firmware/waist/cintura.gatt.",
        '"""',
        "",
        f'SERVICIO = "{servicio}"',
        *(f'{n.upper()} = "{u}"' for n, (u, _) in caracteristicas.items()),
        "",
        "CARACTERISTICAS = {",
        *(f'    "{n}": {n.upper()},' for n in caracteristicas),
        "}",
        "",
        "# Propiedades tal como están en el .gatt.",
        "PROPIEDADES = {",
        *(f'    "{n}": "{p}",' for n, (_, p) in caracteristicas.items()),
        "}",
        "",
    ]
    escribir(raiz / "shared/python/contratos/ble_uuids.py", "\n".join(lineas))


# --- Golden vectors -------------------------------------------------------------------------------

def _bits(x: float) -> str:
    return format(struct.unpack("<I", struct.pack("<f", x))[0], "08x")


def gen_golden(raiz: Path) -> None:
    """Golden vector de muestra_cuantizar(): la función pura de ejemplo del arnés C<->Python.

    La referencia es contratos.muestra.cuantizar (Python fija los vectores, plan §2). Los valores
    van como el patrón de bits del float32, para que C y Python lean exactamente el mismo número.
    """
    from contratos import muestra

    factores = (muestra.FACTOR_ACEL, muestra.FACTOR_GIRO, muestra.FACTOR_ANGULO)
    especiales = [
        0.0, -0.0, 1.0, -1.0, 0.25, -0.25, 0.125, -0.125, 0.0625, -0.0625,  # mitades exactas
        0.0005, -0.0005, 0.0015, 0.0025, -0.0025, 0.05, 0.15, 0.35, -0.35,
        16.0, -16.0, 17.0, -17.0, 32.7665, 32.767, 32.7675, 33.0, -33.0,
        2000.0, -2000.0, 3276.6, 3276.65, 3276.7, -3276.65, 327.66, 327.665, 327.67, -327.665,
        180.0, -180.0, 1e-30, 1e30, -1e30, math.inf, -math.inf, math.nan,
        1.401298464324817e-45,  # el menor float32 positivo
    ]
    rng = random.Random(20261201)
    filas = ["valor_bits,factor,esperado"]
    for factor in factores:
        alcance = 32767 / factor
        valores = list(especiales)
        valores += [rng.uniform(-1.1 * alcance, 1.1 * alcance) for _ in range(200)]
        valores += [rng.choice((-1, 1)) * 10 ** rng.uniform(-6, 1) for _ in range(100)]
        # Valores cuyo producto cae justo en una mitad, en float32.
        valores += [(n + 0.5) / factor for n in rng.sample(range(-32767, 32767), 50)]
        for v in valores:
            v32 = muestra.a_float32(v)
            filas.append(f"{_bits(v32)},{factor:g},{muestra.cuantizar(v32, factor)}")
    escribir(raiz / "shared/tests/golden/cuantizar.csv", "\n".join(filas) + "\n")


# --------------------------------------------------------------------------------------------------

def generar(raiz: Path) -> None:
    gen_catalogo(raiz)
    gen_nanopb(raiz)
    gen_python_pb(raiz)
    gen_ble_uuids(raiz)
    gen_golden(raiz)


def normalizado(ruta: Path) -> bytes:
    return ruta.read_bytes().replace(b"\r\n", b"\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--verificar", action="store_true",
                        help="no escribe nada: falla si lo generado difiere de lo que está en el repo")
    args = parser.parse_args()
    if not args.verificar:
        generar(FW)
        print("Regenerado:\n  " + "\n  ".join(ARCHIVOS))
        return
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        generar(raiz)
        distintos = [
            a for a in ARCHIVOS
            if not (FW / a).exists() or normalizado(FW / a) != normalizado(raiz / a)
        ]
        sobrantes = sorted(
            str(p.relative_to(raiz)).replace("\\", "/") for p in raiz.rglob("*")
            if p.is_file() and str(p.relative_to(raiz)).replace("\\", "/") not in ARCHIVOS
        )
    if sobrantes:
        sys.exit(f"El generador produjo archivos que no están en ARCHIVOS: {sobrantes}")
    if distintos:
        print("El código generado no coincide con sus fuentes. Correr tools/generar.py y commitear:")
        for a in distintos:
            print(f"  {a}")
        sys.exit(1)
    print(f"Código generado al día ({len(ARCHIVOS)} archivos).")


if __name__ == "__main__":
    main()
