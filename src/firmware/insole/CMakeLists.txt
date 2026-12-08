# Firmware de las plantillas. La radio va sin lwIP por ahora (pico_cyw43_arch_none, para el
# LED); el WiFi en modo estación entra en la etapa 4.
add_executable(plantilla main.c)
target_compile_definitions(plantilla PRIVATE MARCHA_VERSION="${MARCHA_VERSION}")
target_link_libraries(plantilla PRIVATE
    compartido
    placa
    pico_stdlib
    pico_cyw43_arch_none
)
# Consola por USB y por UART (con una sonda de depuración, sin enchufar el USB del Pico).
pico_enable_stdio_usb(plantilla 1)
pico_enable_stdio_uart(plantilla 1)
pico_set_program_name(plantilla "marcha-plantilla")
pico_set_program_version(plantilla "${MARCHA_VERSION}")
pico_add_extra_outputs(plantilla)
