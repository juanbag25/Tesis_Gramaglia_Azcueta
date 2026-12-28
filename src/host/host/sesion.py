"""La sesión: las 9 fases que orquesta la interfaz (ADR-043 rev; Vista 4 §4.1).

Es el esqueleto de la etapa 2 del plan: conexión, configuración, preparación con la lista de modelos
vacía (ADR-057), las dos poses (ADR-062), sesión y cierre con su motivo (ADR-049). Entran en la etapa 4
el gate térmico —hoy la fase 4 sólo muestra las temperaturas (CP-25)—, el indicador de quietud, el
registro de la sincronización (ADR-061) y continues_session_id.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Iterator, Sequence
from enum import IntEnum
from typing import Any, Protocol
from uuid import UUID, uuid4

import numpy as np

from contratos import catalogo, crudo
from contratos import mensajes_pb2 as pb
from contratos.hora import a_fecha
from contratos.muestra import Equipo
from host.base import Base
from host.cintura import Cintura, ComandoRechazado
from host.cola import Cola, Despachador, Operacion, SesionAbierta
from host.config import VERSION, Config
from host.fuente import Fuente
from host.hora import Reloj
from host.ingesta import EquipoRegistrado, Ingesta

log = logging.getLogger(__name__)

FEATURE_SET_VERSION = 1  # el set de 2 FSR; también versiona los parámetros del detector de pasos (SPEC-01)
MODOS = {"exploratory": pb.MODO_EXPLORATORIA, "operational": pb.MODO_OPERATIVA, "edge": pb.MODO_EDGE}
POSES = {"sentado": pb.POSE_SENTADO_PIES_EN_EL_AIRE, "parado": pb.POSE_PARADO}
PLANTILLAS = {"left": "insole_left", "right": "insole_right"}
PORCENTAJE_ON, PORCENTAJE_OFF = 0.15, 0.10  # ADR-062; se ajustan en el piloto

TRAMO_S = 300.0  # un archivo de crudo cada 5 min (ADR-055)
PERIODO_VOLCADO_US = 2_000_000  # cada cuánto pasan a la cola las filas juntadas
PERIODO_HORA_US = 10_000_000  # intercambio de hora (ADR-056)
INTERCAMBIOS_AL_INICIAR = 5


class Fase(IntEnum):
    ENCENDIDO = 0  # todavía no hay ningún equipo conectado
    CONEXION = 1
    CONFIGURACION = 2
    PREPARACION = 3
    ESTABILIZACION = 4
    CALIBRACION = 5
    VERIFICACION = 6
    SESION = 7
    CIERRE = 8


class FueraDeLugar(Exception):
    """Lo que se pidió no corresponde ahora. El mensaje dice por qué, para mostrarlo en pantalla."""


class Oyente(Protocol):
    """Quien muestra lo que pasa: el panel."""

    def cambio(self) -> None: ...
    def muestras(self, arreglo: np.ndarray) -> None: ...
    def evento(self, fila: dict[str, Any]) -> None: ...


class Nadie:
    def cambio(self) -> None: ...
    def muestras(self, arreglo: np.ndarray) -> None: ...
    def evento(self, fila: dict[str, Any]) -> None: ...


def calibrar_pie(cero: Sequence[float], carga: Sequence[float]) -> dict[str, Any]:
    """El cero y la carga de pie de cada FSR, y los umbrales sobre F_total (ADR-062, punto 2)."""
    total_cero, total_carga = sum(cero), sum(carga)
    rango = total_carga - total_cero
    if rango <= 0:
        raise FueraDeLugar("parado, los FSR no marcan más que con el pie en el aire: revisar la plantilla y repetir")
    return {
        "cero": {**{f"fsr{i}": v for i, v in enumerate(cero, 1)}, "total": total_cero},
        "carga": {**{f"fsr{i}": v for i, v in enumerate(carga, 1)}, "total": total_carga},
        "f_on": round(total_cero + PORCENTAJE_ON * rango),
        "f_off": round(total_cero + PORCENTAJE_OFF * rango),
        "porcentaje_on": PORCENTAJE_ON,
        "porcentaje_off": PORCENTAJE_OFF,
    }


class Orquestador:
    """Un host: la cola, la base y, de a uno, el equipo conectado y su sesión.

    Es también el Receptor de la cintura: lo que llega durante la sesión pasa a la ingesta, y si
    algo se corta la cierra con su motivo.
    """

    def __init__(self, config: Config, oyente: Oyente | None = None, tramo_s: float = TRAMO_S) -> None:
        self.config, self.oyente, self._tramo_s = config, oyente or Nadie(), tramo_s
        self.cola = Cola(config.datos / "cola.sqlite")
        self.despachador = Despachador(self.cola, self._cambio)
        self.base: Base | None = None
        self.sin_base = ""  # por qué no se pudo entrar
        self.cintura: Cintura | None = None
        self.fase = Fase.ENCENDIDO
        self.paciente: dict[str, Any] | None = None
        self.modo, self.entorno = "exploratory", "lab"
        self.calibracion: dict[str, Any] | None = None
        self.ultima: dict[str, Any] | None = None  # resumen de la última sesión cerrada
        self.sucias = 0  # las que se cerraron al arrancar

        self._registrados: dict[str, EquipoRegistrado] = {}  # por hw_uid
        self._info: dict[str, pb.InfoEquipo] = {}
        self._reportes: dict[str, pb.ReporteEstado] = {}
        self._poses: dict[str, dict[str, list[float]]] = {}
        self._ingesta: Ingesta | None = None
        self._ocupado = False
        self._en_equipo: str | None = None  # el paciente de los datos que tiene el equipo
        self._ultimo_volcado = self._ultima_hora = 0
        self._tareas: set[asyncio.Task] = set()

    # --- el programa ------------------------------------------------------------------------------

    async def arrancar(self) -> None:
        """Cierra lo que quedó sin cerrar y empieza a vaciar la cola."""
        for s in self.cola.abiertas():
            # Sólo las que abrió este host: en la base puede haber otra sesión en curso, abierta
            # desde otra computadora (ADR-049: la cierra «el host en su próximo arranque»).
            log.warning("la sesión %s había quedado sin cerrar", s.id)
            self.cola.agregar([_cierre(s.id, s.ultimo_us, "unclean", s.recta)], cerrada=s.id)
            self.sucias += 1
        self._lanzar(self.despachador.correr())
        if self.config.usuario and self.config.clave:
            with contextlib.suppress(ConnectionError, PermissionError):  # queda en sin_base y se reintenta
                await self.entrar()

    async def entrar(self, usuario: str = "", clave: str = "") -> None:
        """Con el usuario de la configuración o con el que se escriba en el panel."""
        try:
            self.base = await Base.entrar(self.config, usuario or self.config.usuario, clave or self.config.clave)
            self.sin_base = ""
            self.despachador.conectar(self.base.aplicar)
        except (ConnectionError, PermissionError) as e:
            self.sin_base = str(e)
            raise
        finally:
            self._cambio()

    async def apagar(self) -> None:
        if self.cintura:
            if self._ingesta:
                with contextlib.suppress(TimeoutError, ConnectionError, ComandoRechazado):
                    await self.cintura.pedir(espera_s=2.0, cerrar=pb.Cerrar())
                self._cortar("unclean")  # nadie la cerró: se apagó el programa
            await self.cintura.desconectar()
        if self.base:
            await self.despachador.vaciar(5.0)  # lo que no llegue queda para el próximo arranque
            await self.base.salir()
        for tarea in list(self._tareas):
            tarea.cancel()
        await asyncio.gather(*self._tareas, return_exceptions=True)
        self.cola.cerrar()

    # --- las fases, una por operación ---------------------------------------------------------------

    async def conectar(self, fuente: Fuente) -> None:
        """Fase 1: qué placas hay y qué fila de `devices` es cada una."""
        with self._operacion(Fase.ENCENDIDO):
            if self.base is None:
                raise FueraDeLugar("primero hay que entrar a la base")
            if fuente.simulada and not self.base.es_local:
                raise FueraDeLugar("una reproducción sólo se guarda en la base local: en la otra van sesiones reales")
            self._pasar_a(Fase.CONEXION)
            self._info, self._reportes, self._en_equipo = {}, {}, None
            cintura = Cintura(fuente, self)
            try:
                await cintura.conectar()
                self._anotar_info((await cintura.pedir(pedir_info=pb.PedirInfo())).info)
                await self._registrar_equipos()
            except BaseException:
                await cintura.desconectar()
                self._pasar_a(Fase.ENCENDIDO)
                raise
            self.cintura = cintura
            self._pasar_a(Fase.CONFIGURACION)

    async def desconectar(self) -> None:
        with self._operacion(Fase.CONFIGURACION, Fase.CALIBRACION, Fase.VERIFICACION):
            await self.cintura.desconectar()
            self.cintura = None
            self._pasar_a(Fase.ENCENDIDO)

    async def preparar(self, paciente_id: str, modo: str, entorno: str = "lab") -> None:
        """Fases 2 y 3: de quién es la sesión y qué necesita el equipo. Las capturas no llevan modelo
        (ADR-057), así que lo que baja es sólo el set activo."""
        with self._operacion(Fase.CONFIGURACION, Fase.CALIBRACION, Fase.VERIFICACION):
            paciente = next((p for p in await self.base.pacientes() if p["id"] == paciente_id), None)
            if paciente is None or modo not in MODOS:
                raise FueraDeLugar("falta elegir el paciente o el modo")
            self._pasar_a(Fase.PREPARACION)
            try:
                if self._en_equipo != paciente_id:
                    await self.cintura.pedir(borrar_buffers_crudo=pb.BorrarBuffersCrudo())
                activo = catalogo.cargar().set_activo(FEATURE_SET_VERSION)
                await self.cintura.pedir(provision=pb.Provision(
                    set_activo=pb.SetActivo(feature_set_version=activo.feature_set_version, ids=activo.ids)))
            except BaseException:
                self._pasar_a(Fase.CONFIGURACION)
                raise
            self.paciente, self.modo, self.entorno = paciente, modo, entorno
            self._en_equipo = paciente_id
            self._poses, self.calibracion = {}, None
            self._pasar_a(Fase.CALIBRACION)

    async def calibrar(self, pose: str) -> None:
        """Fase 5: una pose. Con las dos, calcula los umbrales de cada pie y se los manda (ADR-062)."""
        with self._operacion(Fase.CALIBRACION, Fase.VERIFICACION):
            respuesta = await self.cintura.pedir(espera_s=20.0, calibrar=pb.Calibrar(pose=POSES[pose]))
            self._poses[pose] = {crudo.ROLES[Equipo(e.equipo)]: list(e.fsr_promedio)
                                 for e in respuesta.calibracion.equipos}
            if len(self._poses) < len(POSES):
                return
            calibracion = {pie: calibrar_pie(self._poses["sentado"][rol], self._poses["parado"][rol])
                           for pie, rol in PLANTILLAS.items()}
            izquierdo, derecho = (pb.UmbralesPie(f_on=calibracion[p]["f_on"], f_off=calibracion[p]["f_off"])
                                  for p in PLANTILLAS)
            await self.cintura.pedir(fijar_umbrales=pb.FijarUmbrales(izquierdo=izquierdo, derecho=derecho))
            self.calibracion = calibracion
            self._pasar_a(Fase.VERIFICACION)

    def verificacion(self) -> list[dict[str, Any]]:
        """Fase 6: lo que tiene que estar para poder arrancar."""
        def plantilla(rol: str) -> bool:
            return rol in self._info and self._info[rol].enlazado

        return [
            {"que": "Plantilla izquierda conectada", "bien": plantilla("insole_left")},
            {"que": "Plantilla derecha conectada", "bien": plantilla("insole_right")},
            {"que": "Los tres equipos informan su estado", "bien": set(self._reportes) == set(crudo.ROLES.values())},
            {"que": "Calibración de las dos poses", "bien": self.calibracion is not None},
        ]

    async def iniciar(self) -> str:
        """Fase 7. Devuelve el id de la sesión."""
        with self._operacion(Fase.VERIFICACION):
            if fallan := [c["que"] for c in self.verificacion() if not c["bien"]]:
                raise FueraDeLugar(f"no se puede arrancar. Falta: {'; '.join(fallan)}")
            await self._registrar_equipos()
            equipos = {rol: self._registrados[e.hw_uid] for rol, e in self._info.items()}
            fuente, reloj = self.cintura.fuente, Reloj()
            for _ in range(INTERCAMBIOS_AL_INICIAR):
                reloj.agregar(await self.cintura.hora())
            session_id, referencia = str(uuid4()), self.paciente["affected_side"] or "left"  # ADR-063
            inicio = a_fecha(fuente.ahora_us())
            # La ingesta existe desde antes de armar: lo primero que mande la cintura puede llegar
            # antes de que se procese su «OK».
            self._ingesta = ingesta = Ingesta(session_id, self.paciente["id"], inicio, equipos, reloj,
                                              self.config.datos, self._tramo_s)
            try:
                await self.cintura.pedir(armar=pb.Armar(
                    session_id=UUID(session_id).bytes, patient_id=UUID(self.paciente["id"]).bytes,
                    modo=MODOS[self.modo], pie_referencia={"left": pb.PIE_IZQUIERDO, "right": pb.PIE_DERECHO}[referencia]))
            except BaseException:
                self._ingesta = None
                raise
            self.cola.agregar([Operacion("upsert", "sessions", [{
                "id": session_id, "patient_id": self.paciente["id"], "mode": self.modo,
                "feature_set_version": str(FEATURE_SET_VERSION), "environment": self.entorno,
                "device_set": {"left": equipos["insole_left"].id, "right": equipos["insole_right"].id,
                               "waist": equipos["waist"].id},
                "host_type": "laptop", "host_app_version": VERSION,
                "adaptation_enabled": False,  # sin modelo no hay nada que adaptar
                "reference_foot": referencia, "fsr_calibration": self.calibracion, "started_at": inicio.isoformat(),
                "notes": f"Reproducción {fuente.nombre}" if fuente.simulada else None,
            }])], abierta=self._abierta(ingesta))
            self._ultimo_volcado = self._ultima_hora = fuente.ahora_us()
            self._pasar_a(Fase.SESION)
            self.despachador.avisar()
            return session_id

    async def cerrar(self) -> None:
        """Fase 8: el cierre que pide el operador."""
        with self._operacion(Fase.SESION):
            self._pasar_a(Fase.CIERRE)
            try:
                self._ingesta.reloj.agregar(await self.cintura.hora())
                await self.cintura.pedir(cerrar=pb.Cerrar())
            except (TimeoutError, ConnectionError, ComandoRechazado) as e:
                if self._ingesta is None:
                    return  # se cortó en el medio: corte() ya la cerró como link_lost
                log.warning("la cintura no confirmó el cierre: %s", e)
            self._terminar("normal", self.cintura.fuente.ahora_us())

    # --- Receptor: lo que manda la cintura ----------------------------------------------------------

    def muestras(self, arreglo: np.ndarray) -> None:
        if self._ingesta:
            self._ingesta.muestras(arreglo)
        self.oyente.muestras(arreglo)
        self._latido()

    def evento(self, evento: pb.Evento) -> None:
        if self._ingesta:
            self.oyente.evento(self._ingesta.evento(evento))
        self._latido()

    def reporte(self, reporte: pb.ReporteEstado) -> None:
        rol = crudo.ROLES[Equipo(reporte.equipo)]
        anterior, self._reportes[rol] = self._reportes.get(rol), reporte
        if self._ingesta:
            self._ingesta.reporte(reporte)
        if self.fase is Fase.SESION and anterior and reporte.uptime_s < anterior.uptime_s:
            self._cortar("reboot")
        self._latido()
        self._cambio()

    def info(self, info: pb.InfoEquipos) -> None:
        self._anotar_info(info)
        if self.fase is Fase.SESION and not all(self._info[rol].enlazado for rol in PLANTILLAS.values()):
            self._cortar("insole_lost")
        self._cambio()

    def corte(self) -> None:
        if self._ingesta:
            self._cortar("link_lost")
        self.cintura = None
        self._pasar_a(Fase.ENCENDIDO)

    # --- adentro ------------------------------------------------------------------------------------

    def _latido(self) -> None:
        """Lo periódico de la sesión. Lo mueve lo que llega: si no llega nada, no hay nada que hacer."""
        if self.fase is not Fase.SESION:
            return
        ahora = self.cintura.fuente.ahora_us()
        if ahora - self._ultimo_volcado >= PERIODO_VOLCADO_US:
            self._ultimo_volcado = ahora
            self.cola.agregar(self._ingesta.volcar(), abierta=self._abierta(self._ingesta))
            self.despachador.avisar()
        if ahora - self._ultima_hora >= PERIODO_HORA_US:
            self._ultima_hora = ahora
            self._lanzar(self._intercambiar_hora(self.cintura, self._ingesta.reloj))

    @staticmethod
    async def _intercambiar_hora(cintura: Cintura, reloj: Reloj) -> None:
        try:
            reloj.agregar(await cintura.hora())
        except (TimeoutError, ConnectionError, ComandoRechazado) as e:
            log.warning("se perdió un intercambio de hora: %s", e)

    def _cortar(self, motivo: str) -> None:
        """La sesión termina donde terminan los datos (ADR-049)."""
        self._terminar(motivo, self._ingesta.ultimo_us)

    def _terminar(self, motivo: str, fin_us: int) -> None:
        # Todo de un tirón, sin esperar nada: en el medio no puede colarse otro dato ni otro cierre.
        ingesta, self._ingesta = self._ingesta, None
        self._poses, self.calibracion = {}, None  # es por sesión: para la próxima hay que medir de nuevo
        try:
            operaciones = ingesta.terminar()
            recta = ingesta.reloj.recta()
            operaciones.append(_cierre(ingesta.session_id, fin_us, motivo, recta.columnas()))
            self.cola.agregar(operaciones, cerrada=ingesta.session_id)
        finally:
            # Si falló, la sesión sigue anotada como abierta y se cierra en el próximo arranque.
            self._pasar_a(Fase.CONFIGURACION if self.cintura else Fase.ENCENDIDO)
        self.ultima = {**self._resumen(ingesta), "motivo": motivo, "segundos": round((fin_us - _us(ingesta)) / 1e6, 1)}
        self.despachador.avisar()
        self._cambio()

    @staticmethod
    def _abierta(ingesta: Ingesta) -> SesionAbierta:
        return SesionAbierta(ingesta.session_id, ingesta.ultimo_us, ingesta.reloj.recta().columnas())

    def _anotar_info(self, info: pb.InfoEquipos) -> None:
        self._info |= {crudo.ROLES[Equipo(e.equipo)]: e for e in info.equipos}

    async def _registrar_equipos(self) -> None:
        """Anota en `devices` las placas que falten: una plantilla puede enlazarse después de que se
        conectó el host, o volver con otro firmware."""
        faltan = [
            e for rol, e in self._info.items()
            if (e.enlazado or rol == "waist")
            and getattr(self._registrados.get(e.hw_uid), "firmware", None) != e.firmware_version
        ]
        if faltan:
            self._registrados |= await self.base.registrar_equipos(faltan)

    @contextlib.contextmanager
    def _operacion(self, *fases: Fase) -> Iterator[None]:
        """Una por vez, y sólo en las fases en que tiene sentido."""
        if self._ocupado:
            raise FueraDeLugar("todavía no terminó lo anterior")
        if self.fase not in fases:
            raise FueraDeLugar(f"no se puede hacer eso en la fase {int(self.fase)} ({self.fase.name.lower()})")
        self._ocupado = True
        self._cambio()
        try:
            yield
        finally:
            self._ocupado = False
            self._cambio()

    def _pasar_a(self, fase: Fase) -> None:
        self.fase = fase
        self._cambio()

    def _cambio(self) -> None:
        self.oyente.cambio()

    def _lanzar(self, corrutina: Any) -> None:
        tarea = asyncio.create_task(corrutina)
        self._tareas.add(tarea)  # asyncio no guarda las tareas: sin esto se pueden perder
        tarea.add_done_callback(self._tareas.discard)

    # --- lo que muestra el panel --------------------------------------------------------------------

    def _resumen(self, ingesta: Ingesta) -> dict[str, Any]:
        recta = ingesta.reloj.recta()
        return {
            "id": ingesta.session_id,
            "inicio": ingesta.inicio.isoformat(),
            "zancadas": dict(ingesta.zancadas),
            "muestras": {rol: c.llegaron for rol, c in ingesta.conteo.items()},
            "perdidas": {rol: c.perdidas for rol, c in ingesta.conteo.items()},
            "recta": {"deriva_ppm": round(recta.deriva_ppm, 2), "rmse_us": round(recta.rmse_us), "pares": len(ingesta.reloj)},
        }

    def estado(self) -> dict[str, Any]:
        pendientes, apartadas = self.cola.cuenta()
        equipos = {}
        for rol, e in self._info.items():
            r = self._reportes.get(rol)
            equipos[rol] = {"uid": e.hw_uid, "firmware": e.firmware_version, "enlazado": e.enlazado} | ({
                "bateria_mv": r.bateria_mv, "temperatura_c": round(r.temperatura_imu_c, 1), "uptime_s": r.uptime_s,
                "perdidas": r.paquetes_perdidos, "sync_us": round(r.error_sync_us)} if r else {})
        sesion = None
        if self._ingesta and self.fase in (Fase.SESION, Fase.CIERRE):
            ahora = self.cintura.fuente.ahora_us()
            sesion = self._resumen(self._ingesta) | {
                "segundos": round((ahora - _us(self._ingesta)) / 1e6), "problema": self._ingesta.problema}
        return {
            "fase": int(self.fase), "ocupado": self._ocupado,
            "usuario": self.base.usuario if self.base else None,
            "sin_base": self.sin_base, "usuario_configurado": bool(self.config.usuario and self.config.clave),
            "base_local": self.base.es_local if self.base else None,
            "fuente": self.cintura.fuente.nombre if self.cintura else None,
            "simulada": self.cintura.fuente.simulada if self.cintura else None,
            "equipos": equipos,
            "paciente": self.paciente, "modo": self.modo, "entorno": self.entorno,
            "poses": list(self._poses), "calibracion": self.calibracion, "verificacion": self.verificacion(),
            "sesion": sesion, "ultima": self.ultima, "sucias": self.sucias,
            "cola": {"pendientes": pendientes, "apartadas": apartadas, "problema": self.despachador.problema,
                     "errores": self.cola.errores() if apartadas else []},
        }


def _us(ingesta: Ingesta) -> int:
    return round(ingesta.inicio.timestamp() * 1e6)


def _cierre(session_id: str, fin_us: int, motivo: str, recta: dict[str, Any]) -> Operacion:
    return Operacion("actualizar", "sessions", {"id": session_id, "valores": {
        "ended_at": a_fecha(fin_us).isoformat(), "end_reason": motivo, **recta}})
