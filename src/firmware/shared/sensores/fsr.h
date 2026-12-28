/*
 * Decimación x10 de los FSR (ADR-014). C puro: el ADC y el DMA viven en la capa de placa.
 *
 * El ADC corre libre, a ~1 kHz por sensor, y el DMA deja las lecturas en un anillo, intercaladas:
 * una ronda es una lectura de cada sensor. En cada tick de 100 Hz se suman las últimas 10 rondas.
 * La suma, de 0 a 40.950, es la unidad de los FSR en la muestra (ADR-065, punto 2).
 */
#ifndef MARCHA_FSR_H
#define MARCHA_FSR_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/*
 * Suma las últimas 10 lecturas de cada sensor.
 *   anillo     lecturas de 12 bits; `largo` es múltiplo de `sensores` y tiene lugar para 11 rondas
 *   siguiente  posición donde el DMA va a escribir la próxima lectura (0 a largo - 1)
 *   suma       una por sensor
 * La ronda que se está escribiendo no se usa: puede estar incompleta.
 */
void fsr_decimar(const volatile uint16_t *anillo, size_t largo, size_t siguiente, size_t sensores,
                 uint16_t *suma);

#ifdef __cplusplus
}
#endif

#endif /* MARCHA_FSR_H */
