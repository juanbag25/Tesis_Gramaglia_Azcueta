/* Cabecera de fragmentación del enlace BLE: ver fragmentos.h. */
#include "fragmentos.h"

#include <string.h>

size_t ble_cantidad_fragmentos(size_t largo, size_t contenido_max) {
    if (contenido_max == 0) {
        return 0;
    }
    if (largo == 0) {
        return 1;
    }
    return (largo + contenido_max - 1) / contenido_max;
}

size_t ble_fragmento(const uint8_t *mensaje, size_t largo, uint8_t numero_mensaje, size_t indice,
                     size_t contenido_max, uint8_t *salida) {
    const size_t total = ble_cantidad_fragmentos(largo, contenido_max);
    if (total == 0 || total > BLE_FRAGMENTOS_MAX || indice >= total) {
        return 0;
    }
    const size_t desde = indice * contenido_max;
    const size_t resto = largo - desde;
    const size_t parte = resto < contenido_max ? resto : contenido_max;
    salida[0] = numero_mensaje;
    salida[1] = (uint8_t)indice;
    salida[2] = (uint8_t)total;
    if (parte > 0) {
        memcpy(&salida[BLE_CABECERA_BYTES], &mensaje[desde], parte);
    }
    return BLE_CABECERA_BYTES + parte;
}

bool ble_leer_cabecera(const uint8_t *paquete, size_t largo, ble_cabecera_t *cabecera) {
    if (largo < BLE_CABECERA_BYTES) {
        return false;
    }
    cabecera->mensaje = paquete[0];
    cabecera->indice = paquete[1];
    cabecera->total = paquete[2];
    return cabecera->total >= 1 && cabecera->indice < cabecera->total;
}

void ble_armador_iniciar(ble_armador_t *a, uint8_t *buffer, size_t capacidad) {
    a->buffer = buffer;
    a->capacidad = capacidad;
    a->largo = 0;
    a->mensaje = 0;
    a->siguiente = 0;
    a->total = 0;
}

ble_armado_t ble_armador_agregar(ble_armador_t *a, const uint8_t *paquete, size_t largo) {
    ble_cabecera_t c;
    if (!ble_leer_cabecera(paquete, largo, &c)) {
        a->siguiente = 0;
        return BLE_ARMADO_ERROR;
    }
    if (c.indice == 0) {
        /* Empieza un mensaje nuevo: si había uno a medias, se pierde (BLE no reordena). */
        a->largo = 0;
        a->mensaje = c.mensaje;
        a->total = c.total;
    } else if (a->siguiente == 0 || c.mensaje != a->mensaje || c.indice != a->siguiente ||
               c.total != a->total) {
        a->siguiente = 0;
        return BLE_ARMADO_ERROR;
    }
    const size_t parte = largo - BLE_CABECERA_BYTES;
    if (a->largo + parte > a->capacidad) {
        a->siguiente = 0;
        return BLE_ARMADO_ERROR;
    }
    memcpy(&a->buffer[a->largo], &paquete[BLE_CABECERA_BYTES], parte);
    a->largo += parte;
    if ((size_t)c.indice + 1 == c.total) {
        a->siguiente = 0;
        return BLE_ARMADO_COMPLETO;
    }
    a->siguiente = (uint8_t)(c.indice + 1);
    return BLE_ARMADO_INCOMPLETO;
}
