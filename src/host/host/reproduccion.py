"""La cintura simulada: reproduce una marcha como si llegara por BLE (plan, etapa 2).

Contesta los comandos de SPEC-11 con su máquina de estados y, después de `armar`, manda por las mismas
características y con los mismos bytes que mandaría el equipo: muestras de a 4, eventos y el canal de
estado. Lo que reproduce sale del generador sintético o de una sesión ya grabada en Parquet.

Sirve para probar todo lo que está de este lado del enlace. No prueba el enlace: ni la radio, ni el
emparejado, ni las demoras del BLE (etapa 4).
"""

from __future__ import annotations

import asyncio
import math
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from contratos import ble, crudo, muestra, sintetico
from contratos import mensajes_pb2 as pb
from contratos.muestra import Equipo
from host.crudo import leer
from host.fuente import CONTROL, ESTADO, STREAM, ZANCADAS, AlCortarse, AlRecibir, Fuente

PERIODO_ESTADO_US = 1_000_000  # el canal de estado va cada 1-2 s (ADR-043 rev)
ARRANQUE_US = 5_000_000  # cuánto hace que se prendió la cintura cuando se conecta el host
PASO_US = 100_000  # cuánto avanza el tiempo por vuelta al reproducir lo más rápido posible
PLANTILLAS = {Equipo.PLANTILLA_IZQUIERDA: "left", Equipo.PLANTILLA_DERECHA: "right"}


@dataclass(frozen=True)
class Grabacion:
    """Una marcha para reproducir, en la misma forma que da el generador sintético."""

    nombre: str
    sesion: sintetico.Sesion

    @classmethod
    def sintetica(cls, parametros: sintetico.Parametros) -> Grabacion:
        return cls(f"sintética de {parametros.duracion_s:g} s", sintetico.generar(parametros))

    @classmethod
    def de_marcha(cls, duracion_s: float, perdidas: float = 0.0, sin_cruce: str | None = None) -> Grabacion:
        """Una marcha sintética simétrica o, con sin_cruce ("left" o "right"), con un pie que nunca
        pasa la carga al antepié: lo que SPEC-01 marca como no_crossover."""
        normal = sintetico.Pie()
        alterado = sintetico.Pie(no_crossover=True, pico_punta=900.0, escala_movimiento=0.7)
        return cls.sintetica(sintetico.Parametros(
            duracion_s=duracion_s, fraccion_perdidas=perdidas,
            izquierdo=alterado if sin_cruce == "left" else normal,
            derecho=alterado if sin_cruce == "right" else normal))

    @classmethod
    def de_tramos(cls, carpeta: Path) -> Grabacion:
        """Una sesión grabada: la carpeta {session_id} con los tramos de cada equipo.

        El crudo no trae los eventos ni la calibración, que viven en la base. Para reproducirlo como
        una sesión completa se rehacen acá, sólo de forma aproximada: el cero y la carga de cada FSR
        salen de los percentiles de la señal, y los pasos, de las definiciones de SPEC-01 sin la
        confirmación del IMU.
        """
        muestras: dict[Equipo, np.ndarray] = {}
        for equipo, rol in crudo.ROLES.items():
            archivos = sorted((carpeta / rol / crudo.MUESTRAS).glob("*.parquet"))
            if archivos:
                filas = np.concatenate([leer(a) for a in archivos])
                muestras[equipo] = filas[np.argsort(filas["seq"], kind="stable")]
        if set(muestras) != set(crudo.ROLES):
            raise FileNotFoundError(f"en {carpeta} no están los tramos de los tres equipos")
        eventos, calibracion = [], {}
        for equipo, pie in PLANTILLAS.items():
            fsr = {c: muestras[equipo][c].astype(float) for c in ("fsr1", "fsr2")}
            cero = {c: float(np.percentile(v, 5)) for c, v in fsr.items()}
            carga = {c: float(np.percentile(v, 75)) for c, v in fsr.items()}
            base, rango = sum(cero.values()), sum(carga.values()) - sum(cero.values())
            calibracion[pie] = {"cero": cero, "carga": carga}
            eventos += sintetico.detectar_eventos(fsr["fsr1"], np.maximum(fsr["fsr2"], 1.0),
                                                  muestras[equipo]["t_device"], base + 0.15 * rango,
                                                  base + 0.10 * rango, pie)
        eventos.sort(key=lambda e: e.t_device)
        return cls(f"grabación {carpeta.name[:8]}",
                   sintetico.Sesion(sintetico.Parametros(), muestras, eventos, calibracion, []))


class CinturaSimulada(Fuente):
    simulada = True

    def __init__(self, grabacion: Grabacion, velocidad: float | None = 1.0, deriva_ppm: float = 0.0) -> None:
        """velocidad: veces el tiempo real; None = lo más rápido posible. deriva_ppm: la que tiene que
        encontrar la recta de hora (utc = t_device * (1 + deriva))."""
        self.nombre = grabacion.nombre
        self.terminada = asyncio.Event()  # se mandó la última muestra
        self._grabacion, self._velocidad, self._deriva = grabacion, velocidad, deriva_ppm * 1e-6
        self._utc0 = time.time_ns() // 1000
        self._p0 = time.perf_counter()
        self._t = ARRANQUE_US
        self._tarea: asyncio.Task | None = None
        self._estado = "IDLE"
        self._poses: set[int] = set()
        self._numero = {STREAM: 0, ZANCADAS: 0, ESTADO: 0, CONTROL: 0}
        self._armador = ble.Armador()
        self._azar = np.random.default_rng(1)
        self._encendido = {equipo: 0 for equipo in crudo.ROLES}  # t_device del último arranque
        self._enlazadas = set(PLANTILLAS)
        self._seq_base = {equipo: 0 for equipo in crudo.ROLES}
        self._proximo_reporte = ARRANQUE_US
        # Lo que se está transmitiendo: muestras y eventos corridos a la cuenta actual, y por dónde va.
        self._filas = np.empty(0, muestra.DTYPE)
        self._eventos: list[pb.MensajeZancadas] = []
        self._i = self._e = 0

    # --- Fuente -----------------------------------------------------------------------------------

    async def abrir(self, al_recibir: AlRecibir, al_cortarse: AlCortarse) -> None:
        self._al_recibir, self._al_cortarse = al_recibir, al_cortarse
        self._utc0, self._p0 = time.time_ns() // 1000, time.perf_counter()
        self._tarea = asyncio.create_task(self._vivir())

    async def cerrar(self) -> None:
        if self._tarea:
            self._tarea.cancel()
            self._tarea = None

    async def escribir(self, paquete: bytes) -> None:
        if self._tarea is None:
            raise ConnectionError("la cintura no está conectada")
        mensaje = self._armador.agregar(paquete)
        if mensaje is not None:
            comando = pb.Comando.FromString(mensaje)
            respuesta = self._atender(comando)
            respuesta.id = comando.id
            self._avisar(CONTROL, respuesta.SerializeToString())

    def ahora_us(self) -> int:
        return self._utc0 + round((self._cuenta() - ARRANQUE_US) * (1.0 + self._deriva))

    # --- el tiempo --------------------------------------------------------------------------------

    def _cuenta(self) -> int:
        """t_device: los µs desde que se prendió la cintura."""
        if self._velocidad is None:
            return self._t
        return ARRANQUE_US + round((time.perf_counter() - self._p0) * 1e6 * self._velocidad)

    async def _vivir(self) -> None:
        while True:
            self._emitir(self._cuenta())
            if self._velocidad is None and self._estado == "RUNNING" and not self.terminada.is_set():
                self._t += PASO_US
                await asyncio.sleep(0)
            else:
                self._t += 20_000
                await asyncio.sleep(0.02)

    def _emitir(self, t: int) -> None:
        """Todo lo que tendría que haber salido hasta `t`."""
        if t >= self._proximo_reporte:
            self._proximo_reporte = t + PERIODO_ESTADO_US
            self._reportar(t)
        if self._estado != "RUNNING":
            return
        paso = ble.MUESTRAS_POR_NOTIFICACION
        while self._i < len(self._filas):
            grupo = self._filas[self._i : self._i + paso]
            if int(grupo["t_device"][-1]) > t:
                break
            self._avisar(STREAM, grupo.tobytes())
            self._i += paso
        while self._e < len(self._eventos) and self._eventos[self._e].evento.t_device <= t:
            self._avisar(ZANCADAS, self._eventos[self._e].SerializeToString())
            self._e += 1
        if self._i >= len(self._filas) and self._e >= len(self._eventos):
            self.terminada.set()

    def _avisar(self, canal: str, mensaje: bytes) -> None:
        self._numero[canal] += 1
        for paquete in ble.fragmentar(mensaje, self._numero[canal]):
            self._al_recibir(canal, paquete)

    def _reportar(self, t: int) -> None:
        for equipo in crudo.ROLES:
            if equipo in PLANTILLAS and equipo not in self._enlazadas:
                continue
            uptime = (t - self._encendido[equipo]) / 1e6
            self._avisar(ESTADO, pb.MensajeEstado(reporte=pb.ReporteEstado(
                equipo=int(equipo), t_device=t,
                bateria_mv=round(4080 - 15 * int(equipo) - uptime / 60),
                temperatura_imu_c=24.0 + int(equipo) + 6.0 * (1.0 - math.exp(-uptime / 240)),
                uptime_s=int(uptime),
                paquetes_perdidos=self._perdidas(equipo),
                error_sync_us=float(self._azar.normal(180, 30)) if equipo in PLANTILLAS else 0.0,
            )).SerializeToString())

    def _perdidas(self, equipo: Equipo) -> int:
        """Las que faltan en lo que ya se mandó de la sesión, por el seq."""
        mandadas = self._filas[: self._i]
        seq = mandadas["seq"][mandadas["device_id"] == equipo]
        return int(seq[-1]) - int(seq[0]) + 1 - len(seq) if len(seq) else 0

    # --- los comandos de SPEC-11 ------------------------------------------------------------------

    def _atender(self, comando: pb.Comando) -> pb.Respuesta:
        cuerpo = comando.WhichOneof("cuerpo")
        bien = pb.Respuesta(resultado=pb.RESULTADO_OK)

        def error(resultado: int, detalle: str) -> pb.Respuesta:
            return pb.Respuesta(resultado=resultado, detalle=detalle)

        if cuerpo == "pedido_hora":
            return pb.Respuesta(resultado=pb.RESULTADO_OK, hora=pb.RespuestaHora(t_device=self._cuenta()))
        if cuerpo == "pedir_info":
            return pb.Respuesta(resultado=pb.RESULTADO_OK, info=self._info())
        if cuerpo == "cerrar":
            if self._estado != "RUNNING":
                return error(pb.RESULTADO_ERROR_ESTADO, "no hay ninguna sesión en curso")
            self._estado = "IDLE"
            return bien
        if self._estado == "RUNNING":
            return error(pb.RESULTADO_ERROR_ESTADO, "hay una sesión en curso")
        if cuerpo == "borrar_buffers_crudo":
            return bien
        if cuerpo == "provision":
            self._estado, self._poses = "PROVISIONED", set()
            return bien
        if self._estado == "IDLE":
            return error(pb.RESULTADO_ERROR_ESTADO, "falta preparar el equipo (provision)")
        if self._enlazadas != set(PLANTILLAS):
            return error(pb.RESULTADO_ERROR_PLANTILLA, "falta una plantilla")
        if cuerpo == "calibrar":
            self._poses.add(comando.calibrar.pose)
            cual = "cero" if comando.calibrar.pose == pb.POSE_SENTADO_PIES_EN_EL_AIRE else "carga"
            medido = self._grabacion.sesion.calibracion
            return pb.Respuesta(resultado=pb.RESULTADO_OK, calibracion=pb.ResultadoCalibracion(
                pose=comando.calibrar.pose,
                equipos=[pb.ResultadoPoseEquipo(equipo=int(e), fsr_promedio=[medido[p][cual]["fsr1"], medido[p][cual]["fsr2"]])
                         for e, p in PLANTILLAS.items()]))
        if cuerpo == "fijar_umbrales":
            if len(self._poses) < 2:
                return error(pb.RESULTADO_ERROR_ESTADO, "falta una de las dos poses")
            self._estado = "CALIBRATED"
            return bien
        if cuerpo == "armar":
            if self._estado != "CALIBRATED":
                return error(pb.RESULTADO_ERROR_ESTADO, "falta calibrar")
            if comando.armar.modo == pb.MODO_EDGE:
                return error(pb.RESULTADO_ERROR_SIN_MODELO, "no hay ningún modelo en la flash")
            self._armar()
            return bien
        return error(pb.RESULTADO_ERROR_PARAMETRO, f"comando desconocido: {cuerpo}")

    def _armar(self) -> None:
        """Corre la grabación a la cuenta actual. El seq sigue desde donde quedó en la sesión anterior."""
        sesion = self._grabacion.sesion
        filas = sintetico.intercaladas(sesion)
        corrimiento = self._cuenta() + 10_000 - int(filas["t_device"][0])
        filas["t_device"] = filas["t_device"].astype(np.int64) + corrimiento
        for equipo, base in self._seq_base.items():
            propias = filas["device_id"] == equipo
            filas["seq"][propias] += base
            self._seq_base[equipo] = int(filas["seq"][propias].max()) + 1
        self._filas, self._i = filas, 0
        self._eventos, self._e = sintetico.eventos_proto(sesion), 0
        for m in self._eventos:
            m.evento.t_device += corrimiento
        self.terminada.clear()
        self._estado = "RUNNING"

    def _info(self) -> pb.InfoEquipos:
        return pb.InfoEquipos(equipos=[
            pb.InfoEquipo(equipo=int(e), hw_uid=f"SIMULADO-{rol}", firmware_version="simulada", hw_revision="simulada",
                          enlazado=e not in PLANTILLAS or e in self._enlazadas)
            for e, rol in crudo.ROLES.items()])

    # --- los cortes de ADR-049 --------------------------------------------------------------------

    def simular(self, corte: str) -> None:
        """Provoca un corte: link_lost, insole_lost o reboot (el de una plantilla)."""
        self._estado = "IDLE"
        if corte == "link_lost":
            if self._tarea:
                self._tarea.cancel()
                self._tarea = None
            self._al_cortarse()
        elif corte == "insole_lost":
            self._enlazadas.discard(Equipo.PLANTILLA_DERECHA)
            self._avisar(ESTADO, pb.MensajeEstado(info=self._info()).SerializeToString())
        elif corte == "reboot":
            self._encendido[Equipo.PLANTILLA_DERECHA] = self._cuenta()
            self._reportar(self._cuenta())
        else:
            raise ValueError(f"corte desconocido: {corte}")
