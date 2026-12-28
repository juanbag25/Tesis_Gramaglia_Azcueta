/*
 * Adquisición a 100 Hz del banco (boards/placa.h; ADR-014, ADR-026).
 *
 * Una alarma de hardware marca el tick, con objetivos absolutos para que no acumule atraso. En el
 * tick se anota el instante, se resumen los FSR y se le pide la lectura al IMU; ~0,4 ms después,
 * cuando el DMA la termina, la muestra completa va a la cola. Todo corre en interrupciones del
 * core que llamó a placa_adquisicion_iniciar(), con la misma prioridad: no se interrumpen entre sí.
 */
#include <math.h>
#include <stdio.h>

#include "fsr_adc.h"
#include "hardware/timer.h"
#include "imu.h"
#include "pico/stdlib.h"
#include "pico/util/queue.h"
#include "placa.h"

#define PERIODO_US 10000u
#define EN_COLA 250u
#define TICKS_ENTRE_REINTENTOS 10u /* con el IMU caído se prueba cada 0,1 s */

static queue_t cola;
static volatile bool iniciada;
static uint64_t proximo_us;
static placa_lectura_t actual;
static bool hay_fsr;
static bool esperando_imu;
static bool imu_configurado;
static uint32_t ticks_sin_imu;

/* Cierra la muestra del tick con lo que dio el IMU (NULL si no dio nada) y la encola. */
static void cerrar_muestra(const mpu6050_lectura_t *imu) {
    esperando_imu = false;
    imu_configurado = imu != NULL;
    actual.imu_ok = imu != NULL;
    for (int i = 0; i < 3; i++) {
        actual.acel[i] = imu ? imu->acel[i] : NAN;
        actual.giro[i] = imu ? imu->giro[i] : NAN;
    }
    actual.temp_c = imu ? imu->temp_c : NAN;
    if (imu) {
        ticks_sin_imu = 0;
    }
    queue_try_add(&cola, &actual);
}

static void imu_contesto(const mpu6050_lectura_t *imu) {
    if (esperando_imu) { /* si no, llegó tarde: esa muestra ya se cerró sin IMU */
        cerrar_muestra(imu);
    }
}

static void tick(uint numero_de_alarma) {
    const uint64_t t_us = time_us_64();
    if (esperando_imu) {
        cerrar_muestra(NULL); /* la lectura del tick anterior no terminó en todo el período */
    }

    actual.t_us = t_us;
    actual.seq++;
    proximo_us += PERIODO_US;
    while (hardware_alarm_set_target(numero_de_alarma, from_us_since_boot(proximo_us))) {
        actual.seq++; /* llegamos un período tarde o más: esos ticks se perdieron */
        proximo_us += PERIODO_US;
    }

    if (hay_fsr) {
        fsr_adc_leer(actual.fsr);
    }
    if (!imu_configurado && ticks_sin_imu++ % TICKS_ENTRE_REINTENTOS == 0) {
        imu_configurado = imu_recuperar();
    }
    if (imu_configurado) {
        esperando_imu = true;
        imu_pedir();
    } else {
        cerrar_muestra(NULL);
    }
}

bool placa_adquisicion_iniciar(bool con_fsr) {
    queue_init(&cola, sizeof(placa_lectura_t), EN_COLA);
    const bool imu_ok = imu_iniciar(imu_contesto);
    imu_configurado = imu_ok;
    hay_fsr = con_fsr;
    actual.seq = UINT32_MAX; /* la primera muestra es la 0 */

    const uint alarma = (uint)hardware_alarm_claim_unused(true);
    hardware_alarm_set_callback(alarma, tick);
    if (hay_fsr) {
        fsr_adc_iniciar();
    }
    proximo_us = time_us_64() + FSR_ADC_HASTA_EL_TICK_US;
    hardware_alarm_set_target(alarma, from_us_since_boot(proximo_us));
    iniciada = true;
    return imu_ok;
}

bool placa_adquisicion_leer(placa_lectura_t *lectura) {
    return iniciada && queue_try_remove(&cola, lectura);
}

void placa_imu(char *texto, size_t capacidad) {
    const uint8_t direccion = imu_direccion(), identidad = imu_identidad();
    if (direccion == 0) {
        snprintf(texto, capacidad, "no contesta ningún sensor en 0x68 ni en 0x69");
    } else {
        snprintf(texto, capacidad, "%s en 0x%02x (WHO_AM_I 0x%02x)",
                 identidad == MPU6050_IDENTIDAD ? "MPU-6050" : "un sensor que no es el MPU-6050",
                 direccion, identidad);
    }
}
