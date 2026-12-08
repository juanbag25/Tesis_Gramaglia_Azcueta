/*
 * Cintura (waist). Esqueleto de la etapa 1: periférico BLE con la tabla GATT de cintura.gatt
 * (ADR-051), los servicios de batería e información del dispositivo, y anuncio con el UUID del
 * servicio propio. Enlaza los contratos compartidos.
 *
 * Lo que viene (plan, etapa 4): AP para las plantillas, beacon (ADR-061), su propio crudo
 * (ADR-048), el servicio con prioridades y fragmentación, SPEC-11 para los modos de captura, el
 * canal de estado, el heartbeat (ADR-049) y el pairing con passkey fijo y bond (ADR-028; se
 * prueba antes en el banco, B4).
 */
#include <stdio.h>
#include <string.h>

#include "btstack.h"
#include "cintura.h" /* generado desde cintura.gatt */
#include "fragmentos.h"
#include "mensajes.pb.h"
#include "pico/cyw43_arch.h"
#include "pico/stdlib.h"
#include "placa.h"

/* Anuncio: flags + UUID de 128 bits del servicio propio (cintura.gatt), en little-endian. */
static const uint8_t anuncio[] = {
    0x02, BLUETOOTH_DATA_TYPE_FLAGS, 0x06,
    0x11, BLUETOOTH_DATA_TYPE_COMPLETE_LIST_OF_128_BIT_SERVICE_CLASS_UUIDS,
    /* 7d990001-0ff9-44fa-b80e-a3cf82c811bf */
    0xbf, 0x11, 0xc8, 0x82, 0xcf, 0xa3, 0x0e, 0xb8, 0xfa, 0x44, 0xf9, 0x0f, 0x01, 0x00, 0x99, 0x7d,
};

/* Respuesta al escaneo: el nombre (el anuncio no tiene lugar para el nombre y el UUID juntos). */
static const uint8_t respuesta_escaneo[] = {
    0x0F, BLUETOOTH_DATA_TYPE_COMPLETE_LOCAL_NAME,
    'M', 'a', 'r', 'c', 'h', 'a', ' ', 'C', 'i', 'n', 't', 'u', 'r', 'a',
};

static btstack_packet_callback_registration_t registro_hci;
static char hw_uid[32];

static void eventos(uint8_t tipo, uint16_t canal, uint8_t *paquete, uint16_t largo) {
    (void)canal;
    (void)largo;
    if (tipo != HCI_EVENT_PACKET) {
        return;
    }
    switch (hci_event_packet_get_type(paquete)) {
        case BTSTACK_EVENT_STATE:
            if (btstack_event_state_get_state(paquete) == HCI_STATE_WORKING) {
                bd_addr_t propia;
                gap_local_bd_addr(propia);
                printf("BLE listo: %s\n", bd_addr_to_str(propia));
            }
            break;
        case HCI_EVENT_DISCONNECTION_COMPLETE:
            printf("host desconectado\n");
            break;
        default:
            break;
    }
}

/* Las características del servicio propio son dinámicas: las atiende el firmware. */
static uint16_t leer_atributo(hci_con_handle_t conexion, uint16_t handle, uint16_t desde, uint8_t *buffer,
                              uint16_t capacidad) {
    (void)conexion;
    (void)handle;
    (void)desde;
    (void)buffer;
    (void)capacidad;
    return 0; /* etapa 4: `estado` a demanda */
}

static int escribir_atributo(hci_con_handle_t conexion, uint16_t handle, uint16_t modo, uint16_t desde,
                             uint8_t *buffer, uint16_t largo) {
    (void)conexion;
    (void)handle;
    (void)modo;
    (void)desde;
    (void)buffer;
    (void)largo;
    return 0; /* etapa 4: `control` (SPEC-11) y suscripciones */
}

int main(void) {
    if (!placa_inicializar()) {
        while (true) {
            sleep_ms(1000);
        }
    }
    placa_hw_uid(hw_uid, sizeof hw_uid);
    printf("cintura %s, placa %s, hw_uid %s\n", MARCHA_VERSION, placa_revision(), hw_uid);
    printf("mensaje más grande: %u B, %u fragmentos de BLE\n", (unsigned)marcha_DesdePlantilla_size,
           (unsigned)ble_cantidad_fragmentos(marcha_DesdePlantilla_size, BLE_CONTENIDO_MAX));

    l2cap_init();
    sm_init();
    att_server_init(profile_data, leer_atributo, escribir_atributo);

    battery_service_server_init(100); /* etapa 4: la tensión de VSYS */
    device_information_service_server_init();
    device_information_service_server_set_manufacturer_name("ITBA, proyecto final de Bioingenieria");
    device_information_service_server_set_model_number("Marcha Cintura");
    device_information_service_server_set_serial_number(hw_uid);
    device_information_service_server_set_hardware_revision(placa_revision());
    device_information_service_server_set_firmware_revision(MARCHA_VERSION);

    registro_hci.callback = &eventos;
    hci_add_event_handler(&registro_hci);
    att_server_register_packet_handler(eventos);

    bd_addr_t nula = {0};
    gap_advertisements_set_params(800, 800, 0 /* ADV_IND */, 0, nula, 0x07, 0x00); /* cada 500 ms */
    gap_advertisements_set_data(sizeof anuncio, (uint8_t *)anuncio);
    gap_scan_response_set_data(sizeof respuesta_escaneo, (uint8_t *)respuesta_escaneo);
    gap_advertisements_enable(1);

    hci_power_control(HCI_POWER_ON);

    bool led = false;
    while (true) {
        placa_led(led = !led);
        sleep_ms(500);
    }
}
