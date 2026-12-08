/* Capa de drivers del prototipo de banco: Raspberry Pi Pico 2 W (boards/placa.h). */
#include "placa.h"

#include <stdio.h>

#include "pico/cyw43_arch.h"
#include "pico/stdlib.h"
#include "pico/unique_id.h"

bool placa_inicializar(void) {
    stdio_init_all();
    /* La radio del Pico 2 W maneja también el LED. Cada firmware elige su variante de cyw43_arch. */
    if (cyw43_arch_init() != 0) {
        printf("placa: no arrancó la radio (cyw43)\n");
        return false;
    }
    return true;
}

void placa_led(bool encendido) {
    cyw43_arch_gpio_put(CYW43_WL_GPIO_LED_PIN, encendido);
}

size_t placa_hw_uid(char *texto, size_t capacidad) {
    if (capacidad < 2 * PICO_UNIQUE_BOARD_ID_SIZE_BYTES + 1) {
        return 0;
    }
    pico_get_unique_board_id_string(texto, (uint)capacidad);
    return 2 * PICO_UNIQUE_BOARD_ID_SIZE_BYTES;
}

const char *placa_revision(void) {
    return "banco_pico2w";
}
