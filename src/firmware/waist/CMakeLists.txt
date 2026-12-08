# Firmware de la cintura: periférico BLE con la tabla GATT de cintura.gatt (ADR-051). La radio
# va sin lwIP por ahora; el AP para las plantillas (con lwIP) entra en la etapa 4.
add_executable(cintura main.c)
target_include_directories(cintura PRIVATE ${CMAKE_CURRENT_LIST_DIR}) # btstack_config.h
target_compile_definitions(cintura PRIVATE MARCHA_VERSION="${MARCHA_VERSION}")
target_link_libraries(cintura PRIVATE
    compartido
    placa
    pico_stdlib
    pico_cyw43_arch_none
    pico_btstack_ble
    pico_btstack_cyw43
)
# El contrato del enlace BLE: compile_gatt de BTstack lo convierte en cintura.h.
pico_btstack_make_gatt_header(cintura PRIVATE "${CMAKE_CURRENT_LIST_DIR}/cintura.gatt")
pico_enable_stdio_usb(cintura 1)
pico_enable_stdio_uart(cintura 1)
pico_set_program_name(cintura "marcha-cintura")
pico_set_program_version(cintura "${MARCHA_VERSION}")
pico_add_extra_outputs(cintura)
