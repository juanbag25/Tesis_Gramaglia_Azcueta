# Rutas del SDK y de las herramientas ancladas en CMakeLists.txt, con el mismo esquema de
# carpetas que usa la extensión oficial de VS Code: ~/.pico-sdk/<herramienta>/<versión>.
# Sólo completa lo que no vino definido antes (por la extensión, la línea de comandos o el
# entorno), así que con la extensión instalada no cambia nada.

if(NOT DEFINED PICO_SDK_PATH AND NOT DEFINED ENV{PICO_SDK_PATH})
    set(PICO_SDK_PATH "${USERHOME}/.pico-sdk/sdk/${sdkVersion}")
endif()

if(NOT DEFINED PICO_TOOLCHAIN_PATH AND NOT DEFINED ENV{PICO_TOOLCHAIN_PATH})
    set(PICO_TOOLCHAIN_PATH "${USERHOME}/.pico-sdk/toolchain/${toolchainVersion}")
endif()

if(NOT DEFINED picotool_DIR AND EXISTS "${USERHOME}/.pico-sdk/picotool/${picotoolVersion}/picotool")
    set(picotool_DIR "${USERHOME}/.pico-sdk/picotool/${picotoolVersion}/picotool")
endif()

if(NOT DEFINED pioasm_DIR AND EXISTS "${USERHOME}/.pico-sdk/tools/${sdkVersion}/pioasm")
    set(pioasm_DIR "${USERHOME}/.pico-sdk/tools/${sdkVersion}/pioasm")
endif()
