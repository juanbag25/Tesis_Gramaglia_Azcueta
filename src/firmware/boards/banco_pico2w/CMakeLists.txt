# Capa de drivers del prototipo de banco (Pico 2 W). Es una biblioteca INTERFACE, como las del
# SDK: se compila dentro de cada firmware, que elige su variante de cyw43_arch.
add_library(placa INTERFACE)
target_sources(placa INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/placa_banco.c
    ${CMAKE_CURRENT_LIST_DIR}/adquisicion.c
    ${CMAKE_CURRENT_LIST_DIR}/fsr_adc.c
    ${CMAKE_CURRENT_LIST_DIR}/imu.c
)
target_include_directories(placa INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/..
    ${CMAKE_CURRENT_LIST_DIR}
)
target_link_libraries(placa INTERFACE
    compartido
    pico_stdlib
    pico_unique_id
    hardware_adc
    hardware_i2c
    hardware_pwm
    hardware_dma
)
