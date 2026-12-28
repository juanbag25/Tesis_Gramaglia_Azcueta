# Prueba de banco de los sensores (plan §5, B5 y B6). La consola va sólo por USB: a 115.200 baud,
# la UART no alcanza para 100 muestras por segundo en texto y frenaría a la otra.
add_executable(sensores main.c)
target_compile_definitions(sensores PRIVATE MARCHA_VERSION="${MARCHA_VERSION}")
target_link_libraries(sensores PRIVATE
    compartido
    placa
    pico_stdlib
    pico_multicore
    pico_cyw43_arch_none
)
pico_enable_stdio_usb(sensores 1)
pico_enable_stdio_uart(sensores 0)
pico_set_program_name(sensores "marcha-sensores")
pico_set_program_version(sensores "${MARCHA_VERSION}")
pico_add_extra_outputs(sensores)
