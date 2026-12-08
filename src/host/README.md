# host/ — App de ingesta / puente

Cliente que se conecta a la cintura por **BLE** y actúa de puente hacia la persistencia y el reentrenamiento.

- **Mínima:** app en la **laptop** (Python, `bleak` como central BLE). Recibe los datos por el servicio BLE de la cintura (ADR-051), bufferea localmente, escribe el crudo en Parquet por tramos (ADR-055) y las zancadas, eventos, features y scores a **Supabase** con la hora traducida a UTC (ADR-056), y hace de puente para el **OTA** (baja el artefacto del registry y lo empuja a la cintura por la característica `ota` — ADR-052).
- **Máxima:** app **móvil** (misma función de puente). El micro no cambia (periférico GATT agnóstico al central); sólo cambia esta app.

## Responsabilidades

- Descubrimiento y conexión BLE con la cintura (respetando MTU ~185 B y connection-intervals tipo iOS desde el diseño).
- Ingesta del stream + buffer local (tolerancia a caídas de conectividad).
- Escritura a Supabase (vía librería cliente / API REST), con *upsert* para que reenviar no duplique (ADR-046, ADR-055).
- Mensajes con el código de Python generado desde `mensajes.proto` (ADR-050).
- Traducción de la hora: intercambio con la cintura cada ~10 s y recta `t_device` → UTC por sesión, guardada en `sessions` (ADR-056).
- Puente OTA (pesos + firmware A/B) hacia el micro, con el protocolo de ADR-052.
- UI de control (FastAPI, ADR-033) que orquesta las 9 fases de la sesión (ADR-043 rev, Vista 4 §4.1): alta de pacientes con `create_patient()` (sano/afectado y lado afectado — ADR-059, ADR-063), provisioning, dos poses de calibración (ADR-062) y check-in.
- Guardar el canal de estado en `device_status` (ADR-059) y el registro de la sincronización con el crudo (ADR-061); cerrar las sesiones sucias (`unclean`, ADR-049).
- Runtime de inferencia espejo para los modelos de clase H (ADR-011 rev).

## Entorno

Python 3.13 con **uv** y lockfile propio (`uv.lock`), **sin TensorFlow** (plan de implementación, etapa 1). Los contratos con el equipo —la muestra, los mensajes, la fragmentación de BLE, los UUID y el catálogo— vienen del paquete `contratos` (`src/firmware/shared/python`), instalado editable.

```
uv sync --project src/host
uv run --project src/host pytest src/host
```

> **Pendiente:** definir stack de la app móvil para la máxima; esqueleto del cliente `bleak` para la mínima (etapa 2).
