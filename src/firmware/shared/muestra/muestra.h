/*
 * Contrato de la muestra de 100 Hz: 39 bytes fijos (Vista 1 §4; ADR-041, ADR-042, ADR-048,
 * ADR-050 punto 7, ADR-055, ADR-058). Lado C; el lado Python es contratos/muestra.py.
 *
 * Little-endian y sin relleno, en este orden:
 *
 *   byte  largo  campo            tipo    1 unidad del entero =
 *      0      1  device_id        uint8   1 plantilla izquierda, 2 derecha, 3 cintura (0 inválido)
 *      1      4  seq              uint32  número de muestra del equipo
 *      5      8  t_device         uint64  1 µs, en la cuenta de la cintura (ADR-056)
 *     13      6  ax ay az         int16   1 mg (0,001 g): aceleración lineal sin gravedad
 *     19      6  gx gy gz         int16   0,1 °/s: velocidad angular calibrada
 *     25      6  pitch roll yaw   int16   0,01°: orientación de Fusion (AHRS)
 *     31      8  fsr1..fsr4       uint16  suma de las 10 lecturas de 12 bits de la decimación
 *                                         (0 a 40.950; ÷10 = cuentas del ADC). Slot sin sensor = 0
 *
 * Escalas decididas con Juan el 2026-12-01: el paquete no recorta antes que el sensor (cubre
 * ±16 g y ±2000 °/s del MPU-6050) y el escalón queda del orden del ruido o por debajo.
 * La aceleración y el giro van en el marco del sensor (SPEC-03 los rota con la orientación).
 * Los FSR van como suma y no como promedio para no perder resolución al redondear.
 *
 * Cuantización (física -> entero), igual en el micro y en Python:
 *   x = valor * factor, en float32;
 *   NaN -> MUESTRA_SIN_DATO (-32768);
 *   si no, redondeo a la unidad más cercana con las mitades lejos de cero (lroundf),
 *   saturado en ±32767. El -32768 queda reservado para "sin dato".
 *
 * Funciones puras: no tocan hardware, así que se compilan también para la computadora
 * (regla de paridad, ADR-021, nota del 2026-11-08).
 */
#ifndef MARCHA_MUESTRA_H
#define MARCHA_MUESTRA_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define MUESTRA_BYTES 39u
#define MUESTRA_VERSION_FORMATO 1u
#define MUESTRA_N_FSR 4u
#define MUESTRA_LECTURAS_POR_FSR 10u /* decimación x10 del ADC a ~1 kHz (ADR-014) */

/* Cuentas del entero por unidad física de Fusion (g, °/s, grados). */
#define MUESTRA_FACTOR_ACEL 1000.0f  /* 1 cuenta = 1 mg */
#define MUESTRA_FACTOR_GIRO 10.0f    /* 1 cuenta = 0,1 °/s */
#define MUESTRA_FACTOR_ANGULO 100.0f /* 1 cuenta = 0,01° */

#define MUESTRA_SIN_DATO INT16_MIN /* valor no disponible (NaN o lectura fallida) */
#define MUESTRA_MAXIMO 32767

/* Códigos de device_id: los mismos que el enum Equipo de mensajes.proto (un test lo verifica). */
enum {
    MUESTRA_EQUIPO_INVALIDO = 0,
    MUESTRA_PLANTILLA_IZQUIERDA = 1,
    MUESTRA_PLANTILLA_DERECHA = 2,
    MUESTRA_CINTURA = 3,
};

typedef struct {
    uint8_t device_id;
    uint32_t seq;
    uint64_t t_device_us;
    int16_t acel[3];   /* ax, ay, az */
    int16_t giro[3];   /* gx, gy, gz */
    int16_t angulo[3]; /* pitch, roll, yaw */
    uint16_t fsr[MUESTRA_N_FSR];
} muestra_t;

/* Pasa un valor físico (en unidades de Fusion) al entero de la muestra, con la regla de arriba. */
int16_t muestra_cuantizar(float valor, float factor);

/* Suma las lecturas de un FSR que resume una muestra (saturada en 65.535). */
uint16_t muestra_sumar_fsr(const uint16_t *lecturas, size_t n);

/* Escribe los 39 bytes de la muestra. */
void muestra_empaquetar(const muestra_t *m, uint8_t salida[MUESTRA_BYTES]);

/* Lee 39 bytes. Devuelve false si el device_id no es válido. */
bool muestra_desempaquetar(const uint8_t entrada[MUESTRA_BYTES], muestra_t *m);

#ifdef __cplusplus
}
#endif

#endif /* MARCHA_MUESTRA_H */
