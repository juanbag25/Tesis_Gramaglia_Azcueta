"""Host de la mínima (ADR-033): ingesta por BLE, buffer local, UI de control y escritura a la base.

Etapa 1: el entorno y su lockfile. El esqueleto (fuente de datos intercambiable, ingesta a Parquet
y a la base local, UI con FastAPI) es la etapa 2 del plan de implementación. Los contratos con el
equipo están en el paquete `contratos` (src/firmware/shared/python).
"""
