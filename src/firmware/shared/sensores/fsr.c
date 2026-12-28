/* Decimación x10 de los FSR. Ver fsr.h. */
#include "fsr.h"

#include "muestra.h"

void fsr_decimar(const volatile uint16_t *anillo, size_t largo, size_t siguiente, size_t sensores,
                 uint16_t *suma) {
    const size_t ronda_en_curso = siguiente - siguiente % sensores;
    for (size_t s = 0; s < sensores; s++) {
        uint16_t lecturas[MUESTRA_LECTURAS_POR_FSR];
        for (size_t i = 0; i < MUESTRA_LECTURAS_POR_FSR; i++) {
            lecturas[i] = anillo[(ronda_en_curso + largo - (i + 1) * sensores + s) % largo];
        }
        suma[s] = muestra_sumar_fsr(lecturas, MUESTRA_LECTURAS_POR_FSR);
    }
}
