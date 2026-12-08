/* Tabla de C del catálogo: coherencia interna. Que coincida con el TOML lo verifican
 * tools/generar.py --verificar (el fuente) y test_ida_y_vuelta.py (el binario compilado). */
#include "catalogo_features.h"
#include "prueba.h"

int main(void) {
    CHEQUEAR_IGUAL(CATALOGO_N_FEATURES, 47);
    unsigned long long vistos = 0;
    for (unsigned i = 0; i < CATALOGO_N_FEATURES; i++) {
        const feature_ficha_t *f = &CATALOGO_FEATURES[i];
        CHEQUEAR(f->id >= 1 && f->id <= 47);
        CHEQUEAR(!(vistos & (1ull << f->id)));
        vistos |= 1ull << f->id;
        CHEQUEAR(f->bloque >= 'A' && f->bloque <= 'I');
        CHEQUEAR(catalogo_buscar(f->id) == f);
        CHEQUEAR((f->depende_de & (1ull << f->id)) == 0);
    }
    CHEQUEAR(catalogo_buscar(0) == NULL);
    CHEQUEAR(catalogo_buscar(48) == NULL);

    /* Algunas fichas conocidas (Vista 3, Parte A). */
    const feature_ficha_t *doble_apoyo = catalogo_buscar(4);
    CHEQUEAR(doble_apoyo->scope == FEATURE_SCOPE_BILATERAL);
    const feature_ficha_t *largo = catalogo_buscar(6);
    CHEQUEAR(largo->banderas & FEATURE_ZUPT);
    CHEQUEAR(largo->banderas & FEATURE_LIN_ACCEL);
    const feature_ficha_t *velocidad = catalogo_buscar(7);
    CHEQUEAR(velocidad->depende_de == ((1ull << 6) | (1ull << 1)));
    const feature_ficha_t *pico = catalogo_buscar(12);
    CHEQUEAR(pico->instancias == FEATURE_INSTANCIAS_FSR_X_SUBFASE);
    const feature_ficha_t *cop = catalogo_buscar(22);
    CHEQUEAR(cop->banderas & FEATURE_FSR_ML);
    const feature_ficha_t *ihr = catalogo_buscar(45);
    CHEQUEAR(ihr->scope == FEATURE_SCOPE_TRUNK && ihr->bloque == 'I');
    return prueba_terminar("catalogo");
}
