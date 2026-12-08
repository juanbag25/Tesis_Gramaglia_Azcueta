#!/usr/bin/env python3
"""Baja el SDK y las herramientas ancladas del firmware a ~/.pico-sdk.

Usa el mismo esquema de carpetas que la extensión oficial de VS Code
(~/.pico-sdk/<herramienta>/<versión>), así que las dos se pueden usar juntas: lo que baja una
lo encuentra la otra. Sirve para CI y para trabajar sin la extensión.

- El SDK, el toolchain y picotool se leen del bloque de la extensión en src/firmware/CMakeLists.txt.
- CMake, Ninja y las herramientas precompiladas del SDK (pioasm) se anclan acá, con los valores
  del bundle de la extensión para ese SDK (pico-vscode, data/<versión>/versionBundles.json).
- Cada descarga se verifica contra su SHA-256 oficial (GitHub o ARM).

Uso:
    uv run src/firmware/tools/instalar_toolchain.py                # todo
    uv run src/firmware/tools/instalar_toolchain.py --solo cmake,ninja
"""

from __future__ import annotations

import argparse
import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

RAIZ_FIRMWARE = Path(__file__).resolve().parents[1]

CMAKE_VERSION = "4.3.4"
NINJA_VERSION = "1.13.2"
SDK_TOOLS_TAG = "v2.3.1-0"  # release de raspberrypi/pico-sdk-tools con pioasm y picotool

ARM = "https://armkeil.blob.core.windows.net/developer/files/downloads/gnu"
GH = "https://github.com"

# (url, sha256) por plataforma. Las plataformas soportadas son las de CI y las computadoras
# de los autores con Windows o Linux; en macOS conviene la extensión de VS Code.
DESCARGAS: dict[str, dict[str, tuple[str, str]]] = {
    "toolchain/15_2_Rel1": {
        "win_x64": (
            f"{ARM}/15.2.rel1/binrel/arm-gnu-toolchain-15.2.rel1-mingw-w64-x86_64-arm-none-eabi.zip",
            "7936cac895611023ffb22a64b8e426098c7104cb689778c1894572ca840b9ece",
        ),
        "linux_x64": (
            f"{ARM}/15.2.rel1/binrel/arm-gnu-toolchain-15.2.rel1-x86_64-arm-none-eabi.tar.xz",
            "597893282ac8c6ab1a4073977f2362990184599643b4c5ee34870a8215783a16",
        ),
    },
    f"cmake/v{CMAKE_VERSION}": {
        "win_x64": (
            f"{GH}/Kitware/CMake/releases/download/v{CMAKE_VERSION}/cmake-{CMAKE_VERSION}-windows-x86_64.zip",
            "86e5fcafb38bdf58346a78b187c7b6b4f252ae5242cffe24c463a92bbd2e77d1",
        ),
        "linux_x64": (
            f"{GH}/Kitware/CMake/releases/download/v{CMAKE_VERSION}/cmake-{CMAKE_VERSION}-linux-x86_64.tar.gz",
            "ca6f08ccbd5e6b0a9068d33317d0d1aff7278d08cccaed4529b8fbead7942a68",
        ),
    },
    f"ninja/v{NINJA_VERSION}": {
        "win_x64": (
            f"{GH}/ninja-build/ninja/releases/download/v{NINJA_VERSION}/ninja-win.zip",
            "07fc8261b42b20e71d1720b39068c2e14ffcee6396b76fb7a795fb460b78dc65",
        ),
        "linux_x64": (
            f"{GH}/ninja-build/ninja/releases/download/v{NINJA_VERSION}/ninja-linux.zip",
            "5749cbc4e668273514150a80e387a957f933c6ed3f5f11e03fb30955e2bbead6",
        ),
    },
    "picotool/2.3.1": {
        "win_x64": (
            f"{GH}/raspberrypi/pico-sdk-tools/releases/download/{SDK_TOOLS_TAG}/picotool-2.3.1-x64-win.zip",
            "68730be0813f8f35be2cca147cf7f1572662d5dcf0f5ba468e02a6dd9e85db2b",
        ),
        "linux_x64": (
            f"{GH}/raspberrypi/pico-sdk-tools/releases/download/{SDK_TOOLS_TAG}/picotool-2.3.1-x86_64-lin.tar.gz",
            "878a1a1e7d8336b8be60300c7218f366d9790c0d3a211b181d6d172e80b1248e",
        ),
    },
    "tools/2.3.1": {
        "win_x64": (
            f"{GH}/raspberrypi/pico-sdk-tools/releases/download/{SDK_TOOLS_TAG}/pico-sdk-tools-2.3.1-x64-win.zip",
            "c5d18dae371eb088da61a038ccf56a23fbd19171a319461efebeae1646c06ade",
        ),
        "linux_x64": (
            f"{GH}/raspberrypi/pico-sdk-tools/releases/download/{SDK_TOOLS_TAG}/pico-sdk-tools-2.3.1-x86_64-lin.tar.gz",
            "39758f147a8e615f8c77586ce3c85a25c6728910a86612eea184fc86eb606992",
        ),
    },
}

# Carpetas que se aplanan: el archivo trae una sola carpeta raíz y la extensión guarda su contenido.
APLANAR = {"toolchain", "cmake"}


def plataforma() -> str:
    sistema = sys.platform
    maquina = platform.machine().lower()
    if sistema == "win32" and maquina in ("amd64", "x86_64"):
        return "win_x64"
    if sistema.startswith("linux") and maquina in ("x86_64", "amd64"):
        return "linux_x64"
    sys.exit(f"Plataforma no soportada por este script ({sistema}, {maquina}): usá la extensión de VS Code.")


def versiones_ancladas() -> dict[str, str]:
    texto = (RAIZ_FIRMWARE / "CMakeLists.txt").read_text(encoding="utf-8")
    versiones = dict(re.findall(r"^set\((sdkVersion|toolchainVersion|picotoolVersion) (\S+)\)", texto, re.M))
    faltan = {"sdkVersion", "toolchainVersion", "picotoolVersion"} - versiones.keys()
    if faltan:
        sys.exit(f"Faltan en CMakeLists.txt: {sorted(faltan)}")
    return versiones


def ejecutable(nombre: str) -> str:
    return nombre + (".exe" if sys.platform == "win32" else "")


def ya_instalado(componente: str, carpeta: Path) -> bool:
    """Mira el archivo clave de cada componente: sirve aunque lo haya bajado la extensión."""
    clave = {
        "sdk": carpeta / "pico_sdk_init.cmake",
        "toolchain": carpeta / "bin" / ejecutable("arm-none-eabi-gcc"),
        "cmake": carpeta / "bin" / ejecutable("cmake"),
        "ninja": carpeta / ejecutable("ninja"),
        "picotool": carpeta / "picotool" / ejecutable("picotool"),
        "tools": carpeta / "pioasm" / ejecutable("pioasm"),
    }[componente]
    if componente == "sdk":
        return clave.exists() and (carpeta / "lib" / "btstack" / "src").is_dir()
    return clave.exists()


def bajar(url: str, sha256: str, destino: Path, intentos: int = 4) -> None:
    for intento in range(1, intentos + 1):
        print(f"  bajando {url}" + (f" (intento {intento})" if intento > 1 else ""))
        h = hashlib.sha256()
        try:
            with urllib.request.urlopen(url, timeout=60) as r, open(destino, "wb") as f:
                while bloque := r.read(1 << 20):
                    h.update(bloque)
                    f.write(bloque)
        except OSError as e:  # cortes de red: se reintenta desde cero
            print(f"  falló: {e}")
            continue
        if h.hexdigest() != sha256:
            sys.exit(f"SHA-256 no coincide para {url}:\n  esperado {sha256}\n  obtenido {h.hexdigest()}")
        return
    sys.exit(f"No se pudo bajar {url} en {intentos} intentos.")


def extraer(archivo: Path, destino: Path, aplanar: bool) -> None:
    tmp = destino.with_name(destino.name + ".extrayendo")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    if archivo.suffix == ".zip":
        with zipfile.ZipFile(archivo) as z:
            for info in z.infolist():
                ruta = Path(z.extract(info, tmp))
                modo = info.external_attr >> 16
                if modo and not info.is_dir():
                    os.chmod(ruta, modo)  # zip no conserva los permisos de ejecución por sí solo
    else:
        with tarfile.open(archivo) as t:
            t.extractall(tmp, filter="tar")
    raiz = tmp
    hijos = list(tmp.iterdir())
    if aplanar and len(hijos) == 1 and hijos[0].is_dir():
        raiz = hijos[0]
    shutil.rmtree(destino, ignore_errors=True)
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(raiz), str(destino))
    shutil.rmtree(tmp, ignore_errors=True)


def instalar_sdk(version: str, carpeta: Path) -> None:
    print(f"  clonando pico-sdk {version} con sus submódulos")
    shutil.rmtree(carpeta, ignore_errors=True)
    carpeta.parent.mkdir(parents=True, exist_ok=True)
    git = ["git", "-c", "advice.detachedHead=false", "-c", "core.longpaths=true"]
    subprocess.run(
        [*git, "clone", "--depth", "1", "--branch", version,
         "https://github.com/raspberrypi/pico-sdk.git", str(carpeta)],
        check=True,
    )
    subprocess.run([*git, "-C", str(carpeta), "submodule", "update", "--init", "--depth", "1"], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--destino", type=Path, default=Path.home() / ".pico-sdk")
    parser.add_argument("--solo", default="sdk,toolchain,cmake,ninja,picotool,tools",
                        help="componentes separados por coma")
    args = parser.parse_args()

    v = versiones_ancladas()
    plat = plataforma()
    componentes = {
        "sdk": f"sdk/{v['sdkVersion']}",
        "toolchain": f"toolchain/{v['toolchainVersion']}",
        "cmake": f"cmake/v{CMAKE_VERSION}",
        "ninja": f"ninja/v{NINJA_VERSION}",
        "picotool": f"picotool/{v['picotoolVersion']}",
        "tools": f"tools/{v['sdkVersion']}",
    }
    pedidos = [c.strip() for c in args.solo.split(",") if c.strip()]
    for c in pedidos:
        if c not in componentes:
            sys.exit(f"Componente desconocido: {c} (válidos: {', '.join(componentes)})")

    for c in pedidos:
        relativa = componentes[c]
        carpeta = args.destino / relativa
        if ya_instalado(c, carpeta):
            print(f"{relativa}: ya está")
            continue
        print(f"{relativa}: instalando")
        if c == "sdk":
            instalar_sdk(v["sdkVersion"], carpeta)
            continue
        if relativa not in DESCARGAS:
            sys.exit(f"No hay descarga anclada para {relativa}: actualizá DESCARGAS en este script.")
        url, sha = DESCARGAS[relativa][plat]
        with tempfile.TemporaryDirectory() as tmp:
            archivo = Path(tmp) / url.rsplit("/", 1)[1]
            bajar(url, sha, archivo)
            extraer(archivo, carpeta, aplanar=c in APLANAR)
        if not ya_instalado(c, carpeta):
            sys.exit(f"{relativa}: la instalación no dejó el ejecutable esperado en {carpeta}")
    print("Listo.")


if __name__ == "__main__":
    main()
