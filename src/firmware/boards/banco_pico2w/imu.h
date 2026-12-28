/*
 * MPU-6050 del banco, por I2C0 a 400 kHz (ADR-026). La configuración usa las funciones del SDK,
 * que esperan; la lectura de cada tick va por DMA y no hace esperar a nadie.
 */
#ifndef MARCHA_IMU_H
#define MARCHA_IMU_H

#include <stdbool.h>

#include "mpu6050.h"

/* Se llama desde la interrupción, cuando termina la lectura de un tick. Recibe NULL si el sensor
 * se quedó sin alimentación y perdió la configuración. */
typedef void (*imu_al_leer_t)(const mpu6050_lectura_t *lectura);

/* Busca el sensor, lo reinicia y lo configura. Tarda ~0,15 s, y las interrupciones quedan en el
 * core que la llama. Devuelve false si el sensor no contesta o no es un MPU-6050. */
bool imu_iniciar(imu_al_leer_t al_leer);

/* Pide la lectura de un tick y vuelve enseguida. El sensor tarda ~0,4 ms en contestar; si falla,
 * no se llama a `al_leer`. */
void imu_pedir(void);

/* Corta lo que haya quedado a medias y vuelve a buscar y configurar el sensor. No usa el reset,
 * que tarda 0,1 s, así que se puede llamar desde el tick: en el peor caso tarda ~2 ms. */
bool imu_recuperar(void);

/* Lo último que contestó un sensor en el bus: su dirección y su WHO_AM_I. 0 si no contestó ninguno. */
uint8_t imu_direccion(void);
uint8_t imu_identidad(void);

#endif /* MARCHA_IMU_H */
