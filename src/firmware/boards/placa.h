/*
 * Capa de drivers por placa (plan de implementación, etapa 1; docs/arquitectura/placa_v2.md §6).
 *
 * La lógica —shared/, insole/ y waist/— sólo usa estas funciones; cada placa las implementa en
 * boards/<PLACA>/. Cambiar de placa (el banco con el Pico 2 W hoy, la placa v2 de ADR-066 cuando
 * llegue) es cambiar esta capa, no la lógica. Es la misma separación que pide la regla de
 * funciones puras de la paridad (ADR-021, nota del 2026-11-08).
 *
 * El motor y la batería se suman en la etapa 4.
 */
#ifndef MARCHA_PLACA_H
#define MARCHA_PLACA_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "muestra.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Inicializa la consola (USB y UART), la radio y los pines. Devuelve false si algo falló. */
bool placa_inicializar(void);

/* LED de la placa. */
void placa_led(bool encendido);

/* ID único de la placa en hexadecimal (devices.hw_uid, ADR-059). Devuelve el largo escrito. */
size_t placa_hw_uid(char *texto, size_t capacidad);

/* Revisión de hardware que reporta el equipo (SPEC-11: hw_revision). */
const char *placa_revision(void);

/*
 * Adquisición a 100 Hz (ADR-014, ADR-026): en cada tick, la suma de las últimas 10 lecturas de
 * cada FSR y una lectura del IMU, con un solo instante y un solo número para las dos. Es lo que
 * sale de los sensores: la calibración, el AHRS y el paquete de 39 B vienen después (SPEC-04).
 */
typedef struct {
    uint32_t seq;  /* número de tick, desde 0: un salto es una muestra perdida */
    uint64_t t_us; /* instante del tick, en la cuenta propia del micro */
    bool imu_ok;   /* false si el IMU no contestó: acel, giro y temp_c quedan en NaN */
    float acel[3]; /* g, con la gravedad, en el marco del sensor */
    float giro[3]; /* °/s, en el marco del sensor */
    float temp_c;  /* temperatura del IMU */
    uint16_t fsr[MUESTRA_N_FSR]; /* mismos slots y unidades que la muestra; sin sensor = 0 */
} placa_lectura_t;

/* Arranca la adquisición. Se llama una vez y desde el core 1, que es el que atiende después las
 * interrupciones (ADR-025); tarda ~0,2 s. La cintura no tiene FSR: va con `con_fsr` en false
 * (ADR-048). Si el IMU no contesta devuelve false, pero arranca igual y lo sigue buscando. */
bool placa_adquisicion_iniciar(bool con_fsr);

/* Saca la muestra más vieja de la cola, desde cualquiera de los dos cores; false si no hay o si la
 * adquisición todavía no arrancó. En la cola entran 2,5 s de muestras: si se llena se pierden las
 * nuevas, y se nota en `seq`. */
bool placa_adquisicion_leer(placa_lectura_t *lectura);

/* Qué IMU encontró, o por qué no lo usa, en texto para la consola. */
void placa_imu(char *texto, size_t capacidad);

#ifdef __cplusplus
}
#endif

#endif /* MARCHA_PLACA_H */
