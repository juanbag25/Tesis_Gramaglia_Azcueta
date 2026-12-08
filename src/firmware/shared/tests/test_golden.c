/* Golden vector de la función pura de ejemplo, muestra_cuantizar() (arnés C<->Python, ADR-021).
 *
 * Los vectores los fija Python (contratos.muestra.cuantizar, plan §2) en golden/cuantizar.csv:
 * valor como patrón de bits del float32, factor y resultado esperado. El C tiene que dar
 * exactamente lo mismo: la cuantización es entera, su tolerancia es cero.
 */
#include <stdlib.h>
#include <string.h>

#include "muestra.h"
#include "prueba.h"

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "uso: %s golden/cuantizar.csv\n", argv[0]);
        return 2;
    }
    FILE *f = fopen(argv[1], "r");
    if (!f) {
        perror(argv[1]);
        return 2;
    }
    char linea[128];
    if (!fgets(linea, sizeof linea, f)) { /* encabezado */
        fprintf(stderr, "%s está vacío\n", argv[1]);
        return 2;
    }
    int filas = 0;
    while (fgets(linea, sizeof linea, f)) {
        unsigned long bits;
        float factor;
        long esperado;
        if (sscanf(linea, "%lx,%f,%ld", &bits, &factor, &esperado) != 3) {
            continue;
        }
        uint32_t b = (uint32_t)bits;
        float valor;
        memcpy(&valor, &b, sizeof valor);
        const int16_t obtenido = muestra_cuantizar(valor, factor);
        if (obtenido != esperado) {
            fprintf(stderr, "valor 0x%08lx (%.9g) x %g: C da %d, el golden dice %ld\n", bits, (double)valor,
                    (double)factor, obtenido, esperado);
        }
        CHEQUEAR(obtenido == esperado);
        filas++;
    }
    fclose(f);
    CHEQUEAR(filas > 0);
    return prueba_terminar("golden cuantizar");
}
