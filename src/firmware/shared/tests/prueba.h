/* Mínimo para los tests de C en la computadora: cuenta los chequeos y sale con 1 si alguno falla. */
#ifndef MARCHA_PRUEBA_H
#define MARCHA_PRUEBA_H

#include <stdio.h>

static int prueba_total = 0;
static int prueba_fallas = 0;

#define CHEQUEAR(cond)                                                              \
    do {                                                                            \
        prueba_total++;                                                             \
        if (!(cond)) {                                                              \
            prueba_fallas++;                                                        \
            fprintf(stderr, "%s:%d: falló: %s\n", __FILE__, __LINE__, #cond);       \
        }                                                                           \
    } while (0)

#define CHEQUEAR_IGUAL(a, b)                                                        \
    do {                                                                            \
        long long _a = (long long)(a), _b = (long long)(b);                         \
        prueba_total++;                                                             \
        if (_a != _b) {                                                             \
            prueba_fallas++;                                                        \
            fprintf(stderr, "%s:%d: %s = %lld, se esperaba %lld\n", __FILE__,       \
                    __LINE__, #a, _a, _b);                                          \
        }                                                                           \
    } while (0)

static inline int prueba_terminar(const char *nombre) {
    printf("%s: %d de %d chequeos OK\n", nombre, prueba_total - prueba_fallas, prueba_total);
    return prueba_fallas ? 1 : 0;
}

#endif /* MARCHA_PRUEBA_H */
