"""Lo que llega durante una sesión, convertido en filas y en tramos (ADR-046, ADR-055, ADR-056).

No habla con la base: arma operaciones para la cola. Las filas se identifican con los números que puso
el equipo (stride_seq), y lo que se conoce por partes se escribe por partes: la zancada se guarda con
su IC y su final llega con el IC siguiente.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from contratos import crudo
from contratos import mensajes_pb2 as pb
from contratos.hora import a_fecha
from contratos.muestra import Equipo
from host.cola import Operacion
from host.crudo import EscritorCrudo, Tramo
from host.hora import Reloj

PIES = {pb.PIE_IZQUIERDO: "left", pb.PIE_DERECHO: "right"}
TIPOS_EVENTO = {pb.EVENTO_IC: "IC", pb.EVENTO_TO: "TO", pb.EVENTO_MS: "MS"}
BANDERAS = {pb.BANDERA_BAJA_CONFIANZA: "baja_confianza", pb.BANDERA_NO_CROSSOVER: "no_crossover"}
PLANTILLA = {"left": "insole_left", "right": "insole_right"}


log = logging.getLogger(__name__)


@dataclass(frozen=True)
class EquipoRegistrado:
    id: str  # devices.id
    firmware: str


@dataclass
class Conteo:
    """Las muestras que llegaron de un equipo y, por el seq, las que faltan."""

    llegaron: int = 0
    primera: int = 0
    ultima: int = 0

    def sumar(self, seq: np.ndarray) -> None:
        if not self.llegaron:
            self.primera = int(seq[0])
        self.llegaron += len(seq)
        self.ultima = max(self.ultima, int(seq.max()))

    @property
    def perdidas(self) -> int:
        return max(0, self.ultima - self.primera + 1 - self.llegaron) if self.llegaron else 0


def _numero(x: float, decimales: int) -> float | None:
    """NaN e infinito no existen en JSON: a la base van como null."""
    return round(x, decimales) if math.isfinite(x) else None


class Ingesta:
    def __init__(self, session_id: str, patient_id: str, inicio: datetime, equipos: Mapping[str, EquipoRegistrado],
                 reloj: Reloj, carpeta: Path, duracion_tramo_s: float) -> None:
        self.session_id, self.patient_id, self.inicio = session_id, patient_id, inicio
        self.reloj = reloj
        self.ultimo_t = 0  # t_device del último dato que llegó
        self.problema = ""  # por qué no se está guardando el crudo
        self.conteo = {rol: Conteo() for rol in equipos}
        self.zancadas = {"left": 0, "right": 0}

        self._equipos = equipos
        self._carpeta = carpeta
        self._clave = {"session_id": session_id, "patient_id": patient_id, "session_started_at": inicio.isoformat()}
        self._escritores = {
            rol: EscritorCrudo(carpeta, patient_id, session_id, rol, e.firmware, round(duracion_tramo_s * 1e6))
            for rol, e in equipos.items()
        }
        # Lo juntado desde el último volcado, por clave: dentro de un mismo upsert no puede haber dos
        # filas iguales.
        self._abiertas: dict[tuple, dict] = {}
        self._cerradas: dict[tuple, dict] = {}
        self._eventos: dict[tuple, dict] = {}
        self._estados: dict[tuple, dict] = {}
        self._tramos: list[Tramo] = []
        # Cuándo empezó cada zancada y con qué marcas. La hora se traduce una sola vez: la recta se
        # va ajustando, y el IC, el inicio de su zancada y el final de la anterior son el mismo instante.
        self._inicios: dict[tuple[str, int], tuple[str, list[str]]] = {}

    # --- lo que llega -----------------------------------------------------------------------------

    def muestras(self, arreglo: np.ndarray) -> None:
        for codigo in np.unique(arreglo["device_id"]):
            rol = crudo.ROLES[Equipo(int(codigo))]
            propias = arreglo[arreglo["device_id"] == codigo]
            self.conteo[rol].sumar(propias["seq"])
            self._guardar(lambda: self._escritores[rol].agregar(propias))
        self.ultimo_t = max(self.ultimo_t, int(arreglo["t_device"].max()))

    def _guardar(self, escribir: Callable[[], Tramo | None]) -> None:
        """Un disco que falla con un equipo no frena a los otros dos ni al cierre de la sesión."""
        try:
            if tramo := escribir():
                self._tramos.append(tramo)
                self.problema = ""
        except OSError as e:
            if not self.problema:
                log.error("no se puede escribir el crudo: %s", e)
            self.problema = f"no se puede escribir el crudo: {e}"

    def evento(self, e: pb.Evento) -> dict[str, Any]:
        """Anota el evento y su zancada; devuelve la fila del evento."""
        pie, tipo, numero = PIES[e.pie], TIPOS_EVENTO[e.tipo], e.stride_seq
        hora = self.reloj.recta().a_fecha(e.t_device).isoformat()
        banderas = [texto for bit, texto in BANDERAS.items() if e.banderas & bit]
        if tipo == "IC":
            self._abrir(pie, numero, hora, banderas)
            if (pie, numero - 1) in self._inicios:
                # El IC que abre una zancada cierra la anterior. Si en el medio se perdió alguna, el
                # final de la anterior no se conoce y queda sin poner.
                self._abiertas.pop((pie, numero - 1), None)
                self._cerradas[pie, numero - 1] = {**self._zancada(pie, numero - 1), "ended_at": hora}
        elif (pie, numero) not in self._inicios:
            # No llegó el IC que abría esta zancada. No se descarta: queda con la hora del primer
            # evento que se conoce y marcada, para que no entre al baseline (SPEC-02, ADR-064).
            self._abrir(pie, numero, hora, ["baja_confianza"])
        fila = {
            **self._clave, "foot": pie, "stride_seq": numero, "type": tipo, "time": hora, "t_device": e.t_device,
            "confidence": _numero(e.confianza, 4), "flags": banderas,
        }
        self._eventos[pie, numero, tipo] = fila
        self.ultimo_t = max(self.ultimo_t, e.t_device)
        return fila

    def _abrir(self, pie: str, numero: int, hora: str, banderas: list[str]) -> None:
        self.zancadas[pie] += (pie, numero) not in self._inicios
        self._inicios[pie, numero] = hora, banderas
        self._abiertas[pie, numero] = self._zancada(pie, numero)

    def _zancada(self, pie: str, numero: int) -> dict[str, Any]:
        hora, banderas = self._inicios[pie, numero]
        return {**self._clave, "foot": pie, "stride_seq": numero, "device_id": self._equipos[PLANTILLA[pie]].id,
                "started_at": hora, "flags": banderas}

    def reporte(self, r: pb.ReporteEstado) -> None:
        rol = crudo.ROLES[Equipo(r.equipo)]
        self._estados[rol, r.t_device] = {
            **self._clave, "device_role": rol, "t_device": r.t_device,
            "time": self.reloj.recta().a_fecha(r.t_device).isoformat(),
            "battery_mv": r.bateria_mv, "imu_temp_c": _numero(r.temperatura_imu_c, 2), "uptime_s": r.uptime_s,
            "packets_lost": r.paquetes_perdidos, "sync_error_us": _numero(r.error_sync_us, 1),
        }
        self.ultimo_t = max(self.ultimo_t, r.t_device)

    # --- lo que sale ------------------------------------------------------------------------------

    @property
    def ultimo_us(self) -> int:
        """La hora del último dato, o la del inicio si todavía no llegó ninguno."""
        return self.reloj.recta().a_utc_us(self.ultimo_t) if self.ultimo_t else round(self.inicio.timestamp() * 1e6)

    def volcar(self) -> list[Operacion]:
        """Lo juntado desde la última vez, en el orden que piden las FK: la zancada antes que sus eventos."""
        operaciones = []
        # Las abiertas van sin la columna ended_at, no con un null: reenviar un lote viejo no puede
        # borrar el final que ya se escribió.
        for tabla, filas in (("strides", self._abiertas), ("strides", self._cerradas),
                             ("gait_events", self._eventos), ("device_status", self._estados)):
            if filas:
                operaciones.append(Operacion("upsert", tabla, list(filas.values())))
                filas.clear()
        for tramo in self._tramos:
            operaciones += self._registrar(tramo)
        self._tramos.clear()
        return operaciones

    def terminar(self) -> list[Operacion]:
        """Cierra el tramo en curso de cada equipo y vuelca lo último."""
        for escritor in self._escritores.values():
            self._guardar(escritor.cerrar)
        return self.volcar()

    def _registrar(self, tramo: Tramo) -> list[Operacion]:
        recta = self.reloj.recta()
        fila = {
            "session_id": self.session_id, "device_id": self._equipos[tramo.equipo].id, "kind": crudo.MUESTRAS,
            "chunk_index": tramo.numero, "storage_url": tramo.ruta, "format": "parquet",
            "start_time": a_fecha(recta.a_utc_us(tramo.t_inicio)).isoformat(),
            "end_time": a_fecha(recta.a_utc_us(tramo.t_fin)).isoformat(),
            "n_samples": tramo.filas, "checksum": tramo.sha256,
        }
        # Primero el archivo: una fila de raw_blobs nunca apunta a algo que no está.
        return [Operacion("subir", tramo.ruta, str(self._carpeta / tramo.ruta)),
                Operacion("upsert", "raw_blobs", [fila])]
