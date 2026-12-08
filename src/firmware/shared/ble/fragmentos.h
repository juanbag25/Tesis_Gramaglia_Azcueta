/*
 * Cabecera de fragmentación del enlace BLE (ADR-051, punto 3). Lado C; el lado Python es
 * contratos/ble.py.
 *
 * Común a todas las características: 3 bytes al principio de cada notificación o escritura.
 *   byte 0  número de mensaje: cuenta por característica, da la vuelta en 255
 *   byte 1  índice del fragmento, de 0 a total-1
 *   byte 2  total de fragmentos del mensaje, de 1 a 255
 *
 * Todo se diseña para el peor caso del celular (ADR-002, ADR-051): MTU de 185 B, 182 B útiles
 * por envío (el ATT se lleva 3) y 179 B de contenido por fragmento.
 * En `stream`, cada notificación es un mensaje de un solo fragmento con hasta 4 muestras de
 * 39 B: 3 + 156 = 159 B.
 *
 * Funciones puras (regla de paridad, ADR-021).
 */
#ifndef MARCHA_BLE_FRAGMENTOS_H
#define MARCHA_BLE_FRAGMENTOS_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define BLE_MTU_DISENO 185u
#define BLE_BYTES_UTILES (BLE_MTU_DISENO - 3u)                   /* 182 */
#define BLE_CABECERA_BYTES 3u
#define BLE_CONTENIDO_MAX (BLE_BYTES_UTILES - BLE_CABECERA_BYTES) /* 179 */
#define BLE_MUESTRAS_POR_NOTIFICACION 4u
#define BLE_FRAGMENTOS_MAX 255u

typedef struct {
    uint8_t mensaje;
    uint8_t indice;
    uint8_t total;
} ble_cabecera_t;

/* Cantidad de fragmentos para un mensaje de `largo` bytes (un mensaje vacío ocupa 1). */
size_t ble_cantidad_fragmentos(size_t largo, size_t contenido_max);

/*
 * Escribe en `salida` el fragmento `indice` del mensaje: cabecera + su parte del contenido.
 * Devuelve los bytes escritos, o 0 si el índice no existe o el mensaje no entra en 255 fragmentos.
 */
size_t ble_fragmento(const uint8_t *mensaje, size_t largo, uint8_t numero_mensaje, size_t indice,
                     size_t contenido_max, uint8_t *salida);

/* Lee la cabecera de un paquete; false si es corto o incoherente. */
bool ble_leer_cabecera(const uint8_t *paquete, size_t largo, ble_cabecera_t *cabecera);

/* Rearma un mensaje con los fragmentos que llegan en orden. */
typedef struct {
    uint8_t *buffer;
    size_t capacidad;
    size_t largo;
    uint8_t mensaje;
    uint8_t siguiente; /* índice que se espera; 0 = libre */
    uint8_t total;
} ble_armador_t;

typedef enum {
    BLE_ARMADO_INCOMPLETO = 0,
    BLE_ARMADO_COMPLETO = 1,
    BLE_ARMADO_ERROR = -1, /* paquete inválido, fuera de orden o sin lugar: se descarta lo armado */
} ble_armado_t;

void ble_armador_iniciar(ble_armador_t *a, uint8_t *buffer, size_t capacidad);

/* Suma un paquete. Con BLE_ARMADO_COMPLETO, el mensaje está en a->buffer[0 .. a->largo). */
ble_armado_t ble_armador_agregar(ble_armador_t *a, const uint8_t *paquete, size_t largo);

#ifdef __cplusplus
}
#endif

#endif /* MARCHA_BLE_FRAGMENTOS_H */
