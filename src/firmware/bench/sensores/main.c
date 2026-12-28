/*
 * Prueba de banco de los sensores (plan de implementación §5, B5 y B6): manda por la consola USB
 * cada muestra de la plantilla, en CSV y tal como sale de los sensores. Sin radio y sin AHRS.
 *
 * Usa la misma adquisición que va a usar la plantilla (boards/placa.h), con el mismo reparto: el
 * core 1 mide y el core 0 comunica (ADR-025). La captura la guarda y la grafica tools/capturar.py.
 *
 * El LED parpadea una vez por segundo si está midiendo, y rápido si el IMU no contesta.
 */
#include <stdio.h>

#include "pico/multicore.h"
#include "pico/stdio_usb.h"
#include "pico/stdlib.h"
#include "placa.h"

static void medir(void) {
    placa_adquisicion_iniciar(true);
    while (true) {
        __wfi();
    }
}

/* Lo que hace falta para entender la captura sola: va cada vez que se conecta una computadora. */
static void mandar_encabezado(void) {
    char texto[80];
    printf("# firmware: marcha-sensores %s\n", MARCHA_VERSION);
    printf("# placa: %s\n", placa_revision());
    placa_hw_uid(texto, sizeof texto);
    printf("# hw_uid: %s\n", texto);
    placa_imu(texto, sizeof texto);
    printf("# imu: %s\n", texto);
    printf("# unidades: t en us, acel en g, giro en grados/s, temp en C, fsr en suma de 10 lecturas (0 a 40950)\n");
    printf("seq,t_us,ax,ay,az,gx,gy,gz,temp,fsr1,fsr2,fsr3,fsr4,imu_ok\n");
}

static void mandar(const placa_lectura_t *l) {
    printf("%lu,%llu,%.4f,%.4f,%.4f,%.2f,%.2f,%.2f,%.2f,%u,%u,%u,%u,%d\n", (unsigned long)l->seq,
           (unsigned long long)l->t_us, l->acel[0], l->acel[1], l->acel[2], l->giro[0], l->giro[1],
           l->giro[2], l->temp_c, l->fsr[0], l->fsr[1], l->fsr[2], l->fsr[3], l->imu_ok);
}

int main(void) {
    const bool hay_led = placa_inicializar();
    multicore_launch_core1(medir);

    bool conectada = false;
    bool led = false;
    while (true) {
        placa_lectura_t l;
        if (!placa_adquisicion_leer(&l)) {
            sleep_ms(1);
            continue;
        }
        if (stdio_usb_connected() != conectada) {
            conectada = !conectada;
            if (conectada) {
                mandar_encabezado();
            }
        }
        if (conectada) {
            mandar(&l);
        }
        const bool prender = l.seq / (l.imu_ok ? 50 : 10) % 2 == 0;
        if (hay_led && prender != led) {
            placa_led(led = prender);
        }
    }
}
