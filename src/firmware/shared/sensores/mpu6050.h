/*
 * MPU-6050: los registros que usa el driver, su configuración y el paso a unidades físicas
 * (SPEC-04; ADR-026). C puro: la transferencia por I2C vive en la capa de placa (boards/<PLACA>/).
 *
 * Configuración: ~1 kHz interno con el filtro pasabajos en 44 Hz (aceleración) y 42 Hz (giro), por
 * debajo de los 50 Hz que pide leer a 100 Hz (ADR-026), y las escalas más amplias, ±16 g y
 * ±2000 °/s, para que el golpe del talón no recorte (ADR-065). El filtro atrasa la señal ~4,9 ms,
 * lo mismo que la suma de 10 lecturas de los FSR: las dos señales de una muestra quedan alineadas.
 *
 * Fuente: InvenSense, "MPU-6000 and MPU-6050 Register Map and Descriptions", RM-MPU-6000A-00, rev. 4.0.
 */
#ifndef MARCHA_MPU6050_H
#define MARCHA_MPU6050_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Dirección de I2C con AD0 en 0; con AD0 en 1 es la siguiente. */
#define MPU6050_DIRECCION 0x68u

#define MPU6050_SMPLRT_DIV 0x19u
#define MPU6050_CONFIG 0x1Au
#define MPU6050_GYRO_CONFIG 0x1Bu
#define MPU6050_ACCEL_CONFIG 0x1Cu
#define MPU6050_ACCEL_XOUT_H 0x3Bu /* primero de los 14 registros de datos */
#define MPU6050_PWR_MGMT_1 0x6Bu
#define MPU6050_PWR_MGMT_2 0x6Cu
#define MPU6050_WHO_AM_I 0x75u

#define MPU6050_IDENTIDAD 0x68u /* WHO_AM_I; no cambia con AD0 */
#define MPU6050_REINICIAR 0x80u /* PWR_MGMT_1: vuelve todos los registros a su valor inicial */

/* Aceleración, temperatura y giro, leídos de corrido: así son todos del mismo instante. */
#define MPU6050_N_DATOS 14u

typedef struct {
    uint8_t registro;
    uint8_t valor;
} mpu6050_ajuste_t;

/* Lo que hay que escribir para que mida, en orden. */
#define MPU6050_N_AJUSTES 6u
extern const mpu6050_ajuste_t MPU6050_AJUSTES[MPU6050_N_AJUSTES];

typedef struct {
    float acel[3]; /* g, con la gravedad */
    float giro[3]; /* °/s */
    float temp_c;
} mpu6050_lectura_t;

/* Pasa los 14 bytes a unidades físicas. Devuelve false si son todos cero: es lo que entrega un
 * sensor que se quedó sin alimentación y volvió, porque arranca dormido y sin configurar. */
bool mpu6050_convertir(const uint8_t bytes[MPU6050_N_DATOS], mpu6050_lectura_t *lectura);

#ifdef __cplusplus
}
#endif

#endif /* MARCHA_MPU6050_H */
