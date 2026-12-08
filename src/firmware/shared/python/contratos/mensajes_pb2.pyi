from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class Equipo(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    EQUIPO_SIN_DEFINIR: _ClassVar[Equipo]
    EQUIPO_PLANTILLA_IZQUIERDA: _ClassVar[Equipo]
    EQUIPO_PLANTILLA_DERECHA: _ClassVar[Equipo]
    EQUIPO_CINTURA: _ClassVar[Equipo]

class Pie(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PIE_SIN_DEFINIR: _ClassVar[Pie]
    PIE_IZQUIERDO: _ClassVar[Pie]
    PIE_DERECHO: _ClassVar[Pie]

class TipoEvento(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TIPO_EVENTO_SIN_DEFINIR: _ClassVar[TipoEvento]
    EVENTO_IC: _ClassVar[TipoEvento]
    EVENTO_TO: _ClassVar[TipoEvento]
    EVENTO_MS: _ClassVar[TipoEvento]

class BanderaEvento(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    BANDERA_EVENTO_NINGUNA: _ClassVar[BanderaEvento]
    BANDERA_BAJA_CONFIANZA: _ClassVar[BanderaEvento]
    BANDERA_NO_CROSSOVER: _ClassVar[BanderaEvento]

class Modo(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    MODO_SIN_DEFINIR: _ClassVar[Modo]
    MODO_EXPLORATORIA: _ClassVar[Modo]
    MODO_OPERATIVA: _ClassVar[Modo]
    MODO_EDGE: _ClassVar[Modo]

class Pose(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    POSE_SIN_DEFINIR: _ClassVar[Pose]
    POSE_SENTADO_PIES_EN_EL_AIRE: _ClassVar[Pose]
    POSE_PARADO: _ClassVar[Pose]

class Resultado(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    RESULTADO_SIN_DEFINIR: _ClassVar[Resultado]
    RESULTADO_OK: _ClassVar[Resultado]
    RESULTADO_ERROR_ESTADO: _ClassVar[Resultado]
    RESULTADO_ERROR_PARAMETRO: _ClassVar[Resultado]
    RESULTADO_ERROR_PLANTILLA: _ClassVar[Resultado]
    RESULTADO_ERROR_MOVIMIENTO: _ClassVar[Resultado]
    RESULTADO_ERROR_PACIENTE: _ClassVar[Resultado]
    RESULTADO_ERROR_SIN_MODELO: _ClassVar[Resultado]
    RESULTADO_ERROR_SET: _ClassVar[Resultado]
    RESULTADO_ERROR_INTERNO: _ClassVar[Resultado]
EQUIPO_SIN_DEFINIR: Equipo
EQUIPO_PLANTILLA_IZQUIERDA: Equipo
EQUIPO_PLANTILLA_DERECHA: Equipo
EQUIPO_CINTURA: Equipo
PIE_SIN_DEFINIR: Pie
PIE_IZQUIERDO: Pie
PIE_DERECHO: Pie
TIPO_EVENTO_SIN_DEFINIR: TipoEvento
EVENTO_IC: TipoEvento
EVENTO_TO: TipoEvento
EVENTO_MS: TipoEvento
BANDERA_EVENTO_NINGUNA: BanderaEvento
BANDERA_BAJA_CONFIANZA: BanderaEvento
BANDERA_NO_CROSSOVER: BanderaEvento
MODO_SIN_DEFINIR: Modo
MODO_EXPLORATORIA: Modo
MODO_OPERATIVA: Modo
MODO_EDGE: Modo
POSE_SIN_DEFINIR: Pose
POSE_SENTADO_PIES_EN_EL_AIRE: Pose
POSE_PARADO: Pose
RESULTADO_SIN_DEFINIR: Resultado
RESULTADO_OK: Resultado
RESULTADO_ERROR_ESTADO: Resultado
RESULTADO_ERROR_PARAMETRO: Resultado
RESULTADO_ERROR_PLANTILLA: Resultado
RESULTADO_ERROR_MOVIMIENTO: Resultado
RESULTADO_ERROR_PACIENTE: Resultado
RESULTADO_ERROR_SIN_MODELO: Resultado
RESULTADO_ERROR_SET: Resultado
RESULTADO_ERROR_INTERNO: Resultado

class Evento(_message.Message):
    __slots__ = ("tipo", "pie", "stride_seq", "t_device", "confianza", "banderas")
    TIPO_FIELD_NUMBER: _ClassVar[int]
    PIE_FIELD_NUMBER: _ClassVar[int]
    STRIDE_SEQ_FIELD_NUMBER: _ClassVar[int]
    T_DEVICE_FIELD_NUMBER: _ClassVar[int]
    CONFIANZA_FIELD_NUMBER: _ClassVar[int]
    BANDERAS_FIELD_NUMBER: _ClassVar[int]
    tipo: TipoEvento
    pie: Pie
    stride_seq: int
    t_device: int
    confianza: float
    banderas: int
    def __init__(self, tipo: _Optional[_Union[TipoEvento, str]] = ..., pie: _Optional[_Union[Pie, str]] = ..., stride_seq: _Optional[int] = ..., t_device: _Optional[int] = ..., confianza: _Optional[float] = ..., banderas: _Optional[int] = ...) -> None: ...

class ReporteEstado(_message.Message):
    __slots__ = ("equipo", "t_device", "bateria_mv", "temperatura_imu_c", "uptime_s", "paquetes_perdidos", "error_sync_us")
    EQUIPO_FIELD_NUMBER: _ClassVar[int]
    T_DEVICE_FIELD_NUMBER: _ClassVar[int]
    BATERIA_MV_FIELD_NUMBER: _ClassVar[int]
    TEMPERATURA_IMU_C_FIELD_NUMBER: _ClassVar[int]
    UPTIME_S_FIELD_NUMBER: _ClassVar[int]
    PAQUETES_PERDIDOS_FIELD_NUMBER: _ClassVar[int]
    ERROR_SYNC_US_FIELD_NUMBER: _ClassVar[int]
    equipo: Equipo
    t_device: int
    bateria_mv: int
    temperatura_imu_c: float
    uptime_s: int
    paquetes_perdidos: int
    error_sync_us: float
    def __init__(self, equipo: _Optional[_Union[Equipo, str]] = ..., t_device: _Optional[int] = ..., bateria_mv: _Optional[int] = ..., temperatura_imu_c: _Optional[float] = ..., uptime_s: _Optional[int] = ..., paquetes_perdidos: _Optional[int] = ..., error_sync_us: _Optional[float] = ...) -> None: ...

class ModeloEnFlash(_message.Message):
    __slots__ = ("tipo", "model_id", "patient_id", "version")
    TIPO_FIELD_NUMBER: _ClassVar[int]
    MODEL_ID_FIELD_NUMBER: _ClassVar[int]
    PATIENT_ID_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    tipo: str
    model_id: bytes
    patient_id: bytes
    version: int
    def __init__(self, tipo: _Optional[str] = ..., model_id: _Optional[bytes] = ..., patient_id: _Optional[bytes] = ..., version: _Optional[int] = ...) -> None: ...

class InfoEquipo(_message.Message):
    __slots__ = ("equipo", "hw_uid", "firmware_version", "hw_revision", "enlazado", "modelos")
    EQUIPO_FIELD_NUMBER: _ClassVar[int]
    HW_UID_FIELD_NUMBER: _ClassVar[int]
    FIRMWARE_VERSION_FIELD_NUMBER: _ClassVar[int]
    HW_REVISION_FIELD_NUMBER: _ClassVar[int]
    ENLAZADO_FIELD_NUMBER: _ClassVar[int]
    MODELOS_FIELD_NUMBER: _ClassVar[int]
    equipo: Equipo
    hw_uid: str
    firmware_version: str
    hw_revision: str
    enlazado: bool
    modelos: _containers.RepeatedCompositeFieldContainer[ModeloEnFlash]
    def __init__(self, equipo: _Optional[_Union[Equipo, str]] = ..., hw_uid: _Optional[str] = ..., firmware_version: _Optional[str] = ..., hw_revision: _Optional[str] = ..., enlazado: _Optional[bool] = ..., modelos: _Optional[_Iterable[_Union[ModeloEnFlash, _Mapping]]] = ...) -> None: ...

class InfoEquipos(_message.Message):
    __slots__ = ("equipos",)
    EQUIPOS_FIELD_NUMBER: _ClassVar[int]
    equipos: _containers.RepeatedCompositeFieldContainer[InfoEquipo]
    def __init__(self, equipos: _Optional[_Iterable[_Union[InfoEquipo, _Mapping]]] = ...) -> None: ...

class IndicadorQuietud(_message.Message):
    __slots__ = ("equipo", "quieto")
    EQUIPO_FIELD_NUMBER: _ClassVar[int]
    QUIETO_FIELD_NUMBER: _ClassVar[int]
    equipo: Equipo
    quieto: bool
    def __init__(self, equipo: _Optional[_Union[Equipo, str]] = ..., quieto: _Optional[bool] = ...) -> None: ...

class Latido(_message.Message):
    __slots__ = ("numero",)
    NUMERO_FIELD_NUMBER: _ClassVar[int]
    numero: int
    def __init__(self, numero: _Optional[int] = ...) -> None: ...

class Beacon(_message.Message):
    __slots__ = ("numero", "t_cintura")
    NUMERO_FIELD_NUMBER: _ClassVar[int]
    T_CINTURA_FIELD_NUMBER: _ClassVar[int]
    numero: int
    t_cintura: int
    def __init__(self, numero: _Optional[int] = ..., t_cintura: _Optional[int] = ...) -> None: ...

class BeaconRecibido(_message.Message):
    __slots__ = ("numero", "t_cintura", "t_local")
    NUMERO_FIELD_NUMBER: _ClassVar[int]
    T_CINTURA_FIELD_NUMBER: _ClassVar[int]
    T_LOCAL_FIELD_NUMBER: _ClassVar[int]
    numero: int
    t_cintura: int
    t_local: int
    def __init__(self, numero: _Optional[int] = ..., t_cintura: _Optional[int] = ..., t_local: _Optional[int] = ...) -> None: ...

class CorreccionReloj(_message.Message):
    __slots__ = ("desde_t_local", "desfase_us", "deriva_ppm")
    DESDE_T_LOCAL_FIELD_NUMBER: _ClassVar[int]
    DESFASE_US_FIELD_NUMBER: _ClassVar[int]
    DERIVA_PPM_FIELD_NUMBER: _ClassVar[int]
    desde_t_local: int
    desfase_us: int
    deriva_ppm: float
    def __init__(self, desde_t_local: _Optional[int] = ..., desfase_us: _Optional[int] = ..., deriva_ppm: _Optional[float] = ...) -> None: ...

class RegistroSync(_message.Message):
    __slots__ = ("equipo", "beacons", "correcciones")
    EQUIPO_FIELD_NUMBER: _ClassVar[int]
    BEACONS_FIELD_NUMBER: _ClassVar[int]
    CORRECCIONES_FIELD_NUMBER: _ClassVar[int]
    equipo: Equipo
    beacons: _containers.RepeatedCompositeFieldContainer[BeaconRecibido]
    correcciones: _containers.RepeatedCompositeFieldContainer[CorreccionReloj]
    def __init__(self, equipo: _Optional[_Union[Equipo, str]] = ..., beacons: _Optional[_Iterable[_Union[BeaconRecibido, _Mapping]]] = ..., correcciones: _Optional[_Iterable[_Union[CorreccionReloj, _Mapping]]] = ...) -> None: ...

class PedirInfo(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class BorrarBuffersCrudo(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class SetActivo(_message.Message):
    __slots__ = ("feature_set_version", "ids")
    FEATURE_SET_VERSION_FIELD_NUMBER: _ClassVar[int]
    IDS_FIELD_NUMBER: _ClassVar[int]
    feature_set_version: int
    ids: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, feature_set_version: _Optional[int] = ..., ids: _Optional[_Iterable[int]] = ...) -> None: ...

class ModeloAProvisionar(_message.Message):
    __slots__ = ("tipo", "model_id", "patient_id", "version", "feature_set_version", "largo", "sha256")
    TIPO_FIELD_NUMBER: _ClassVar[int]
    MODEL_ID_FIELD_NUMBER: _ClassVar[int]
    PATIENT_ID_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    FEATURE_SET_VERSION_FIELD_NUMBER: _ClassVar[int]
    LARGO_FIELD_NUMBER: _ClassVar[int]
    SHA256_FIELD_NUMBER: _ClassVar[int]
    tipo: str
    model_id: bytes
    patient_id: bytes
    version: int
    feature_set_version: int
    largo: int
    sha256: bytes
    def __init__(self, tipo: _Optional[str] = ..., model_id: _Optional[bytes] = ..., patient_id: _Optional[bytes] = ..., version: _Optional[int] = ..., feature_set_version: _Optional[int] = ..., largo: _Optional[int] = ..., sha256: _Optional[bytes] = ...) -> None: ...

class Provision(_message.Message):
    __slots__ = ("modelos", "set_activo", "adaptacion_habilitada")
    MODELOS_FIELD_NUMBER: _ClassVar[int]
    SET_ACTIVO_FIELD_NUMBER: _ClassVar[int]
    ADAPTACION_HABILITADA_FIELD_NUMBER: _ClassVar[int]
    modelos: _containers.RepeatedCompositeFieldContainer[ModeloAProvisionar]
    set_activo: SetActivo
    adaptacion_habilitada: bool
    def __init__(self, modelos: _Optional[_Iterable[_Union[ModeloAProvisionar, _Mapping]]] = ..., set_activo: _Optional[_Union[SetActivo, _Mapping]] = ..., adaptacion_habilitada: _Optional[bool] = ...) -> None: ...

class Calibrar(_message.Message):
    __slots__ = ("pose",)
    POSE_FIELD_NUMBER: _ClassVar[int]
    pose: Pose
    def __init__(self, pose: _Optional[_Union[Pose, str]] = ...) -> None: ...

class UmbralesPie(_message.Message):
    __slots__ = ("f_on", "f_off")
    F_ON_FIELD_NUMBER: _ClassVar[int]
    F_OFF_FIELD_NUMBER: _ClassVar[int]
    f_on: int
    f_off: int
    def __init__(self, f_on: _Optional[int] = ..., f_off: _Optional[int] = ...) -> None: ...

class FijarUmbrales(_message.Message):
    __slots__ = ("izquierdo", "derecho")
    IZQUIERDO_FIELD_NUMBER: _ClassVar[int]
    DERECHO_FIELD_NUMBER: _ClassVar[int]
    izquierdo: UmbralesPie
    derecho: UmbralesPie
    def __init__(self, izquierdo: _Optional[_Union[UmbralesPie, _Mapping]] = ..., derecho: _Optional[_Union[UmbralesPie, _Mapping]] = ...) -> None: ...

class Armar(_message.Message):
    __slots__ = ("session_id", "patient_id", "modo", "pie_referencia")
    SESSION_ID_FIELD_NUMBER: _ClassVar[int]
    PATIENT_ID_FIELD_NUMBER: _ClassVar[int]
    MODO_FIELD_NUMBER: _ClassVar[int]
    PIE_REFERENCIA_FIELD_NUMBER: _ClassVar[int]
    session_id: bytes
    patient_id: bytes
    modo: Modo
    pie_referencia: Pie
    def __init__(self, session_id: _Optional[bytes] = ..., patient_id: _Optional[bytes] = ..., modo: _Optional[_Union[Modo, str]] = ..., pie_referencia: _Optional[_Union[Pie, str]] = ...) -> None: ...

class Cerrar(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class PedidoHora(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class Comando(_message.Message):
    __slots__ = ("id", "pedir_info", "borrar_buffers_crudo", "provision", "calibrar", "fijar_umbrales", "armar", "cerrar", "pedido_hora")
    ID_FIELD_NUMBER: _ClassVar[int]
    PEDIR_INFO_FIELD_NUMBER: _ClassVar[int]
    BORRAR_BUFFERS_CRUDO_FIELD_NUMBER: _ClassVar[int]
    PROVISION_FIELD_NUMBER: _ClassVar[int]
    CALIBRAR_FIELD_NUMBER: _ClassVar[int]
    FIJAR_UMBRALES_FIELD_NUMBER: _ClassVar[int]
    ARMAR_FIELD_NUMBER: _ClassVar[int]
    CERRAR_FIELD_NUMBER: _ClassVar[int]
    PEDIDO_HORA_FIELD_NUMBER: _ClassVar[int]
    id: int
    pedir_info: PedirInfo
    borrar_buffers_crudo: BorrarBuffersCrudo
    provision: Provision
    calibrar: Calibrar
    fijar_umbrales: FijarUmbrales
    armar: Armar
    cerrar: Cerrar
    pedido_hora: PedidoHora
    def __init__(self, id: _Optional[int] = ..., pedir_info: _Optional[_Union[PedirInfo, _Mapping]] = ..., borrar_buffers_crudo: _Optional[_Union[BorrarBuffersCrudo, _Mapping]] = ..., provision: _Optional[_Union[Provision, _Mapping]] = ..., calibrar: _Optional[_Union[Calibrar, _Mapping]] = ..., fijar_umbrales: _Optional[_Union[FijarUmbrales, _Mapping]] = ..., armar: _Optional[_Union[Armar, _Mapping]] = ..., cerrar: _Optional[_Union[Cerrar, _Mapping]] = ..., pedido_hora: _Optional[_Union[PedidoHora, _Mapping]] = ...) -> None: ...

class ResultadoPoseEquipo(_message.Message):
    __slots__ = ("equipo", "fsr_promedio")
    EQUIPO_FIELD_NUMBER: _ClassVar[int]
    FSR_PROMEDIO_FIELD_NUMBER: _ClassVar[int]
    equipo: Equipo
    fsr_promedio: _containers.RepeatedScalarFieldContainer[float]
    def __init__(self, equipo: _Optional[_Union[Equipo, str]] = ..., fsr_promedio: _Optional[_Iterable[float]] = ...) -> None: ...

class ResultadoCalibracion(_message.Message):
    __slots__ = ("pose", "equipos")
    POSE_FIELD_NUMBER: _ClassVar[int]
    EQUIPOS_FIELD_NUMBER: _ClassVar[int]
    pose: Pose
    equipos: _containers.RepeatedCompositeFieldContainer[ResultadoPoseEquipo]
    def __init__(self, pose: _Optional[_Union[Pose, str]] = ..., equipos: _Optional[_Iterable[_Union[ResultadoPoseEquipo, _Mapping]]] = ...) -> None: ...

class RespuestaHora(_message.Message):
    __slots__ = ("t_device",)
    T_DEVICE_FIELD_NUMBER: _ClassVar[int]
    t_device: int
    def __init__(self, t_device: _Optional[int] = ...) -> None: ...

class Respuesta(_message.Message):
    __slots__ = ("id", "resultado", "detalle", "info", "calibracion", "hora")
    ID_FIELD_NUMBER: _ClassVar[int]
    RESULTADO_FIELD_NUMBER: _ClassVar[int]
    DETALLE_FIELD_NUMBER: _ClassVar[int]
    INFO_FIELD_NUMBER: _ClassVar[int]
    CALIBRACION_FIELD_NUMBER: _ClassVar[int]
    HORA_FIELD_NUMBER: _ClassVar[int]
    id: int
    resultado: Resultado
    detalle: str
    info: InfoEquipos
    calibracion: ResultadoCalibracion
    hora: RespuestaHora
    def __init__(self, id: _Optional[int] = ..., resultado: _Optional[_Union[Resultado, str]] = ..., detalle: _Optional[str] = ..., info: _Optional[_Union[InfoEquipos, _Mapping]] = ..., calibracion: _Optional[_Union[ResultadoCalibracion, _Mapping]] = ..., hora: _Optional[_Union[RespuestaHora, _Mapping]] = ...) -> None: ...

class MensajeUdp(_message.Message):
    __slots__ = ("beacon",)
    BEACON_FIELD_NUMBER: _ClassVar[int]
    beacon: Beacon
    def __init__(self, beacon: _Optional[_Union[Beacon, _Mapping]] = ...) -> None: ...

class DesdePlantilla(_message.Message):
    __slots__ = ("evento", "reporte", "registro_sync", "quietud", "respuesta", "latido")
    EVENTO_FIELD_NUMBER: _ClassVar[int]
    REPORTE_FIELD_NUMBER: _ClassVar[int]
    REGISTRO_SYNC_FIELD_NUMBER: _ClassVar[int]
    QUIETUD_FIELD_NUMBER: _ClassVar[int]
    RESPUESTA_FIELD_NUMBER: _ClassVar[int]
    LATIDO_FIELD_NUMBER: _ClassVar[int]
    evento: Evento
    reporte: ReporteEstado
    registro_sync: RegistroSync
    quietud: IndicadorQuietud
    respuesta: Respuesta
    latido: Latido
    def __init__(self, evento: _Optional[_Union[Evento, _Mapping]] = ..., reporte: _Optional[_Union[ReporteEstado, _Mapping]] = ..., registro_sync: _Optional[_Union[RegistroSync, _Mapping]] = ..., quietud: _Optional[_Union[IndicadorQuietud, _Mapping]] = ..., respuesta: _Optional[_Union[Respuesta, _Mapping]] = ..., latido: _Optional[_Union[Latido, _Mapping]] = ...) -> None: ...

class HaciaPlantilla(_message.Message):
    __slots__ = ("comando", "latido")
    COMANDO_FIELD_NUMBER: _ClassVar[int]
    LATIDO_FIELD_NUMBER: _ClassVar[int]
    comando: Comando
    latido: Latido
    def __init__(self, comando: _Optional[_Union[Comando, _Mapping]] = ..., latido: _Optional[_Union[Latido, _Mapping]] = ...) -> None: ...

class MensajeZancadas(_message.Message):
    __slots__ = ("evento",)
    EVENTO_FIELD_NUMBER: _ClassVar[int]
    evento: Evento
    def __init__(self, evento: _Optional[_Union[Evento, _Mapping]] = ...) -> None: ...

class MensajeEstado(_message.Message):
    __slots__ = ("reporte", "registro_sync", "info", "quietud")
    REPORTE_FIELD_NUMBER: _ClassVar[int]
    REGISTRO_SYNC_FIELD_NUMBER: _ClassVar[int]
    INFO_FIELD_NUMBER: _ClassVar[int]
    QUIETUD_FIELD_NUMBER: _ClassVar[int]
    reporte: ReporteEstado
    registro_sync: RegistroSync
    info: InfoEquipos
    quietud: IndicadorQuietud
    def __init__(self, reporte: _Optional[_Union[ReporteEstado, _Mapping]] = ..., registro_sync: _Optional[_Union[RegistroSync, _Mapping]] = ..., info: _Optional[_Union[InfoEquipos, _Mapping]] = ..., quietud: _Optional[_Union[IndicadorQuietud, _Mapping]] = ...) -> None: ...
