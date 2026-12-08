"""Generador sintético de marcha (plan de implementación, etapa 1).

Produce las muestras de los tres equipos —las dos plantillas y la cintura— con IC, TO y MS
conocidos y anomalías configurables: asimetría entre pies, `no_crossover` (SPEC-01) y pausas.
Sirve para los golden vectors, para el seed.sql de la base y para probar el host sin hardware.

No pretende realismo fino: las curvas tienen la forma típica de una zancada (el talón carga, la
carga pasa a la punta, el pie despega y vuela) con magnitudes plausibles. Lo que importa es que los
eventos "verdaderos" salen de aplicar las definiciones de SPEC-01 a la señal sin ruido, con los
umbrales de ADR-062, así cualquier detector se puede comparar contra ellos.

Convenciones:
- tiempo: la cuenta en µs de la cintura (ADR-056); los tres equipos muestrean en los mismos instantes;
- FSR: fsr1 = punta (F_ante), fsr2 = talón (F_post), fsr3 = fsr4 = 0 (Vista 1 §1); en las unidades
  de la muestra (suma de 10 lecturas); la cintura lleva los FSR en 0 (ADR-048);
- IMU: el eje y es el sagital (el giro del pie al caminar va en gy);
- stride_seq: la primera zancada después de arm() es la 1. Los TO y MS de un apoyo que empezó antes
  del primer IC no pertenecen a ninguna zancada y no se emiten.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from contratos import muestra
from contratos.muestra import Equipo

FRECUENCIA_HZ = 100
PERIODO_US = 1_000_000 // FRECUENCIA_HZ

# Bits de BanderaEvento (mensajes.proto).
BANDERA_BAJA_CONFIANZA = 1
BANDERA_NO_CROSSOVER = 2


@dataclass(frozen=True)
class Pie:
    """Parámetros de un pie. Las cargas van en cuentas del ADC (0 a 4095), por lectura."""

    fraccion_apoyo: float = 0.62
    cero_punta: float = 150.0  # sin carga: sentado con los pies en el aire (ADR-062)
    cero_talon: float = 200.0
    carga_punta: float = 1500.0  # parado quieto con el peso repartido (ADR-062)
    carga_talon: float = 2200.0
    pico_punta: float = 2400.0  # máximos del apoyo al caminar
    pico_talon: float = 2600.0
    no_crossover: bool = False  # la carga nunca pasa al antepié
    escala_movimiento: float = 1.0  # amplitud del giro y la aceleración del pie (asimetría)


@dataclass(frozen=True)
class Pausa:
    """La persona se frena con los dos pies apoyados: en el primer doble apoyo desde `desde_s`."""

    desde_s: float
    duracion_s: float


@dataclass(frozen=True)
class Parametros:
    duracion_s: float = 30.0
    tiempo_zancada_s: float = 1.2
    desfase_derecho: float = 0.5  # fracción de zancada entre el IC izquierdo y el derecho
    izquierdo: Pie = field(default_factory=Pie)
    derecho: Pie = field(default_factory=Pie)
    pausas: tuple[Pausa, ...] = ()
    ruido_fsr: float = 3.0  # desvío de cada lectura del ADC, en cuentas
    ruido_imu: float = 1.0  # factor sobre el ruido típico del MPU-6050 (~3 mg, ~0,04 °/s)
    fraccion_perdidas: float = 0.0  # muestras que no llegan (quedan huecos en el seq)
    t0_us: int = 5_000_000  # cuenta de la cintura al arm()
    seq0: tuple[int, int, int] = (0, 0, 0)  # primer seq de izquierda, derecha y cintura
    umbral_on: float = 0.15  # ADR-062
    umbral_off: float = 0.10
    semilla: int = 1


@dataclass(frozen=True)
class EventoVerdadero:
    tipo: str  # "IC", "TO" o "MS"
    pie: str  # "left" o "right"
    stride_seq: int
    t_device: int
    confianza: float
    banderas: int


@dataclass
class Sesion:
    parametros: Parametros
    muestras: dict[Equipo, np.ndarray]  # con muestra.DTYPE; sin las que se perdieron
    eventos: list[EventoVerdadero]  # ordenados por t_device
    calibracion: dict  # como sessions.fsr_calibration, en unidades de la muestra
    pausas_us: list[tuple[int, int]]  # (inicio, fin) de cada pausa en la cuenta de la cintura


def _suave(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def _fase(tau: np.ndarray, desfase: float, periodo: float) -> np.ndarray:
    x = tau - desfase
    return x - np.floor(x / periodo) * periodo  # tiempo desde el último IC nominal


def _ubicar_pausas(p: Parametros) -> list[tuple[float, float]]:
    """(inicio nominal, duración) de cada pausa, puesta en el medio de un doble apoyo."""
    t_z = p.tiempo_zancada_s
    paso = 0.001
    ubicadas = []
    for pausa in sorted(p.pausas, key=lambda x: x.desde_s):
        tau = np.arange(pausa.desde_s, pausa.desde_s + 2 * t_z, paso)
        izq = _fase(tau, 0.0, t_z) < p.izquierdo.fraccion_apoyo * t_z
        der = _fase(tau, p.desfase_derecho * t_z, t_z) < p.derecho.fraccion_apoyo * t_z
        ambos = np.flatnonzero(izq & der)
        if ambos.size == 0:
            raise ValueError("con estos parámetros no hay doble apoyo donde frenar")
        inicio = ambos[0]
        fin = inicio
        while fin + 1 < len(tau) and izq[fin + 1] and der[fin + 1]:
            fin += 1
        ubicadas.append((float(tau[(inicio + fin) // 2]), pausa.duracion_s))
    return ubicadas


def _tiempo_nominal(t: np.ndarray, pausas: list[tuple[float, float]]) -> tuple[np.ndarray, np.ndarray]:
    """Pasa el tiempo real al de la marcha sin pausas; durante una pausa, el tiempo se congela."""
    tau = t.copy()
    en_pausa = np.zeros(t.shape, dtype=bool)
    acumulado = 0.0
    for inicio_nominal, duracion in pausas:
        inicio_real = inicio_nominal + acumulado
        dentro = (t >= inicio_real) & (t < inicio_real + duracion)
        despues = t >= inicio_real + duracion
        tau[dentro] = inicio_nominal
        en_pausa |= dentro
        tau[despues] -= duracion
        acumulado += duracion
    return tau, en_pausa


def _fsr_pie(u: np.ndarray, apoyo: float, pie: Pie) -> tuple[np.ndarray, np.ndarray]:
    """Carga de punta y talón (cuentas por lectura) según el tiempo desde el IC nominal."""
    en_apoyo = u < apoyo
    fase = np.where(en_apoyo, u / apoyo, 0.0)
    amp_talon = pie.pico_talon - pie.cero_talon
    amp_punta = pie.pico_punta - pie.cero_punta
    sube = _suave(fase / 0.12)
    if pie.no_crossover:
        # El talón sigue cargado hasta el final y la punta nunca lo alcanza.
        talon = amp_talon * sube * (1.0 - _suave((fase - 0.85) / 0.15))
        punta = 0.45 * amp_talon * _suave((fase - 0.15) / 0.30) * (1.0 - _suave((fase - 0.70) / 0.20))
    else:
        talon = amp_talon * sube * (1.0 - _suave((fase - 0.30) / 0.30))
        punta = amp_punta * _suave((fase - 0.15) / 0.30) * (1.0 - _suave((fase - 0.85) / 0.15))
    talon = np.where(en_apoyo, talon, 0.0) + pie.cero_talon
    punta = np.where(en_apoyo, punta, 0.0) + pie.cero_punta
    return punta, talon


def _imu_pie(u: np.ndarray, apoyo: float, zancada: float, pie: Pie, tau: np.ndarray, en_pausa: np.ndarray):
    """Aceleración lineal (g), giro (°/s) y ángulos (°) de una plantilla."""
    en_apoyo = u < apoyo
    p = np.where(en_apoyo, u / apoyo, 0.0)
    q = np.where(en_apoyo, 0.0, (u - apoyo) / (zancada - apoyo))
    e = pie.escala_movimiento
    vuelo = ~en_apoyo
    gy = np.where(vuelo, 320.0 * np.sin(np.pi * q), 0.0)
    gy += np.where(en_apoyo & (p < 0.1), -80.0 * (1.0 - p / 0.1), 0.0)
    gy += np.where(en_apoyo & (p > 0.9), -120.0 * (p - 0.9) / 0.1, 0.0)
    gx = np.where(vuelo, 20.0 * np.sin(2 * np.pi * q), 0.0)
    gz = np.where(vuelo, 15.0 * np.sin(np.pi * q), 0.0)
    pitch = np.where(en_apoyo, 20.0 * (1.0 - _suave(p / 0.1)) - 30.0 * _suave((p - 0.7) / 0.3), -30.0 + 50.0 * _suave(q))
    roll = 3.0 * np.sin(2 * np.pi * (u / zancada))
    yaw = 0.5 * tau / 60.0 + np.where(vuelo, 2.0 * np.sin(np.pi * q), 0.0)
    ax = np.where(vuelo, 1.5 * np.sin(2 * np.pi * q), 0.0)
    ay = np.where(vuelo, 0.2 * np.sin(2 * np.pi * q), 0.0)
    az = np.where(vuelo, 0.8 * np.sin(np.pi * q), 0.0) + np.where(en_apoyo, 2.5 * np.exp(-u / 0.015), 0.0)
    acel = np.stack([ax, ay, az], axis=1) * e
    giro = np.stack([gx, gy, gz], axis=1) * e
    angulo = np.stack([pitch * e, roll, yaw], axis=1)
    acel[en_pausa] = 0.0  # quieto: sin aceleración ni giro
    giro[en_pausa] = 0.0
    return acel, giro, angulo


def _imu_cintura(tau: np.ndarray, zancada: float, en_pausa: np.ndarray):
    """IMU del tronco (~L4-L5): oscila dos veces por zancada en vertical y AP, una en ML."""
    w = 2 * np.pi / zancada
    acel = np.stack([0.15 * np.sin(2 * w * tau + 0.5), 0.10 * np.sin(w * tau), 0.25 * np.cos(2 * w * tau)], axis=1)
    giro = np.stack([8.0 * np.sin(w * tau), 5.0 * np.sin(2 * w * tau), 6.0 * np.sin(w * tau + 1.0)], axis=1)
    angulo = np.stack([3.0 + 1.5 * np.sin(2 * w * tau), 2.0 * np.sin(w * tau), 0.3 * tau / 60.0], axis=1)
    acel[en_pausa] = 0.0
    giro[en_pausa] = 0.0
    return acel, giro, angulo


def _calibracion_pie(pie: Pie, p: Parametros) -> dict:
    k = muestra.LECTURAS_POR_FSR
    cero = {"fsr1": pie.cero_punta * k, "fsr2": pie.cero_talon * k}
    carga = {"fsr1": pie.carga_punta * k, "fsr2": pie.carga_talon * k}
    cero["total"] = cero["fsr1"] + cero["fsr2"]
    carga["total"] = carga["fsr1"] + carga["fsr2"]
    rango = carga["total"] - cero["total"]
    return {
        "cero": cero,
        "carga": carga,
        "f_on": cero["total"] + p.umbral_on * rango,
        "f_off": cero["total"] + p.umbral_off * rango,
        "porcentaje_on": p.umbral_on,
        "porcentaje_off": p.umbral_off,
    }


def detectar_eventos(punta: np.ndarray, talon: np.ndarray, t_device: np.ndarray, f_on: float, f_off: float,
                     pie: str) -> list[EventoVerdadero]:
    """Las definiciones de SPEC-01 sobre una señal limpia (sin refractario ni banda de MS).

    IC: F_total cruza F_on hacia arriba. TO: cruza F_off hacia abajo. MS: primer instante del apoyo
    con F_ante >= F_post; si no hay cruce, el máximo de F_ante/F_post, con no_crossover y baja
    confianza.
    """
    total = punta + talon
    eventos: list[EventoVerdadero] = []
    en_apoyo = bool(total[0] >= f_on)
    zancada = 0
    abierta = False  # el apoyo actual tiene IC (si no, empezó antes de arm())
    inicio = 0
    ms_emitido = False
    for i in range(1, len(total)):
        if not en_apoyo and total[i] >= f_on:
            en_apoyo, abierta, inicio, ms_emitido = True, True, i, False
            zancada += 1
            eventos.append(EventoVerdadero("IC", pie, zancada, int(t_device[i]), 1.0, 0))
        elif en_apoyo and total[i] < f_off:
            en_apoyo = False
            if abierta:
                if not ms_emitido:
                    tramo = slice(inicio, i)
                    j = inicio + int(np.argmax(punta[tramo] / talon[tramo]))
                    eventos.append(EventoVerdadero("MS", pie, zancada, int(t_device[j]), 0.0,
                                                   BANDERA_NO_CROSSOVER | BANDERA_BAJA_CONFIANZA))
                eventos.append(EventoVerdadero("TO", pie, zancada, int(t_device[i]), 1.0, 0))
            abierta = False
        if en_apoyo and abierta and not ms_emitido and punta[i] >= talon[i]:
            ms_emitido = True
            eventos.append(EventoVerdadero("MS", pie, zancada, int(t_device[i]), 1.0, 0))
    return eventos


def generar(p: Parametros = Parametros()) -> Sesion:
    rng = np.random.default_rng(p.semilla)
    n = int(round(p.duracion_s * FRECUENCIA_HZ))
    t = np.arange(n) / FRECUENCIA_HZ
    t_device = p.t0_us + np.arange(n, dtype=np.uint64) * PERIODO_US
    pausas = _ubicar_pausas(p)
    tau, en_pausa = _tiempo_nominal(t, pausas)
    z = p.tiempo_zancada_s
    k = muestra.LECTURAS_POR_FSR

    muestras: dict[Equipo, np.ndarray] = {}
    eventos: list[EventoVerdadero] = []
    calibracion: dict[str, dict] = {}
    ruido_acel, ruido_giro, ruido_angulo = 0.003 * p.ruido_imu, 0.04 * p.ruido_imu, 0.02 * p.ruido_imu

    pies = (
        (Equipo.PLANTILLA_IZQUIERDA, "left", p.izquierdo, 0.0, p.seq0[0]),
        (Equipo.PLANTILLA_DERECHA, "right", p.derecho, p.desfase_derecho * z, p.seq0[1]),
    )
    for equipo, nombre, pie, desfase, seq0 in pies:
        u = _fase(tau, desfase, z)
        apoyo = pie.fraccion_apoyo * z
        punta, talon = _fsr_pie(u, apoyo, pie)
        cal = _calibracion_pie(pie, p)
        calibracion[nombre] = cal
        eventos += detectar_eventos(punta * k, talon * k, t_device, cal["f_on"], cal["f_off"], nombre)
        # Cada valor de la muestra es la suma de 10 lecturas con ruido propio.
        fsr = np.zeros((n, muestra.N_FSR))
        fsr[:, 0] = punta * k + rng.normal(0.0, p.ruido_fsr * np.sqrt(k), n)
        fsr[:, 1] = talon * k + rng.normal(0.0, p.ruido_fsr * np.sqrt(k), n)
        fsr = np.clip(np.rint(fsr), 0, 4095 * k)
        acel, giro, angulo = _imu_pie(u, apoyo, z, pie, tau, en_pausa)
        muestras[equipo] = _armar(equipo, seq0, t_device, acel + rng.normal(0, ruido_acel, acel.shape),
                                  giro + rng.normal(0, ruido_giro, giro.shape),
                                  angulo + rng.normal(0, ruido_angulo, angulo.shape), fsr)

    acel, giro, angulo = _imu_cintura(tau, z, en_pausa)
    muestras[Equipo.CINTURA] = _armar(Equipo.CINTURA, p.seq0[2], t_device,
                                      acel + rng.normal(0, ruido_acel, acel.shape),
                                      giro + rng.normal(0, ruido_giro, giro.shape),
                                      angulo + rng.normal(0, ruido_angulo, angulo.shape),
                                      np.zeros((n, muestra.N_FSR)))

    if p.fraccion_perdidas > 0:
        for equipo in muestras:
            quedan = rng.random(n) >= p.fraccion_perdidas
            muestras[equipo] = muestras[equipo][quedan]

    eventos.sort(key=lambda e: (e.t_device, e.pie, e.tipo))
    acumulado = 0.0
    pausas_us = []
    for inicio, duracion in pausas:
        desde = p.t0_us + int(round((inicio + acumulado) * 1e6))
        pausas_us.append((desde, desde + int(round(duracion * 1e6))))
        acumulado += duracion
    return Sesion(p, muestras, eventos, calibracion, pausas_us)


def _armar(equipo: Equipo, seq0: int, t_device: np.ndarray, acel: np.ndarray, giro: np.ndarray,
           angulo: np.ndarray, fsr: np.ndarray) -> np.ndarray:
    n = len(t_device)
    a = np.zeros(n, dtype=muestra.DTYPE)
    a["device_id"] = int(equipo)
    a["seq"] = (seq0 + np.arange(n)) & 0xFFFFFFFF
    a["t_device"] = t_device
    for i, c in enumerate(("ax", "ay", "az")):
        a[c] = muestra.cuantizar_arreglo(acel[:, i], muestra.FACTOR_ACEL)
    for i, c in enumerate(("gx", "gy", "gz")):
        a[c] = muestra.cuantizar_arreglo(giro[:, i], muestra.FACTOR_GIRO)
    for i, c in enumerate(("pitch", "roll", "yaw")):
        a[c] = muestra.cuantizar_arreglo(angulo[:, i], muestra.FACTOR_ANGULO)
    for i, c in enumerate(("fsr1", "fsr2", "fsr3", "fsr4")):
        a[c] = fsr[:, i].astype(np.uint16)
    return a


def intercaladas(sesion: Sesion) -> np.ndarray:
    """Las muestras de los tres equipos en el orden en que las reenviaría la cintura."""
    todas = np.concatenate(list(sesion.muestras.values()))
    return todas[np.lexsort((todas["device_id"], todas["t_device"]))]


def notificaciones_stream(sesion: Sesion) -> list[bytes]:
    """La característica `stream` del BLE: de a 4 muestras por notificación (ADR-051)."""
    from contratos import ble

    filas = intercaladas(sesion).tobytes()
    paso = ble.MUESTRAS_POR_NOTIFICACION * muestra.BYTES
    return [
        ble.fragmentar(filas[i : i + paso], numero)[0]
        for numero, i in enumerate(range(0, len(filas), paso))
    ]


def eventos_proto(sesion: Sesion) -> list:
    """Los eventos verdaderos como los mandaría la plantilla (MensajeZancadas de mensajes.proto)."""
    from contratos import mensajes_pb2 as pb

    tipo = {"IC": pb.EVENTO_IC, "TO": pb.EVENTO_TO, "MS": pb.EVENTO_MS}
    pie = {"left": pb.PIE_IZQUIERDO, "right": pb.PIE_DERECHO}
    return [
        pb.MensajeZancadas(evento=pb.Evento(tipo=tipo[e.tipo], pie=pie[e.pie], stride_seq=e.stride_seq,
                                            t_device=e.t_device, confianza=e.confianza, banderas=e.banderas))
        for e in sesion.eventos
    ]
