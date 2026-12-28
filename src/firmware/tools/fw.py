#!/usr/bin/env python3
"""Un comando para compilar, otro para grabar y otro para los tests de C (plan, etapa 1).

    uv run src/firmware/tools/fw.py compilar            # todos, para la placa elegida
    uv run src/firmware/tools/fw.py grabar sensores     # o plantilla, o cintura; con el Pico por USB
    uv run src/firmware/tools/fw.py probar              # el C puro de shared/ y sus tests, en la PC

Usa CMake, Ninja y picotool de ~/.pico-sdk en las versiones ancladas (tools/instalar_toolchain.py
las baja; la extensión de VS Code usa las mismas carpetas). Compila en src/firmware/build/<placa>.

Grabar por USB obliga a enchufar el Pico: con la celda en VSYS, abrir antes el switch
(esquema_alimentacion.md §5, paso 7). Con una sonda de depuración se graba por SWD, sin USB.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
CONSTRUCCION = FW / "build"
EXE = ".exe" if sys.platform == "win32" else ""

sys.path.insert(0, str(Path(__file__).resolve().parent))
from instalar_toolchain import CMAKE_VERSION, NINJA_VERSION  # noqa: E402

FIRMWARES = {
    "plantilla": "insole/plantilla",
    "cintura": "waist/cintura",
    "sensores": "bench/sensores/sensores",  # prueba de banco B5 y B6: ver tools/capturar.py
}


def versiones() -> dict[str, str]:
    texto = (FW / "CMakeLists.txt").read_text(encoding="utf-8")
    return dict(re.findall(r"^set\((sdkVersion|toolchainVersion|picotoolVersion) (\S+)\)", texto, re.M))


def herramienta(relativa: str) -> str:
    ruta = Path.home() / ".pico-sdk" / relativa
    if not ruta.exists():
        sys.exit(f"No está {ruta}. Instalar con: uv run src/firmware/tools/instalar_toolchain.py")
    return str(ruta)


def cmake() -> str:
    return herramienta(f"cmake/v{CMAKE_VERSION}/bin/cmake{EXE}")


def ctest() -> str:
    return herramienta(f"cmake/v{CMAKE_VERSION}/bin/ctest{EXE}")


def ninja() -> str:
    return herramienta(f"ninja/v{NINJA_VERSION}/ninja{EXE}")


def compilador_pc() -> str:
    """gcc (o cc) de la computadora: en Windows, el de WinLibs (winget) aunque no esté en el PATH."""
    for nombre in ("gcc", "cc", "clang"):
        if encontrado := shutil.which(nombre):
            return encontrado
    if sys.platform == "win32":
        paquetes = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
        for gcc in paquetes.glob("BrechtSanders.WinLibs*/mingw64/bin/gcc.exe"):
            return str(gcc)
    sys.exit("No hay compilador de C para la PC (en Windows: winget install BrechtSanders.WinLibs.POSIX.UCRT).")


def correr(comando: list[str], **kw) -> None:
    print("+", " ".join(comando), flush=True)
    subprocess.run(comando, check=True, **kw)


def compilar(placa: str, limpiar: bool) -> Path:
    destino = CONSTRUCCION / placa
    if limpiar:
        shutil.rmtree(destino, ignore_errors=True)
    correr([cmake(), "-S", str(FW), "-B", str(destino), "-G", "Ninja",
            f"-DCMAKE_MAKE_PROGRAM={ninja()}", f"-DPLACA={placa}", "-DCMAKE_BUILD_TYPE=Release",
            f"-DPython3_EXECUTABLE={sys.executable}"])
    correr([cmake(), "--build", str(destino)])
    for nombre, ruta in FIRMWARES.items():
        uf2 = destino / f"{ruta}.uf2"
        print(f"{nombre}: {uf2 if uf2.exists() else 'NO SE GENERÓ'}")
    return destino


def grabar(firmware: str, placa: str) -> None:
    uf2 = CONSTRUCCION / placa / f"{FIRMWARES[firmware]}.uf2"
    if not uf2.exists():
        sys.exit(f"No está {uf2}: compilar primero.")
    picotool = herramienta(f"picotool/{versiones()['picotoolVersion']}/picotool/picotool{EXE}")
    # -x: arranca al terminar; -f: si el firmware que corre tiene la interfaz de reset por USB,
    # lo pasa solo a BOOTSEL.
    try:
        correr([picotool, "load", "-x", "-f", str(uf2)])
    except subprocess.CalledProcessError:
        sys.exit("\nNo se grabó. Si el Pico trae otro firmware, desenchufarlo, volver a enchufarlo con el botón "
                 "BOOTSEL apretado y repetir.")


def probar(limpiar: bool) -> None:
    destino = CONSTRUCCION / "pc"
    if limpiar:
        shutil.rmtree(destino, ignore_errors=True)
    correr([cmake(), "-S", str(FW), "-B", str(destino), "-G", "Ninja",
            f"-DCMAKE_MAKE_PROGRAM={ninja()}", "-DMARCHA_PC=ON", "-DCMAKE_BUILD_TYPE=Debug",
            f"-DCMAKE_C_COMPILER={compilador_pc()}"])
    correr([cmake(), "--build", str(destino)])
    correr([ctest(), "--test-dir", str(destino), "--output-on-failure"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="accion", required=True)
    c = sub.add_parser("compilar", help="compila todos los firmwares")
    c.add_argument("--placa", default="banco_pico2w")
    c.add_argument("--limpiar", action="store_true", help="borra la carpeta de compilación antes")
    g = sub.add_parser("grabar", help="graba un firmware por USB con picotool")
    g.add_argument("firmware", choices=sorted(FIRMWARES))
    g.add_argument("--placa", default="banco_pico2w")
    p = sub.add_parser("probar", help="compila y corre los tests de C en la PC")
    p.add_argument("--limpiar", action="store_true")
    args = parser.parse_args()
    if args.accion == "compilar":
        compilar(args.placa, args.limpiar)
    elif args.accion == "grabar":
        grabar(args.firmware, args.placa)
    else:
        probar(args.limpiar)


if __name__ == "__main__":
    main()
