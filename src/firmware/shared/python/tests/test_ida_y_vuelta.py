"""Idas y vueltas C <-> Python con el `eco` de C (plan, etapa 1; ADR-050, punto 8).

- Una muestra empaquetada en C se lee igual en Python (y da los mismos bytes que el empaquetador
  de Python con los mismos valores físicos).
- Cada mensaje raíz va de Python al C, que lo decodifica y lo vuelve a codificar, y vuelve igual,
  byte a byte, también con las listas y los textos en su máximo.
- La tabla de C compilada coincide con el TOML.
- Los fragmentos de BLE de un lado se rearman en el otro.
"""

from __future__ import annotations

import os
import random
import struct
import subprocess
from pathlib import Path

import pytest

from contratos import ble, catalogo, muestra, tramas
from contratos import mensajes_pb2 as pb

rng = random.Random(1201)


def correr(eco: Path, *args: str, entrada: bytes) -> bytes:
    r = subprocess.run([str(eco), *args], input=entrada, capture_output=True, timeout=60)
    if r.returncode != 0:
        raise AssertionError(f"eco {' '.join(args)} falló ({r.returncode}): {r.stderr.decode(errors='replace')}")
    return r.stdout


def bits(x: float) -> str:
    return format(struct.unpack("<I", struct.pack("<f", x))[0], "08x")


def test_muestra_empaquetada_en_c_se_lee_igual_en_python(eco):
    lineas, esperadas = [], []
    for i in range(500):
        equipo = rng.choice([1, 2, 3])
        acel = [muestra.a_float32(rng.uniform(-20, 20)) for _ in range(3)]
        giro = [muestra.a_float32(rng.uniform(-2500, 2500)) for _ in range(3)]
        angulo = [muestra.a_float32(rng.uniform(-180, 180)) for _ in range(3)]
        fsr = [rng.randint(0, 40950), rng.randint(0, 40950), 0, 0]
        seq, t = rng.randrange(2**32), rng.randrange(2**64)
        if i == 0:  # casos borde
            acel, giro, angulo = [0.25, -0.25, 40.0], [float("nan"), 0.05, -0.05], [0.125, -180.0, 180.0]
        lineas.append(" ".join([str(equipo), str(seq), str(t), *map(bits, acel + giro + angulo), *map(str, fsr)]))
        esperadas.append(muestra.desde_fisico(equipo, seq, t, acel, giro, angulo, fsr))
    salida = correr(eco, "muestra", entrada=("\n".join(lineas) + "\n").encode())
    assert len(salida) == 500 * muestra.BYTES
    assert muestra.leer_varias(salida) == esperadas
    assert salida == b"".join(muestra.empaquetar(m) for m in esperadas)


def uuid() -> bytes:
    return bytes(rng.randrange(1, 256) for _ in range(16))


def texto(n: int) -> str:
    return "".join(rng.choice("abcdefghijklmnopqrstuvwxyz0123456789-_.") for _ in range(n))


def mensajes_de_prueba() -> dict[str, list]:
    evento = pb.Evento(tipo=pb.EVENTO_MS, pie=pb.PIE_DERECHO, stride_seq=2**32 - 1, t_device=2**64 - 1,
                       confianza=0.5, banderas=pb.BANDERA_NO_CROSSOVER | pb.BANDERA_BAJA_CONFIANZA)
    reporte = pb.ReporteEstado(equipo=pb.EQUIPO_PLANTILLA_IZQUIERDA, t_device=36 * 10**9, bateria_mv=3712,
                               temperatura_imu_c=31.25, uptime_s=86400, paquetes_perdidos=17, error_sync_us=42.5)
    sync = pb.RegistroSync(
        equipo=pb.EQUIPO_PLANTILLA_DERECHA,
        beacons=[pb.BeaconRecibido(numero=i, t_cintura=10**10 + i * 10**6, t_local=2**64 - 1 - i) for i in range(32)],
        correcciones=[pb.CorreccionReloj(desde_t_local=10**9 * i, desfase_us=-(10**12) + i, deriva_ppm=-12.75 + i)
                      for i in range(4)],
    )
    info = pb.InfoEquipos(equipos=[
        pb.InfoEquipo(equipo=e, hw_uid=texto(23), firmware_version=texto(23), hw_revision=texto(23), enlazado=True,
                      modelos=[pb.ModeloEnFlash(tipo=texto(23), model_id=uuid(), patient_id=uuid(), version=v + 1)
                               for v in range(4)])
        for e in (pb.EQUIPO_PLANTILLA_IZQUIERDA, pb.EQUIPO_PLANTILLA_DERECHA, pb.EQUIPO_CINTURA)
    ])
    quietud = pb.IndicadorQuietud(equipo=pb.EQUIPO_CINTURA, quieto=True)
    provision = pb.Provision(
        modelos=[pb.ModeloAProvisionar(tipo="mahalanobis", model_id=uuid(), patient_id=uuid(), version=3,
                                       feature_set_version=1, largo=4096, sha256=bytes(range(1, 33)))] * 4,
        set_activo=pb.SetActivo(feature_set_version=1, ids=list(range(1, 65))),
        adaptacion_habilitada=True,
    )
    comandos = [
        pb.Comando(id=1, pedir_info=pb.PedirInfo()),
        pb.Comando(id=2, borrar_buffers_crudo=pb.BorrarBuffersCrudo()),
        pb.Comando(id=3, provision=provision),
        pb.Comando(id=4, provision=pb.Provision(set_activo=pb.SetActivo(feature_set_version=1, ids=[1, 2, 3]))),
        pb.Comando(id=5, calibrar=pb.Calibrar(pose=pb.POSE_SENTADO_PIES_EN_EL_AIRE)),
        pb.Comando(id=6, fijar_umbrales=pb.FijarUmbrales(izquierdo=pb.UmbralesPie(f_on=8525, f_off=6850),
                                                         derecho=pb.UmbralesPie(f_on=9000, f_off=7000))),
        pb.Comando(id=7, armar=pb.Armar(session_id=uuid(), patient_id=uuid(), modo=pb.MODO_EXPLORATORIA,
                                        pie_referencia=pb.PIE_IZQUIERDO)),
        pb.Comando(id=8, cerrar=pb.Cerrar()),
        pb.Comando(id=2**32 - 1, pedido_hora=pb.PedidoHora()),
    ]
    respuestas = [
        pb.Respuesta(id=1, resultado=pb.RESULTADO_OK, info=info),
        pb.Respuesta(id=5, resultado=pb.RESULTADO_OK, calibracion=pb.ResultadoCalibracion(
            pose=pb.POSE_PARADO,
            equipos=[pb.ResultadoPoseEquipo(equipo=e, fsr_promedio=[15000.5, 22000.25, 0.0, 0.0]) for e in (1, 2, 3)])),
        pb.Respuesta(id=9, resultado=pb.RESULTADO_OK, hora=pb.RespuestaHora(t_device=123456789012)),
        pb.Respuesta(id=7, resultado=pb.RESULTADO_ERROR_PACIENTE, detalle=texto(63)),
    ]
    return {
        "udp": [pb.MensajeUdp(beacon=pb.Beacon(numero=2**32 - 1, t_cintura=2**64 - 1))],
        "desde_plantilla": [
            pb.DesdePlantilla(evento=evento),
            pb.DesdePlantilla(reporte=reporte),
            pb.DesdePlantilla(registro_sync=sync),
            pb.DesdePlantilla(quietud=quietud),
            pb.DesdePlantilla(respuesta=respuestas[1]),
            pb.DesdePlantilla(latido=pb.Latido(numero=77)),
        ],
        "hacia_plantilla": [pb.HaciaPlantilla(comando=c) for c in comandos] + [pb.HaciaPlantilla(latido=pb.Latido(numero=1))],
        "zancadas": [pb.MensajeZancadas(evento=evento)],
        "estado": [
            pb.MensajeEstado(reporte=reporte),
            pb.MensajeEstado(registro_sync=sync),
            pb.MensajeEstado(info=info),
            pb.MensajeEstado(quietud=quietud),
        ],
        "comando": comandos,
        "respuesta": respuestas,
    }


@pytest.mark.parametrize("raiz", list(mensajes_de_prueba()))
def test_mensaje_va_y_vuelve(eco, raiz):
    mensajes = mensajes_de_prueba()[raiz]
    flujo = b"".join(tramas.con_largo(m) for m in mensajes)
    vuelta = correr(eco, "mensaje", raiz, entrada=flujo)
    assert vuelta == flujo  # nanopb codifica igual que la librería oficial
    tipo = type(mensajes[0])
    assert [tipo.FromString(c) for c in tramas.separar(vuelta)] == mensajes


def test_el_c_rechaza_lo_que_excede_sus_limites(eco):
    """33 beacons en un lote: más que el max_count de nanopb. El C lo rechaza en vez de desbordar."""
    sync = pb.RegistroSync(beacons=[pb.BeaconRecibido(numero=i) for i in range(33)])
    r = subprocess.run([str(eco), "mensaje", "estado"], input=tramas.con_largo(pb.MensajeEstado(registro_sync=sync)),
                       capture_output=True, timeout=60)
    assert r.returncode == 1


def test_tabla_de_c_igual_al_toml(eco):
    cat = catalogo.cargar()
    scope = {s: i for i, s in enumerate(catalogo.SCOPES)}
    instancias = {s: i for i, s in enumerate(catalogo.INSTANCIAS)}
    esperado = [
        f"{f.id} {f.bloque} {scope[f.scope]} {instancias[f.instancias]} {f.banderas} {sum(1 << d for d in f.depende_de)}"
        for f in cat.features
    ]
    assert correr(eco, "catalogo", entrada=b"").decode().split("\n")[:-1] == esperado


def test_fragmentos_de_un_lado_se_rearman_en_el_otro(eco):
    mensaje = bytes(rng.randrange(256) for _ in range(1153))  # el máximo de DesdePlantilla
    # Python fragmenta, C rearma.
    entrada = b"".join(bytes([len(p)]) + p for p in ble.fragmentar(mensaje, 5))
    salida = correr(eco, "armar", entrada=entrada)
    assert salida == len(mensaje).to_bytes(2, "little") + mensaje
    # C fragmenta, Python rearma.
    salida = correr(eco, "fragmentar", "5", entrada=mensaje)
    paquetes, i = [], 0
    while i < len(salida):
        largo = salida[i]
        paquetes.append(salida[i + 1 : i + 1 + largo])
        i += 1 + largo
    assert paquetes == ble.fragmentar(mensaje, 5)
    a = ble.Armador()
    assert [a.agregar(p) for p in paquetes][-1] == mensaje
