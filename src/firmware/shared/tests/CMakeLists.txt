# Tests del C puro en la computadora (sólo con MARCHA_PC=ON). Los corre `tools/fw.py probar`.
# `eco` es el lado C de las idas y vueltas con Python (contratos/tests/test_ida_y_vuelta.py).

set(PRUEBAS muestra fragmentos mensajes catalogo sensores)
foreach(prueba ${PRUEBAS})
    add_executable(test_${prueba} test_${prueba}.c)
    target_link_libraries(test_${prueba} PRIVATE compartido)
    add_test(NAME ${prueba} COMMAND test_${prueba})
endforeach()

add_executable(test_golden test_golden.c)
target_link_libraries(test_golden PRIVATE compartido)
add_test(NAME golden_cuantizar COMMAND test_golden ${CMAKE_CURRENT_LIST_DIR}/golden/cuantizar.csv)

add_executable(eco eco.c)
target_link_libraries(eco PRIVATE compartido)

foreach(destino test_muestra test_fragmentos test_mensajes test_catalogo test_sensores test_golden eco)
    if(CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
        target_compile_options(${destino} PRIVATE -Wall -Wextra)
    endif()
    if(MINGW)
        # Ejecutables autónomos: así Python los corre sin las DLL del compilador en el PATH.
        target_link_options(${destino} PRIVATE -static)
    endif()
endforeach()
