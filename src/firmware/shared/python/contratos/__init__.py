"""Lado Python de los contratos de src/firmware/shared/ (Vista 1 §4).

Cada contrato tiene un lado en C (el firmware) y otro acá, y CI verifica que coincidan
(plan de implementación, §2):

- muestra:        la muestra de 39 B (shared/muestra/muestra.h).
- ble, ble_uuids: la cabecera de fragmentación y los UUID del servicio de la cintura (ADR-051).
- tramas:         el largo en varint que precede a cada mensaje en TCP (ADR-050, punto 5).
- mensajes_pb2:   los mensajes de mensajes.proto (ADR-050), generado.
- catalogo:       el catálogo features.toml (ADR-054).
- sintetico:      el generador sintético de marcha, que produce datos en estos formatos.
"""
