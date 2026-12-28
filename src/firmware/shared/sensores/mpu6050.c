/* MPU-6050: configuración y paso a unidades físicas. Ver mpu6050.h. */
#include "mpu6050.h"

#define CUENTAS_POR_G 2048.0f   /* AFS_SEL = 3, ±16 g */
#define CUENTAS_POR_DPS 16.4f   /* FS_SEL = 3, ±2000 °/s */
#define CUENTAS_POR_GRADO 340.0f
#define GRADOS_EN_CERO 36.53f

const mpu6050_ajuste_t MPU6050_AJUSTES[MPU6050_N_AJUSTES] = {
    {MPU6050_PWR_MGMT_1, 0x01},   /* despierto, con el reloj del giro X: más estable que el interno */
    {MPU6050_PWR_MGMT_2, 0x00},   /* los seis ejes prendidos */
    {MPU6050_SMPLRT_DIV, 0},      /* 1 kHz / (1 + 0) */
    {MPU6050_CONFIG, 3},          /* DLPF_CFG = 3: 44 Hz y 4,9 ms; el giro, 42 Hz y 4,8 ms */
    {MPU6050_GYRO_CONFIG, 3 << 3},  /* FS_SEL = 3 */
    {MPU6050_ACCEL_CONFIG, 3 << 3}, /* AFS_SEL = 3 */
};

static int16_t leer_i16(const uint8_t *p) {
    return (int16_t)(uint16_t)((p[0] << 8) | p[1]); /* big-endian */
}

bool mpu6050_convertir(const uint8_t bytes[MPU6050_N_DATOS], mpu6050_lectura_t *lectura) {
    uint8_t alguno = 0;
    for (size_t i = 0; i < MPU6050_N_DATOS; i++) {
        alguno |= bytes[i];
    }
    for (size_t i = 0; i < 3; i++) {
        lectura->acel[i] = (float)leer_i16(&bytes[2 * i]) / CUENTAS_POR_G;
        lectura->giro[i] = (float)leer_i16(&bytes[8 + 2 * i]) / CUENTAS_POR_DPS;
    }
    lectura->temp_c = (float)leer_i16(&bytes[6]) / CUENTAS_POR_GRADO + GRADOS_EN_CERO;
    return alguno != 0;
}
