/*
 * Capa de drivers por placa (plan de implementación, etapa 1; placa_v2_propuesta.md §7).
 *
 * La lógica —shared/, insole/ y waist/— sólo usa estas funciones; cada placa las implementa en
 * boards/<PLACA>/. Cambiar de placa (el banco con el Pico 2 W hoy, la placa propia si se adopta
 * en CP-39) es cambiar esta capa, no la lógica. Es la misma separación que pide la regla de
 * funciones puras de la paridad (ADR-021, nota del 2026-11-08).
 *
 * Contratos v1: lo mínimo para arrancar. La adquisición (ADC con DMA, IMU en el tick), el motor
 * y la batería se suman en la etapa 4.
 */
#ifndef MARCHA_PLACA_H
#define MARCHA_PLACA_H

#include <stdbool.h>
#include <stddef.h>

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

#ifdef __cplusplus
}
#endif

#endif /* MARCHA_PLACA_H */
