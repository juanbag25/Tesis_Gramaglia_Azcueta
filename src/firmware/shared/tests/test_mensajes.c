/* mensajes.proto con nanopb: cada raíz va y vuelve en C, también con las listas llenas. */
#include <string.h>

#include "fragmentos.h"
#include "mensajes.pb.h"
#include "pb_decode.h"
#include "pb_encode.h"
#include "prueba.h"

/* El mensaje más grande tiene que entrar en el máximo de fragmentos de BLE (ADR-051). */
_Static_assert(marcha_DesdePlantilla_size <= BLE_CONTENIDO_MAX * BLE_FRAGMENTOS_MAX, "BLE");
_Static_assert(marcha_MensajeEstado_size <= BLE_CONTENIDO_MAX * BLE_FRAGMENTOS_MAX, "BLE");
_Static_assert(marcha_Respuesta_size <= BLE_CONTENIDO_MAX * BLE_FRAGMENTOS_MAX, "BLE");
/* Un evento entra en una sola notificación de `zancadas`. */
_Static_assert(marcha_MensajeZancadas_size <= BLE_CONTENIDO_MAX, "un evento, un fragmento");

static uint8_t buffer[2048];

static size_t codificar(const pb_msgdesc_t *campos, const void *msg) {
    pb_ostream_t o = pb_ostream_from_buffer(buffer, sizeof buffer);
    if (!pb_encode_ex(&o, campos, msg, PB_ENCODE_DELIMITED)) {
        fprintf(stderr, "error al codificar: %s\n", PB_GET_ERROR(&o));
        return 0;
    }
    return o.bytes_written;
}

static bool decodificar(const pb_msgdesc_t *campos, void *msg, size_t largo) {
    pb_istream_t i = pb_istream_from_buffer(buffer, largo);
    bool ok = pb_decode_ex(&i, campos, msg, PB_DECODE_DELIMITED);
    if (!ok) {
        fprintf(stderr, "error al decodificar: %s\n", PB_GET_ERROR(&i));
    }
    return ok && i.bytes_left == 0;
}

static void evento(void) {
    marcha_MensajeZancadas m;
    memset(&m, 0, sizeof m);
    m.which_cuerpo = marcha_MensajeZancadas_evento_tag;
    m.cuerpo.evento.tipo = marcha_EVENTO_MS;
    m.cuerpo.evento.pie = marcha_PIE_DERECHO;
    m.cuerpo.evento.stride_seq = 123456;
    m.cuerpo.evento.t_device = 36000000000ull;
    m.cuerpo.evento.confianza = 0.5f;
    m.cuerpo.evento.banderas = marcha_BANDERA_NO_CROSSOVER | marcha_BANDERA_BAJA_CONFIANZA;
    size_t n = codificar(marcha_MensajeZancadas_fields, &m);
    CHEQUEAR(n > 0);
    marcha_MensajeZancadas r;
    memset(&r, 0, sizeof r);
    CHEQUEAR(decodificar(marcha_MensajeZancadas_fields, &r, n));
    CHEQUEAR(memcmp(&m, &r, sizeof m) == 0);
}

static void registro_sync_lleno(void) {
    marcha_DesdePlantilla m;
    memset(&m, 0, sizeof m);
    m.which_cuerpo = marcha_DesdePlantilla_registro_sync_tag;
    marcha_RegistroSync *r = &m.cuerpo.registro_sync;
    r->equipo = marcha_EQUIPO_PLANTILLA_IZQUIERDA;
    r->beacons_count = sizeof r->beacons / sizeof r->beacons[0];
    for (pb_size_t i = 0; i < r->beacons_count; i++) {
        r->beacons[i].numero = 4000000000u + i;
        r->beacons[i].t_cintura = 0xFFFFFFFFFFFFull * (i + 1);
        r->beacons[i].t_local = 0xFFFFFFFFFFFFFFFFull - i;
    }
    r->correcciones_count = sizeof r->correcciones / sizeof r->correcciones[0];
    for (pb_size_t i = 0; i < r->correcciones_count; i++) {
        r->correcciones[i].desde_t_local = 1000000ull * i;
        r->correcciones[i].desfase_us = -9000000000000ll + (int64_t)i;
        r->correcciones[i].deriva_ppm = -12.5 + i;
    }
    CHEQUEAR_IGUAL(r->beacons_count, 32);
    size_t n = codificar(marcha_DesdePlantilla_fields, &m);
    CHEQUEAR(n > 0 && n <= marcha_DesdePlantilla_size + 2);
    marcha_DesdePlantilla d;
    memset(&d, 0, sizeof d);
    CHEQUEAR(decodificar(marcha_DesdePlantilla_fields, &d, n));
    CHEQUEAR(memcmp(&m, &d, sizeof m) == 0);
}

static void comando_provision(void) {
    marcha_Comando m;
    memset(&m, 0, sizeof m);
    m.id = 7;
    m.which_cuerpo = marcha_Comando_provision_tag;
    marcha_Provision *p = &m.cuerpo.provision;
    p->has_set_activo = true;
    p->set_activo.feature_set_version = 1;
    p->set_activo.ids_count = 64;
    for (pb_size_t i = 0; i < 64; i++) {
        p->set_activo.ids[i] = i + 1;
    }
    p->adaptacion_habilitada = true;
    p->modelos_count = 4;
    for (pb_size_t i = 0; i < 4; i++) {
        strcpy(p->modelos[i].tipo, "mahalanobis");
        memset(p->modelos[i].model_id, 0x10 + i, 16);
        memset(p->modelos[i].patient_id, 0xA0, 16);
        memset(p->modelos[i].sha256, 0x5A, 32);
        p->modelos[i].version = 3 + i;
        p->modelos[i].feature_set_version = 1;
        p->modelos[i].largo = 4096;
    }
    size_t n = codificar(marcha_Comando_fields, &m);
    CHEQUEAR(n > 0);
    marcha_Comando d;
    memset(&d, 0, sizeof d);
    CHEQUEAR(decodificar(marcha_Comando_fields, &d, n));
    CHEQUEAR(memcmp(&m, &d, sizeof m) == 0);
}

static void respuesta_info(void) {
    marcha_Respuesta m;
    memset(&m, 0, sizeof m);
    m.id = 9;
    m.resultado = marcha_RESULTADO_OK;
    memset(m.detalle, 'x', sizeof m.detalle - 1);
    m.which_cuerpo = marcha_Respuesta_info_tag;
    m.cuerpo.info.equipos_count = 3;
    for (pb_size_t e = 0; e < 3; e++) {
        marcha_InfoEquipo *q = &m.cuerpo.info.equipos[e];
        q->equipo = (marcha_Equipo)(e + 1);
        strcpy(q->hw_uid, "E6614103E7452D2F");
        strcpy(q->firmware_version, "0.1.0");
        strcpy(q->hw_revision, "banco_pico2w");
        q->enlazado = true;
        q->modelos_count = 4;
        for (pb_size_t i = 0; i < 4; i++) {
            strcpy(q->modelos[i].tipo, "isolation_forest");
            memset(q->modelos[i].model_id, 1 + i, 16);
            memset(q->modelos[i].patient_id, 0xC3, 16);
            q->modelos[i].version = 1;
        }
    }
    size_t n = codificar(marcha_Respuesta_fields, &m);
    CHEQUEAR(n > 0);
    marcha_Respuesta d;
    memset(&d, 0, sizeof d);
    CHEQUEAR(decodificar(marcha_Respuesta_fields, &d, n));
    CHEQUEAR(memcmp(&m, &d, sizeof m) == 0);
}

static void texto_demasiado_largo(void) {
    /* Un lector con max_size rechaza un texto más largo que el declarado, sin desbordar. */
    const uint8_t crudo[] = {
        0x1A, 70, /* campo 3 (detalle), largo 70 > 63 */
        'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a',
        'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a',
        'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a',
        'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a', 'a',
    };
    marcha_Respuesta d;
    memset(&d, 0, sizeof d);
    pb_istream_t i = pb_istream_from_buffer(crudo, sizeof crudo);
    CHEQUEAR(!pb_decode(&i, marcha_Respuesta_fields, &d));
}

int main(void) {
    evento();
    registro_sync_lleno();
    comando_provision();
    respuesta_info();
    texto_demasiado_largo();
    return prueba_terminar("mensajes");
}
