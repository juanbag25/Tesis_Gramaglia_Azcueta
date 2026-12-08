/* eco: el lado C de las pruebas de ida y vuelta con Python (contratos/tests/test_ida_y_vuelta.py).
 *
 *   eco muestra            líneas "device_id seq t_device ax ay az gx gy gz pitch roll yaw f1 f2 f3 f4",
 *                          con los 9 valores físicos como bits de float32 en hexadecimal ->
 *                          muestras de 39 B empaquetadas por el C
 *   eco mensaje <raíz>     mensajes con largo (varint) -> el C los decodifica y los vuelve a codificar
 *   eco catalogo           la tabla de C del catálogo, una feature por línea
 *   eco fragmentar <n>     un mensaje -> sus fragmentos de BLE, cada uno precedido por su largo (1 byte)
 *   eco armar              fragmentos con su largo (1 byte) -> los mensajes rearmados, con largo (2 bytes LE)
 *
 * Todo por la entrada y la salida estándar, en binario.
 */
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

#include "catalogo_features.h"
#include "fragmentos.h"
#include "mensajes.pb.h"
#include "muestra.h"
#include "pb_decode.h"
#include "pb_encode.h"

#define ENTRADA_MAX (1u << 20)

static uint8_t entrada[ENTRADA_MAX];
static uint8_t salida[ENTRADA_MAX];

static size_t leer_todo(void) {
    size_t n = fread(entrada, 1, sizeof entrada, stdin);
    if (n == sizeof entrada) {
        fprintf(stderr, "eco: entrada demasiado grande\n");
        exit(2);
    }
    return n;
}

static float desde_bits(const char *hex) {
    uint32_t b = (uint32_t)strtoul(hex, NULL, 16);
    float f;
    memcpy(&f, &b, sizeof f);
    return f;
}

static int modo_muestra(void) {
    char linea[512];
    while (fgets(linea, sizeof linea, stdin)) {
        char *campos[16];
        int n = 0;
        for (char *t = strtok(linea, " \t\r\n"); t && n < 16; t = strtok(NULL, " \t\r\n")) {
            campos[n++] = t;
        }
        if (n == 0) {
            continue;
        }
        if (n != 16) {
            fprintf(stderr, "eco muestra: se esperaban 16 campos y hay %d\n", n);
            return 2;
        }
        muestra_t m;
        m.device_id = (uint8_t)strtoul(campos[0], NULL, 10);
        m.seq = (uint32_t)strtoul(campos[1], NULL, 10);
        m.t_device_us = strtoull(campos[2], NULL, 10);
        for (int i = 0; i < 3; i++) {
            m.acel[i] = muestra_cuantizar(desde_bits(campos[3 + i]), MUESTRA_FACTOR_ACEL);
            m.giro[i] = muestra_cuantizar(desde_bits(campos[6 + i]), MUESTRA_FACTOR_GIRO);
            m.angulo[i] = muestra_cuantizar(desde_bits(campos[9 + i]), MUESTRA_FACTOR_ANGULO);
        }
        for (int i = 0; i < 4; i++) {
            m.fsr[i] = (uint16_t)strtoul(campos[12 + i], NULL, 10);
        }
        uint8_t bytes[MUESTRA_BYTES];
        muestra_empaquetar(&m, bytes);
        fwrite(bytes, 1, sizeof bytes, stdout);
    }
    return 0;
}

typedef struct {
    const char *nombre;
    const pb_msgdesc_t *campos;
    size_t tamano;
} raiz_t;

static const raiz_t RAICES[] = {
    {"udp", marcha_MensajeUdp_fields, sizeof(marcha_MensajeUdp)},
    {"desde_plantilla", marcha_DesdePlantilla_fields, sizeof(marcha_DesdePlantilla)},
    {"hacia_plantilla", marcha_HaciaPlantilla_fields, sizeof(marcha_HaciaPlantilla)},
    {"zancadas", marcha_MensajeZancadas_fields, sizeof(marcha_MensajeZancadas)},
    {"estado", marcha_MensajeEstado_fields, sizeof(marcha_MensajeEstado)},
    {"comando", marcha_Comando_fields, sizeof(marcha_Comando)},
    {"respuesta", marcha_Respuesta_fields, sizeof(marcha_Respuesta)},
};

static union {
    marcha_MensajeUdp udp;
    marcha_DesdePlantilla desde_plantilla;
    marcha_HaciaPlantilla hacia_plantilla;
    marcha_MensajeZancadas zancadas;
    marcha_MensajeEstado estado;
    marcha_Comando comando;
    marcha_Respuesta respuesta;
} mensaje;

static int modo_mensaje(const char *nombre) {
    const raiz_t *raiz = NULL;
    for (size_t i = 0; i < sizeof RAICES / sizeof RAICES[0]; i++) {
        if (strcmp(RAICES[i].nombre, nombre) == 0) {
            raiz = &RAICES[i];
        }
    }
    if (!raiz) {
        fprintf(stderr, "eco mensaje: raíz desconocida %s\n", nombre);
        return 2;
    }
    const size_t n = leer_todo();
    pb_istream_t in = pb_istream_from_buffer(entrada, n);
    pb_ostream_t out = pb_ostream_from_buffer(salida, sizeof salida);
    while (in.bytes_left > 0) {
        memset(&mensaje, 0, sizeof mensaje);
        if (!pb_decode_ex(&in, raiz->campos, &mensaje, PB_DECODE_DELIMITED)) {
            fprintf(stderr, "eco mensaje: no se pudo decodificar: %s\n", PB_GET_ERROR(&in));
            return 1;
        }
        if (!pb_encode_ex(&out, raiz->campos, &mensaje, PB_ENCODE_DELIMITED)) {
            fprintf(stderr, "eco mensaje: no se pudo codificar: %s\n", PB_GET_ERROR(&out));
            return 1;
        }
    }
    fwrite(salida, 1, out.bytes_written, stdout);
    return 0;
}

static int modo_catalogo(void) {
    for (size_t i = 0; i < CATALOGO_N_FEATURES; i++) {
        const feature_ficha_t *f = &CATALOGO_FEATURES[i];
        printf("%u %c %u %u %" PRIu32 " %" PRIu64 "\n", f->id, f->bloque, f->scope, f->instancias, f->banderas,
               f->depende_de);
    }
    return 0;
}

static int modo_fragmentar(const char *numero) {
    const size_t n = leer_todo();
    const size_t total = ble_cantidad_fragmentos(n, BLE_CONTENIDO_MAX);
    if (total > BLE_FRAGMENTOS_MAX) {
        fprintf(stderr, "eco fragmentar: no entra en %u fragmentos\n", BLE_FRAGMENTOS_MAX);
        return 1;
    }
    for (size_t i = 0; i < total; i++) {
        uint8_t paquete[BLE_BYTES_UTILES];
        const size_t largo =
            ble_fragmento(entrada, n, (uint8_t)strtoul(numero, NULL, 10), i, BLE_CONTENIDO_MAX, paquete);
        const uint8_t l = (uint8_t)largo;
        fwrite(&l, 1, 1, stdout);
        fwrite(paquete, 1, largo, stdout);
    }
    return 0;
}

static int modo_armar(void) {
    static uint8_t armado[BLE_CONTENIDO_MAX * BLE_FRAGMENTOS_MAX];
    const size_t n = leer_todo();
    ble_armador_t a;
    ble_armador_iniciar(&a, armado, sizeof armado);
    size_t i = 0;
    while (i < n) {
        const size_t largo = entrada[i++];
        if (i + largo > n) {
            fprintf(stderr, "eco armar: paquete cortado\n");
            return 1;
        }
        const ble_armado_t r = ble_armador_agregar(&a, &entrada[i], largo);
        i += largo;
        if (r == BLE_ARMADO_ERROR) {
            fprintf(stderr, "eco armar: fragmento inválido o fuera de orden\n");
            return 1;
        }
        if (r == BLE_ARMADO_COMPLETO) {
            const uint8_t l[2] = {(uint8_t)(a.largo & 0xFF), (uint8_t)(a.largo >> 8)};
            fwrite(l, 1, 2, stdout);
            fwrite(armado, 1, a.largo, stdout);
        }
    }
    return 0;
}

int main(int argc, char **argv) {
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    if (argc >= 2 && strcmp(argv[1], "muestra") == 0) {
        return modo_muestra();
    }
    if (argc >= 3 && strcmp(argv[1], "mensaje") == 0) {
        return modo_mensaje(argv[2]);
    }
    if (argc >= 2 && strcmp(argv[1], "catalogo") == 0) {
        return modo_catalogo();
    }
    if (argc >= 3 && strcmp(argv[1], "fragmentar") == 0) {
        return modo_fragmentar(argv[2]);
    }
    if (argc >= 2 && strcmp(argv[1], "armar") == 0) {
        return modo_armar();
    }
    fprintf(stderr, "uso: eco muestra | mensaje <raíz> | catalogo | fragmentar <n> | armar\n");
    return 2;
}
