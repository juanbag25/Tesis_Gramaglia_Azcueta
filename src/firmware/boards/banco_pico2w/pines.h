/*
 * Pines del prototipo de banco con el Pico 2 W (Vista 1 §1; docs/investigacion/pinout_pico2.md).
 * Hoy hay 2 FSR, punta y talón; el 3º va a ADC2 y el 4º necesita mux (ADR-041).
 */
#ifndef MARCHA_PINES_BANCO_H
#define MARCHA_PINES_BANCO_H

#define PIN_IMU_SDA 20 /* I2C0: MPU-6050 */
#define PIN_IMU_SCL 21
#define PIN_FSR_PUNTA 26 /* ADC0: FSR 1, punta (F_ante) */
#define PIN_FSR_TALON 27 /* ADC1: FSR 2, talón (F_post) */
#define PIN_FSR_3 28     /* ADC2: próxima revisión del PCB */
#define PIN_VSYS 29      /* ADC3: tensión de la celda */
#define PIN_MOTOR 18     /* PWM a la base del NPN del motor vibrador */

#define ADC_FSR_PUNTA 0
#define ADC_FSR_TALON 1
#define ADC_VSYS 3

#endif /* MARCHA_PINES_BANCO_H */
