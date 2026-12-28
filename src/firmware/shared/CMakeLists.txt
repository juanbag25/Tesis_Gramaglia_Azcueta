# Código compartido por la plantilla y la cintura: C puro, sin el Pico SDK, así se compila igual
# para el micro y para la computadora (regla de paridad, ADR-021, nota del 2026-11-08).
#
# Contratos v1 (Vista 1 §4): la muestra de 39 B, la cabecera de fragmentación de BLE, los
# mensajes (nanopb) y la tabla del catálogo de features. El código de generado/ lo escribe
# tools/generar.py y no se edita a mano.
#
# sensores/ no es un contrato: es la parte de los drivers que no toca el hardware (registros del
# MPU-6050 a unidades físicas, decimación de los FSR), acá para poder probarla en la computadora.

add_library(compartido STATIC
    muestra/muestra.c
    sensores/fsr.c
    sensores/mpu6050.c
    ble/fragmentos.c
    generado/mensajes.pb.c
    generado/catalogo_features.c
    terceros/nanopb/pb_common.c
    terceros/nanopb/pb_encode.c
    terceros/nanopb/pb_decode.c
)

target_include_directories(compartido PUBLIC
    ${CMAKE_CURRENT_LIST_DIR}/muestra
    ${CMAKE_CURRENT_LIST_DIR}/sensores
    ${CMAKE_CURRENT_LIST_DIR}/ble
    ${CMAKE_CURRENT_LIST_DIR}/generado
    ${CMAKE_CURRENT_LIST_DIR}/terceros/nanopb
)

# En la computadora con Linux, lroundf vive en libm; en el micro la trae el Pico SDK.
if(MARCHA_PC AND UNIX)
    target_link_libraries(compartido PUBLIC m)
endif()

if(CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
    target_compile_options(compartido PRIVATE -Wall -Wextra)
endif()
