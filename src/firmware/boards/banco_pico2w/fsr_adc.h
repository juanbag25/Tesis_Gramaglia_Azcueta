/*
 * FSR del banco por el ADC (ADR-014). El ADC convierte solo, alternando punta y talón, a 1 kHz
 * por sensor, y el DMA deja las lecturas en un anillo sin que intervenga ningún core.
 */
#ifndef MARCHA_FSR_ADC_H
#define MARCHA_FSR_ADC_H

#include <stdint.h>

#include "muestra.h"

/* Lo que tiene que pasar entre fsr_adc_iniciar() y el primer tick: entran 40 lecturas en el
 * anillo, 20 de cada sensor, y la siguiente cae 250 µs después. El ADC y el reloj de los ticks
 * salen del mismo cristal, así que todos los ticks caen igual de lejos de una conversión, y cada
 * uno resume 10 lecturas nuevas de cada sensor. */
#define FSR_ADC_HASTA_EL_TICK_US 19750u

/* Empieza a convertir. No para más. */
void fsr_adc_iniciar(void);

/* Suma de las últimas 10 lecturas de cada FSR: slot 1 la punta, slot 2 el talón. No toca los
 * slots de los sensores que esta placa no tiene. */
void fsr_adc_leer(uint16_t fsr[MUESTRA_N_FSR]);

#endif /* MARCHA_FSR_ADC_H */
