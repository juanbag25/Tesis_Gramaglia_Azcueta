/*
 * Plantilla (insole). Esqueleto de la etapa 1: arranca la placa, se presenta por la consola y
 * enlaza los contratos compartidos, para que CI pruebe que compilan para el micro.
 *
 * Lo que viene (plan, etapa 4): adquisición en el core 1 (ADC a ~1 kHz con DMA y decimación x10,
 * IMU por DMA en el tick — ADR-014, ADR-026), AHRS (SPEC-04), eventos IC/TO/MS con su stride_seq
 * (SPEC-01, SPEC-02), muestras por UDP y eventos por TCP, sincronización (ADR-004, ADR-061) y los
 * comandos de SPEC-11.
 */
#include <stdio.h>

#include "mensajes.pb.h"
#include "muestra.h"
#include "pb_encode.h"
#include "pico/stdlib.h"
#include "placa.h"

int main(void) {
    const bool radio_ok = placa_inicializar();

    char uid[32] = "";
    placa_hw_uid(uid, sizeof uid);
    printf("plantilla %s, placa %s, hw_uid %s\n", MARCHA_VERSION, placa_revision(), uid);

    /* Los contratos enlazan en el micro: la presentación del equipo (SPEC-11) y una muestra. */
    marcha_InfoEquipo info = marcha_InfoEquipo_init_zero;
    snprintf(info.hw_uid, sizeof info.hw_uid, "%s", uid);
    snprintf(info.firmware_version, sizeof info.firmware_version, "%s", MARCHA_VERSION);
    snprintf(info.hw_revision, sizeof info.hw_revision, "%s", placa_revision());
    uint8_t buf[marcha_InfoEquipo_size];
    pb_ostream_t o = pb_ostream_from_buffer(buf, sizeof buf);
    const bool info_ok = pb_encode(&o, marcha_InfoEquipo_fields, &info);
    printf("InfoEquipo: %s, %u bytes\n", info_ok ? "ok" : "error", (unsigned)o.bytes_written);

    muestra_t m = {0};
    uint8_t muestra[MUESTRA_BYTES];
    muestra_empaquetar(&m, muestra);

    bool led = false;
    while (true) {
        if (radio_ok) {
            placa_led(led = !led);
        }
        sleep_ms(500);
    }
}
