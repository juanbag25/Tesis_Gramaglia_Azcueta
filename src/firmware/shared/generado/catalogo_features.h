/* GENERADO por src/firmware/tools/generar.py: no editar a mano.
 * Fuente: shared/catalogo/features.toml (ADR-021, ADR-054). La ficha de cada feature, no su
 * matemática: cada feature se implementa en C y en Python y se reconcilia con golden vectors.
 */
#ifndef MARCHA_CATALOGO_FEATURES_H
#define MARCHA_CATALOGO_FEATURES_H

#include <stdint.h>

#define CATALOGO_FORMATO 1
#define CATALOGO_N_FEATURES 47

typedef enum {
    FEATURE_SCOPE_FOOT = 0,
    FEATURE_SCOPE_BILATERAL = 1,
    FEATURE_SCOPE_TRUNK = 2
} feature_scope_t;

typedef enum {
    FEATURE_INSTANCIAS_UNICA = 0,
    FEATURE_INSTANCIAS_FSR_X_SUBFASE = 1,
    FEATURE_INSTANCIAS_REGION = 2,
    FEATURE_INSTANCIAS_BANDA = 3,
    FEATURE_INSTANCIAS_EJE = 4,
    FEATURE_INSTANCIAS_FEATURE_POR_PIE = 5
} feature_instancias_t;

/* Banderas: requisitos (eventos y módulos de cómputo) y entradas (señales del crudo). */
#define FEATURE_IC               (1u << 0)
#define FEATURE_TO               (1u << 1)
#define FEATURE_MS               (1u << 2)
#define FEATURE_ZUPT             (1u << 3)
#define FEATURE_BUFFER_ZANCADAS  (1u << 4)
#define FEATURE_FFT              (1u << 5)
#define FEATURE_COORDS_FSR       (1u << 6)
#define FEATURE_UMBRAL_FSR       (1u << 7)
#define FEATURE_FSR              (1u << 8)
#define FEATURE_FSR_ML           (1u << 9)
#define FEATURE_LIN_ACCEL        (1u << 10)
#define FEATURE_GIRO             (1u << 11)
#define FEATURE_ORIENTACION      (1u << 12)
#define FEATURE_IMU_CINTURA      (1u << 13)

typedef struct {
    uint8_t id;
    char bloque;
    uint8_t scope;      /* feature_scope_t */
    uint8_t instancias; /* feature_instancias_t */
    uint32_t banderas;
    uint64_t depende_de; /* bit i = la feature i */
} feature_ficha_t;

extern const feature_ficha_t CATALOGO_FEATURES[CATALOGO_N_FEATURES];

/* La ficha de una feature, o NULL si el id no existe. */
const feature_ficha_t *catalogo_buscar(uint8_t id);

#endif /* MARCHA_CATALOGO_FEATURES_H */
