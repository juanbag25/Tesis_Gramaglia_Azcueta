/* Lo que no depende del hardware en los sensores: el MPU-6050 a unidades físicas y la decimación. */
#include <math.h>
#include <string.h>

#include "fsr.h"
#include "mpu6050.h"
#include "muestra.h"
#include "prueba.h"

#define CERCA(a, b) (fabsf((a) - (b)) < 1e-4f)

static void imu_a_unidades(void) {
    mpu6050_lectura_t l;
    /* Quieto y apoyado: +1 g en z y algo de offset en el giro. */
    const uint8_t quieto[MPU6050_N_DATOS] = {
        0x00, 0x00, 0xFF, 0x00, 0x08, 0x00, /* ax = 0, ay = -256, az = 2048 */
        0xF0, 0x00,                         /* temperatura = -4096 */
        0x00, 0xA4, 0xFF, 0x5C, 0x00, 0x00, /* gx = 164, gy = -164, gz = 0 */
    };
    CHEQUEAR(mpu6050_convertir(quieto, &l));
    CHEQUEAR(CERCA(l.acel[0], 0.0f));
    CHEQUEAR(CERCA(l.acel[1], -0.125f));
    CHEQUEAR(CERCA(l.acel[2], 1.0f));
    CHEQUEAR(CERCA(l.temp_c, 24.482941f)); /* -4096 / 340 + 36,53 */
    CHEQUEAR(CERCA(l.giro[0], 10.0f));
    CHEQUEAR(CERCA(l.giro[1], -10.0f));
    CHEQUEAR(CERCA(l.giro[2], 0.0f));

    /* Los extremos del sensor entran enteros en la muestra (ADR-065). */
    uint8_t extremos[MPU6050_N_DATOS] = {0};
    extremos[0] = 0x80; /* ax = -32768: -16 g */
    extremos[8] = 0x7F; /* gx = 32767: casi +2000 °/s */
    extremos[9] = 0xFF;
    CHEQUEAR(mpu6050_convertir(extremos, &l));
    CHEQUEAR_IGUAL(muestra_cuantizar(l.acel[0], MUESTRA_FACTOR_ACEL), -16000);
    CHEQUEAR_IGUAL(muestra_cuantizar(l.giro[0], MUESTRA_FACTOR_GIRO), 19980);
    CHEQUEAR(CERCA(l.temp_c, 36.53f));

    /* Un sensor recién alimentado está dormido y entrega ceros: no es una medición. */
    const uint8_t dormido[MPU6050_N_DATOS] = {0};
    CHEQUEAR(!mpu6050_convertir(dormido, &l));
}

static void imu_configuracion(void) {
    /* Lo que piden ADR-026 y ADR-065: despierto, 1 kHz, filtro de menos de 50 Hz, ±16 g y ±2000 °/s. */
    const mpu6050_ajuste_t esperados[] = {
        {0x6B, 0x01}, {0x6C, 0x00}, {0x19, 0x00}, {0x1A, 0x03}, {0x1B, 0x18}, {0x1C, 0x18},
    };
    CHEQUEAR_IGUAL(MPU6050_N_AJUSTES, sizeof esperados / sizeof esperados[0]);
    CHEQUEAR(memcmp(MPU6050_AJUSTES, esperados, sizeof esperados) == 0);
}

/* Anillo de 2 sensores y 32 rondas, como el de la placa: en la ronda r, la punta lee r y el talón 1000 + r. */
#define LARGO 64u

static void llenar(uint16_t *anillo, unsigned lecturas) {
    for (unsigned n = 0; n < lecturas; n++) {
        anillo[n % LARGO] = (uint16_t)(n / 2 + (n % 2 ? 1000 : 0));
    }
}

static void decimacion(void) {
    uint16_t anillo[LARGO] = {0};
    uint16_t suma[2];

    /* 20 lecturas justas: las rondas 0 a 9. */
    llenar(anillo, 20);
    fsr_decimar(anillo, LARGO, 20, 2, suma);
    CHEQUEAR_IGUAL(suma[0], 45);
    CHEQUEAR_IGUAL(suma[1], 10045);

    /* Con la punta de la ronda 10 ya escrita y el talón no, la ronda 10 no cuenta. */
    llenar(anillo, 21);
    fsr_decimar(anillo, LARGO, 21, 2, suma);
    CHEQUEAR_IGUAL(suma[0], 45);
    CHEQUEAR_IGUAL(suma[1], 10045);

    /* La vuelta del anillo: 70 lecturas, el DMA quedó en la posición 6 y valen las rondas 25 a 34. */
    llenar(anillo, 70);
    fsr_decimar(anillo, LARGO, 70 % LARGO, 2, suma);
    CHEQUEAR_IGUAL(suma[0], 295);
    CHEQUEAR_IGUAL(suma[1], 10295);

    /* Justo en la vuelta: posición 0, rondas 22 a 31. */
    llenar(anillo, 64);
    fsr_decimar(anillo, LARGO, 0, 2, suma);
    CHEQUEAR_IGUAL(suma[0], 265);
    CHEQUEAR_IGUAL(suma[1], 10265);

    /* Un tick cada 20 lecturas, en varias vueltas del anillo: cada tick suma las 10 rondas que
     * siguen a las del anterior, así ninguna se saltea ni se repite. */
    for (unsigned tick = 0; tick < 50; tick++) {
        llenar(anillo, 20 * (tick + 1));
        fsr_decimar(anillo, LARGO, (20 * (tick + 1)) % LARGO, 2, suma);
        CHEQUEAR_IGUAL(suma[0], 100 * tick + 45);
        CHEQUEAR_IGUAL(suma[1], 100 * tick + 10045);
    }

    /* A fondo de escala da el tope de ADR-065, y con 4 sensores cada uno queda en su lugar. */
    for (unsigned n = 0; n < LARGO; n++) {
        anillo[n] = (uint16_t)(n % 4 == 3 ? 4095 : 100 * (n % 4));
    }
    uint16_t cuatro[4];
    fsr_decimar(anillo, LARGO, 48, 4, cuatro);
    CHEQUEAR_IGUAL(cuatro[0], 0);
    CHEQUEAR_IGUAL(cuatro[1], 1000);
    CHEQUEAR_IGUAL(cuatro[2], 2000);
    CHEQUEAR_IGUAL(cuatro[3], 40950);
}

int main(void) {
    imu_a_unidades();
    imu_configuracion();
    decimacion();
    return prueba_terminar("sensores");
}
