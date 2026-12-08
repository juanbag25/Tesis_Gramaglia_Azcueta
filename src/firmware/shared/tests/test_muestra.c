/* Contrato de la muestra de 39 B: posiciones, orden de bytes, cuantización y suma de los FSR. */
#include <math.h>
#include <string.h>

#include "mensajes.pb.h"
#include "muestra.h"
#include "prueba.h"

_Static_assert(MUESTRA_BYTES == 39, "la muestra tiene 39 bytes (Vista 1 §4)");
_Static_assert((int)MUESTRA_PLANTILLA_IZQUIERDA == (int)marcha_EQUIPO_PLANTILLA_IZQUIERDA, "device_id = Equipo");
_Static_assert((int)MUESTRA_PLANTILLA_DERECHA == (int)marcha_EQUIPO_PLANTILLA_DERECHA, "device_id = Equipo");
_Static_assert((int)MUESTRA_CINTURA == (int)marcha_EQUIPO_CINTURA, "device_id = Equipo");

static void bytes_exactos(void) {
    const muestra_t m = {
        .device_id = 2,
        .seq = 0x04030201u,
        .t_device_us = 0x0C0B0A0908070605ull,
        .acel = {1, -1, 32767},
        .giro = {-32768, 256, -256},
        .angulo = {0x1234, -2, 0},
        .fsr = {40950, 1, 0, 0xFFFF},
    };
    const uint8_t esperado[MUESTRA_BYTES] = {
        0x02,                                           /* device_id */
        0x01, 0x02, 0x03, 0x04,                         /* seq, little-endian */
        0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, /* t_device */
        0x01, 0x00, 0xFF, 0xFF, 0xFF, 0x7F,             /* ax ay az */
        0x00, 0x80, 0x00, 0x01, 0x00, 0xFF,             /* gx gy gz */
        0x34, 0x12, 0xFE, 0xFF, 0x00, 0x00,             /* pitch roll yaw */
        0xF6, 0x9F, 0x01, 0x00, 0x00, 0x00, 0xFF, 0xFF, /* fsr1..fsr4 */
    };
    uint8_t buf[MUESTRA_BYTES];
    muestra_empaquetar(&m, buf);
    CHEQUEAR(memcmp(buf, esperado, MUESTRA_BYTES) == 0);

    muestra_t leida;
    CHEQUEAR(muestra_desempaquetar(buf, &leida));
    CHEQUEAR(memcmp(&leida.acel, &m.acel, sizeof m.acel) == 0);
    CHEQUEAR(memcmp(&leida.giro, &m.giro, sizeof m.giro) == 0);
    CHEQUEAR(memcmp(&leida.angulo, &m.angulo, sizeof m.angulo) == 0);
    CHEQUEAR(memcmp(&leida.fsr, &m.fsr, sizeof m.fsr) == 0);
    CHEQUEAR_IGUAL(leida.seq, m.seq);
    CHEQUEAR(leida.t_device_us == m.t_device_us);

    buf[0] = 0;
    CHEQUEAR(!muestra_desempaquetar(buf, &leida));
    buf[0] = 4;
    CHEQUEAR(!muestra_desempaquetar(buf, &leida));
}

static void cuantizacion(void) {
    /* Mitades lejos de cero (el round() de Python las llevaría al par). */
    CHEQUEAR_IGUAL(muestra_cuantizar(0.25f, MUESTRA_FACTOR_GIRO), 3);
    CHEQUEAR_IGUAL(muestra_cuantizar(-0.25f, MUESTRA_FACTOR_GIRO), -3);
    CHEQUEAR_IGUAL(muestra_cuantizar(0.125f, MUESTRA_FACTOR_ANGULO), 13);
    CHEQUEAR_IGUAL(muestra_cuantizar(0.0625f, MUESTRA_FACTOR_ACEL), 63);
    CHEQUEAR_IGUAL(muestra_cuantizar(-0.0f, MUESTRA_FACTOR_ACEL), 0);
    /* Escalas: 1 mg, 0,1 °/s, 0,01°. */
    CHEQUEAR_IGUAL(muestra_cuantizar(1.0f, MUESTRA_FACTOR_ACEL), 1000);
    CHEQUEAR_IGUAL(muestra_cuantizar(-250.0f, MUESTRA_FACTOR_GIRO), -2500);
    CHEQUEAR_IGUAL(muestra_cuantizar(180.0f, MUESTRA_FACTOR_ANGULO), 18000);
    /* Saturación en ±32767; el -32768 queda para "sin dato". */
    CHEQUEAR_IGUAL(muestra_cuantizar(32.7664f, MUESTRA_FACTOR_ACEL), 32766);
    CHEQUEAR_IGUAL(muestra_cuantizar(40.0f, MUESTRA_FACTOR_ACEL), MUESTRA_MAXIMO);
    CHEQUEAR_IGUAL(muestra_cuantizar(-40.0f, MUESTRA_FACTOR_ACEL), -MUESTRA_MAXIMO);
    CHEQUEAR_IGUAL(muestra_cuantizar(INFINITY, MUESTRA_FACTOR_GIRO), MUESTRA_MAXIMO);
    CHEQUEAR_IGUAL(muestra_cuantizar(-INFINITY, MUESTRA_FACTOR_GIRO), -MUESTRA_MAXIMO);
    CHEQUEAR_IGUAL(muestra_cuantizar(NAN, MUESTRA_FACTOR_ANGULO), MUESTRA_SIN_DATO);
    /* Lo que el MPU-6050 puede medir entra sin recortar: ±16 g más 1 g de gravedad, ±2000 °/s. */
    CHEQUEAR_IGUAL(muestra_cuantizar(17.0f, MUESTRA_FACTOR_ACEL), 17000);
    CHEQUEAR_IGUAL(muestra_cuantizar(-2000.0f, MUESTRA_FACTOR_GIRO), -20000);
}

static void suma_fsr(void) {
    uint16_t lecturas[MUESTRA_LECTURAS_POR_FSR];
    for (unsigned i = 0; i < MUESTRA_LECTURAS_POR_FSR; i++) {
        lecturas[i] = 4095;
    }
    CHEQUEAR_IGUAL(muestra_sumar_fsr(lecturas, MUESTRA_LECTURAS_POR_FSR), 40950);
    uint16_t muchas[20];
    for (unsigned i = 0; i < 20; i++) {
        muchas[i] = 4095;
    }
    CHEQUEAR_IGUAL(muestra_sumar_fsr(muchas, 20), 65535);
    CHEQUEAR_IGUAL(muestra_sumar_fsr(muchas, 0), 0);
}

int main(void) {
    bytes_exactos();
    cuantizacion();
    suma_fsr();
    return prueba_terminar("muestra");
}
