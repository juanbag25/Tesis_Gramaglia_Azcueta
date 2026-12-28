# Firmware de las plantillas y la cintura: C con el Pico SDK, bare-metal (ADR-010, ADR-025).
#
# Dos modos de compilación:
#   - firmware (por defecto): `plantilla`, `cintura` y las pruebas de banco (bench/), para la placa
#     elegida con PLACA.
#   - MARCHA_PC=ON: sólo el C puro de shared/ y sus tests, con el compilador de la computadora
#     y sin el Pico SDK. Es el lado C del arnés C<->Python (ADR-021, nota del 2026-11-08).
#
# Comandos (README de esta carpeta): tools/fw.py compilar | grabar | probar.
cmake_minimum_required(VERSION 3.13)

set(CMAKE_C_STANDARD 11)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

# Versiones ancladas del SDK, el toolchain y picotool. Las lee la extensión oficial de VS Code
# y también tools/instalar_toolchain.py (CI y línea de comandos): se cambian sólo acá.
# == DO NOT EDIT THE FOLLOWING LINES for the Raspberry Pi Pico VS Code Extension to work ==
if(WIN32)
    set(USERHOME $ENV{USERPROFILE})
else()
    set(USERHOME $ENV{HOME})
endif()
set(sdkVersion 2.3.1)
set(toolchainVersion 15_2_Rel1)
set(picotoolVersion 2.3.1)
set(picoVscode ${USERHOME}/.pico-sdk/cmake/pico-vscode.cmake)
if (EXISTS ${picoVscode})
    include(${picoVscode})
endif()
# ====================================================================================
set(PICO_BOARD pico2_w CACHE STRING "Board type")

if(MARCHA_PC)
    project(marcha_pc C)
    enable_testing()
    add_subdirectory(shared)
    add_subdirectory(shared/tests)
    return()
endif()

# Sin la extensión (CI, línea de comandos): las mismas rutas de ~/.pico-sdk.
include(${CMAKE_CURRENT_LIST_DIR}/cmake/rutas_pico.cmake)

# Capa de drivers por placa (plan de implementación, etapa 1): la lógica no cambia de una
# placa a otra. Hoy, el prototipo de banco con el Pico 2 W.
set(PLACA banco_pico2w CACHE STRING "Capa de drivers: carpeta boards/<PLACA>")

# Pull in Raspberry Pi Pico SDK (must be before project)
include(pico_sdk_import.cmake)

project(marcha C CXX ASM)
pico_sdk_init()

# Versión del firmware que reportan los equipos (SPEC-11: firmware_version).
set(MARCHA_VERSION "0.1.0")

add_subdirectory(shared)
add_subdirectory(boards/${PLACA})
add_subdirectory(insole)
add_subdirectory(waist)
add_subdirectory(bench/sensores)
