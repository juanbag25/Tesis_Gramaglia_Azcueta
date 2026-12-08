/* Cabecera de fragmentación de BLE (ADR-051): partir y rearmar. */
#include <string.h>

#include "fragmentos.h"
#include "prueba.h"

_Static_assert(BLE_CONTENIDO_MAX == 179, "182 B útiles menos 3 de cabecera");
_Static_assert(BLE_CABECERA_BYTES + BLE_MUESTRAS_POR_NOTIFICACION * 39 <= BLE_BYTES_UTILES,
               "4 muestras entran en una notificación");

static void cantidades(void) {
    CHEQUEAR_IGUAL(ble_cantidad_fragmentos(0, BLE_CONTENIDO_MAX), 1);
    CHEQUEAR_IGUAL(ble_cantidad_fragmentos(179, BLE_CONTENIDO_MAX), 1);
    CHEQUEAR_IGUAL(ble_cantidad_fragmentos(180, BLE_CONTENIDO_MAX), 2);
    CHEQUEAR_IGUAL(ble_cantidad_fragmentos(179u * 255u, BLE_CONTENIDO_MAX), 255);
}

static void partir_y_rearmar(void) {
    uint8_t mensaje[500];
    for (size_t i = 0; i < sizeof mensaje; i++) {
        mensaje[i] = (uint8_t)(i * 7 + 3);
    }
    uint8_t paquetes[3][BLE_BYTES_UTILES];
    size_t largos[3];
    for (size_t i = 0; i < 3; i++) {
        largos[i] = ble_fragmento(mensaje, sizeof mensaje, 42, i, BLE_CONTENIDO_MAX, paquetes[i]);
    }
    CHEQUEAR_IGUAL(largos[0], 182);
    CHEQUEAR_IGUAL(largos[1], 182);
    CHEQUEAR_IGUAL(largos[2], 3 + 500 - 2 * 179);
    uint8_t descarte[BLE_BYTES_UTILES];
    CHEQUEAR_IGUAL(ble_fragmento(mensaje, sizeof mensaje, 42, 3, BLE_CONTENIDO_MAX, descarte), 0); /* no existe */
    ble_cabecera_t c;
    CHEQUEAR(ble_leer_cabecera(paquetes[2], largos[2], &c));
    CHEQUEAR_IGUAL(c.mensaje, 42);
    CHEQUEAR_IGUAL(c.indice, 2);
    CHEQUEAR_IGUAL(c.total, 3);

    uint8_t buffer[600];
    ble_armador_t a;
    ble_armador_iniciar(&a, buffer, sizeof buffer);
    CHEQUEAR_IGUAL(ble_armador_agregar(&a, paquetes[0], largos[0]), BLE_ARMADO_INCOMPLETO);
    CHEQUEAR_IGUAL(ble_armador_agregar(&a, paquetes[1], largos[1]), BLE_ARMADO_INCOMPLETO);
    CHEQUEAR_IGUAL(ble_armador_agregar(&a, paquetes[2], largos[2]), BLE_ARMADO_COMPLETO);
    CHEQUEAR_IGUAL(a.largo, sizeof mensaje);
    CHEQUEAR(memcmp(buffer, mensaje, sizeof mensaje) == 0);

    /* Fuera de orden: se descarta. */
    ble_armador_iniciar(&a, buffer, sizeof buffer);
    CHEQUEAR_IGUAL(ble_armador_agregar(&a, paquetes[0], largos[0]), BLE_ARMADO_INCOMPLETO);
    CHEQUEAR_IGUAL(ble_armador_agregar(&a, paquetes[2], largos[2]), BLE_ARMADO_ERROR);
    CHEQUEAR_IGUAL(ble_armador_agregar(&a, paquetes[1], largos[1]), BLE_ARMADO_ERROR);

    /* Sin lugar en el buffer. */
    uint8_t chico[200];
    ble_armador_iniciar(&a, chico, sizeof chico);
    CHEQUEAR_IGUAL(ble_armador_agregar(&a, paquetes[0], largos[0]), BLE_ARMADO_INCOMPLETO);
    CHEQUEAR_IGUAL(ble_armador_agregar(&a, paquetes[1], largos[1]), BLE_ARMADO_ERROR);

    /* Cabecera incoherente o paquete corto. */
    const uint8_t malo[3] = {1, 3, 3};
    CHEQUEAR(!ble_leer_cabecera(malo, sizeof malo, &c));
    CHEQUEAR(!ble_leer_cabecera(malo, 2, &c));
}

static void mensaje_de_un_fragmento(void) {
    uint8_t paquete[BLE_BYTES_UTILES];
    const uint8_t vacio[1] = {0};
    CHEQUEAR_IGUAL(ble_fragmento(vacio, 0, 7, 0, BLE_CONTENIDO_MAX, paquete), 3);
    uint8_t buffer[16];
    ble_armador_t a;
    ble_armador_iniciar(&a, buffer, sizeof buffer);
    CHEQUEAR_IGUAL(ble_armador_agregar(&a, paquete, 3), BLE_ARMADO_COMPLETO);
    CHEQUEAR_IGUAL(a.largo, 0);
}

int main(void) {
    cantidades();
    partir_y_rearmar();
    mensaje_de_un_fragmento();
    return prueba_terminar("fragmentos");
}
