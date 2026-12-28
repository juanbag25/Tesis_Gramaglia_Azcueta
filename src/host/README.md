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

## Uso

Con la base local levantada (`src/db/README.md`), desde la raíz del repo:

```
uv run --project src/host python -m host panel        # la interfaz, en http://127.0.0.1:8000
uv run --project src/host python -m host sintetica    # una sesión sintética completa, sin interfaz
```

El panel recorre la sesión paso a paso: conexión, paciente y modo, preparación, temperatura, las dos poses, verificación, sesión y cierre. Los datos pueden venir de la cintura por Bluetooth, de una marcha sintética o de una sesión ya grabada en esta computadora. `sintetica` hace lo mismo sin pantalla y lo más rápido que puede; acepta `--paciente`, `--modo`, `--duracion`, `--perdidas` y `--sin-cruce`.

**Configuración.** Sin tocar nada usa la base local, con lo que deja `db.py levantar` en `src/db/.env.local`. Para cambiarlo, variables de entorno: `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `MARCHA_USUARIO`, `MARCHA_CLAVE` y `MARCHA_DATOS` (`host/config.py`). El host escribe con el usuario del investigador y no lee nunca la clave secreta (ADR-047).

**Qué conviene saber**
- En `src/host/data/` (git la ignora) están la cola y una copia del crudo, con la misma ruta que en el storage. La copia **queda después de subir**: el host no borra datos.
- Si la base no responde, lo que falta escribir espera en la cola y la sesión sigue. Lo que la base **rechaza** se aparta y el panel lo muestra.
- Una reproducción se guarda **sólo en una base local**; su sesión dice «Reproducción…» en `notes` y sus equipos son `SIMULADO-…`.
- Al arrancar cierra como `unclean` las sesiones que abrió **este** host y quedaron sin cerrar (ADR-049), nunca las de otra computadora.
- Un solo host por carpeta de datos: el segundo avisa y no arranca.

## Cómo está armado

| Archivo | Qué hace |
|---|---|
| `fuente.py` | La interfaz detrás de la que está la cintura: por BLE con `bleak` (`fuente_ble.py`) o simulada (`reproduccion.py`). Las dos entregan los mismos bytes |
| `cintura.py` | Rearma los mensajes, los valida y empareja cada pedido con su respuesta |
| `sesion.py` | Las 9 fases de la sesión y el cierre con su motivo (ADR-043 rev, ADR-049) |
| `ingesta.py`, `crudo.py`, `hora.py` | Convierten lo que llega en filas, tramos Parquet (ADR-055) y la recta a UTC (ADR-056) |
| `cola.py`, `base.py` | El buffer local (SQLite) y la escritura en Supabase, siempre con *upsert* (ADR-046) |
| `panel.py`, `web/` | La interfaz: FastAPI y una página sin librerías ni pedidos a internet. Escucha sólo en 127.0.0.1 |

**Falta, y entra en la etapa 4:** el BLE con el equipo real (hoy `fuente_ble.py` está probada sólo con un cliente de mentira), el gate térmico (hoy la temperatura sólo se muestra), el indicador de quietud, el registro de la sincronización y `continues_session_id`. El puente OTA y los modelos vienen después.

## Entorno

Python 3.13 con **uv** y lockfile propio (`uv.lock`), **sin TensorFlow** (plan de implementación, etapa 1). Los contratos con el equipo —la muestra, los mensajes, la fragmentación de BLE, los UUID y el catálogo— vienen del paquete `contratos` (`src/firmware/shared/python`), instalado editable.

```
uv sync --project src/host
uv run --project src/host pytest src/host
```

Los tests de `tests/test_base.py` van contra la base local y se saltean si no está levantada; con `MARCHA_EXIGIR_BASE=1`, como en CI, fallan en vez de saltearse. Crean su propio paciente y lo borran al terminar.

> **Pendiente:** definir stack de la app móvil para la máxima.
