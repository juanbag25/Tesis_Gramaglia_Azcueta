/* Contrato de la muestra de 39 B: ver muestra.h. */
#include "muestra.h"

#include <math.h>

int16_t muestra_cuantizar(float valor, float factor) {
    if (isnan(valor) || isnan(factor)) {
        return MUESTRA_SIN_DATO;
    }
    const float x = valor * factor; /* producto en float32, como en el micro */
    /* Todo x >= 32766,5 redondea a 32767 o más: se satura antes de redondear. */
    if (x >= 32766.5f) {
        return MUESTRA_MAXIMO;
    }
    if (x <= -32766.5f) {
        return -MUESTRA_MAXIMO;
    }
    return (int16_t)lroundf(x); /* mitades lejos de cero */
}

uint16_t muestra_sumar_fsr(const uint16_t *lecturas, size_t n) {
    uint32_t suma = 0;
    for (size_t i = 0; i < n; i++) {
        suma += lecturas[i];
    }
    return suma > UINT16_MAX ? (uint16_t)UINT16_MAX : (uint16_t)suma;
}

static void poner_u16(uint8_t *p, uint16_t v) {
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)(v >> 8);
}

static void poner_u32(uint8_t *p, uint32_t v) {
    for (int i = 0; i < 4; i++) {
        p[i] = (uint8_t)(v >> (8 * i));
    }
}

static void poner_u64(uint8_t *p, uint64_t v) {
    for (int i = 0; i < 8; i++) {
        p[i] = (uint8_t)(v >> (8 * i));
    }
}

static uint16_t leer_u16(const uint8_t *p) {
    return (uint16_t)(p[0] | ((uint16_t)p[1] << 8));
}

static uint32_t leer_u32(const uint8_t *p) {
    uint32_t v = 0;
    for (int i = 3; i >= 0; i--) {
        v = (v << 8) | p[i];
    }
    return v;
}

static uint64_t leer_u64(const uint8_t *p) {
    uint64_t v = 0;
    for (int i = 7; i >= 0; i--) {
        v = (v << 8) | p[i];
    }
    return v;
}

void muestra_empaquetar(const muestra_t *m, uint8_t salida[MUESTRA_BYTES]) {
    salida[0] = m->device_id;
    poner_u32(&salida[1], m->seq);
    poner_u64(&salida[5], m->t_device_us);
    uint8_t *p = &salida[13];
    for (int i = 0; i < 3; i++, p += 2) {
        poner_u16(p, (uint16_t)m->acel[i]);
    }
    for (int i = 0; i < 3; i++, p += 2) {
        poner_u16(p, (uint16_t)m->giro[i]);
    }
    for (int i = 0; i < 3; i++, p += 2) {
        poner_u16(p, (uint16_t)m->angulo[i]);
    }
    for (unsigned i = 0; i < MUESTRA_N_FSR; i++, p += 2) {
        poner_u16(p, m->fsr[i]);
    }
}

bool muestra_desempaquetar(const uint8_t entrada[MUESTRA_BYTES], muestra_t *m) {
    m->device_id = entrada[0];
    m->seq = leer_u32(&entrada[1]);
    m->t_device_us = leer_u64(&entrada[5]);
    const uint8_t *p = &entrada[13];
    for (int i = 0; i < 3; i++, p += 2) {
        m->acel[i] = (int16_t)leer_u16(p);
    }
    for (int i = 0; i < 3; i++, p += 2) {
        m->giro[i] = (int16_t)leer_u16(p);
    }
    for (int i = 0; i < 3; i++, p += 2) {
        m->angulo[i] = (int16_t)leer_u16(p);
    }
    for (unsigned i = 0; i < MUESTRA_N_FSR; i++, p += 2) {
        m->fsr[i] = leer_u16(p);
    }
    return m->device_id >= MUESTRA_PLANTILLA_IZQUIERDA && m->device_id <= MUESTRA_CINTURA;
}
