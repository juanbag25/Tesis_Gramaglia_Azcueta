# worker/ — Reentrenamiento de modelos (Python)

Worker de cómputo que entrena y reentrena los modelos de **clase E, H y W**. Los de **clase L** se adaptan en la cintura y su estado sube a la base en el check-in de cada sesión (ADR-043 rev); la **versión 1** (μ y Σ de Mahalanobis y los umbrales T1–T3) la calcula el worker con la sesión de calibración (ADR-057). El worker **nunca infiere en tiempo real** (ADR-013).

- **Mínima:** corre en la **laptop**.
- **Máxima:** corre en la **nube** (proveedor: CP-06) — ADR-009.

## Flujo

1. Se dispara un job en `retrain_jobs`: por **drift** (Mahalanobis como sensor), por **schedule** o **manual**.
2. Trae los datos del paciente desde Supabase: las **features del micro** de la captura operativa (ADR-018) y, si hace falta, el crudo en Parquet. El crudo llega post-AHRS: el worker **no re-procesa IMU** (ADR-042).
3. Entrena: AE denso (E), Isolation Forest (E), LSTM AE (E/H/W según el footprint — backlog #11); benchmark offline con OC-SVM, GMM y VAE. Para un paciente nuevo calcula además la **versión 1** (μ, Σ y T1–T3 con las features de la sesión de calibración) y la registra con `models.source_session_id` (ADR-057, ADR-059).
4. **Cuantiza a int8** con TF/Keras + conversor TFLite/LiteRT (PTQ con representative dataset — ADR-022).
5. Empaqueta el modelo en el **sobre** de ADR-053 (cabecera + contenido + SHA-256), lo sube a storage y **registra versión, métricas y huella** en `models`.
6. El host lo despliega a la cintura por OTA.

## Reglas

- La **definición de features coincide** con `firmware/shared/` (lee el mismo `features.toml` — ADR-054 — y la misma `feature_set_version`); la paridad se verifica con golden vectors en CI (ADR-018, ADR-021).
- Todo modelo se **respalda en la base** (registry + artefacto): la DB manda.
- Corre con `service_role`, que saltea la RLS por diseño y nunca va en un cliente (ADR-032, ADR-047).

## Leer una sesión

Con la base local levantada (`src/db/README.md`) y alguna sesión grabada (`src/host/README.md`):

```python
from worker.base import Base

base = Base.conectar()
base.sesiones()                      # las últimas, para elegir una
sesion = base.sesion()               # la última que tenga crudo; o base.sesion("<id>")
base.crudo(sesion, "insole_left")    # también "insole_right" y "waist"
base.eventos(sesion)                 # los IC, MS y TO; también base.zancadas() y base.estado()
```

Devuelve tablas de pandas con los nombres de columna del esquema. El crudo viene en unidades físicas (g, °/s, grados; los FSR, en cuentas del ADC). El crudo, los eventos y el estado llevan la hora UTC de índice y `t_s`, los segundos desde el inicio de la sesión, sacados de `t_device` con la misma recta: por eso caen exactamente en el mismo eje (ADR-056).

**Notebooks** (`notebooks/`). Son plantillas: corren enteras sobre la última sesión grabada, y para ver otra se cambia `SESION`. En VS Code hay que abrir la carpeta `src/worker` (desde la raíz del repo no encuentra su entorno) y elegir como kernel el Python de `.venv`.

| Notebook | Qué muestra |
|---|---|
| `crudo_con_eventos` | Los FSR y el IMU de los tres equipos en una ventana de la sesión, con los eventos encima |
| `canal_de_estado` | Batería, temperatura, pérdidas y sincronización de cada equipo, sus reinicios y sus silencios |
| `muestras_perdidas` | Cuántas muestras faltan por `seq`, cuándo y en cortes de qué largo |

**Qué conviene saber**
- **Las salidas de un notebook son datos del paciente.** Hay que borrarlas antes de commitear («Clear All Outputs»). Si queda alguna, CI falla, pero para entonces ya está subida.
- Usa la clave secreta, que abre los datos de todos los pacientes. Sin tocar nada toma la de la base local, de `src/db/.env.local`; para otra base, `SUPABASE_URL` y `SUPABASE_SECRET_KEY` en el entorno.
- Lo que se perdió no se rellena: `crudo.huecos()` lista los cortes y `crudo.con_huecos()` deja filas vacías, para que un gráfico no una los extremos.
- Si a la base le falta un tramo, el lector avisa y sigue con el resto. Si un archivo no coincide con su huella, falla.
- Si aparece `ConnectError`, la base está apagada, como después de reiniciar la computadora: abrir Docker Desktop y correr `uv run src/db/scripts/db.py levantar`.

## Cómo está armado

| Archivo | Qué hace |
|---|---|
| `worker/base.py` | Sesiones, zancadas, eventos, canal de estado y crudo, desde Supabase |
| `worker/crudo.py` | Junta los tramos Parquet, aplica las escalas que trae cada archivo y encuentra los huecos (ADR-055) |
| `worker/graficos.py` | El estilo y las piezas que comparten los notebooks |

## Entorno

Python 3.13 con **uv** y lockfile propio (`uv.lock`): numpy, scipy, pandas, **scikit-learn**, **pyarrow** (crudo en Parquet por tramos — ADR-055), **supabase-py** y **matplotlib**, más el paquete `contratos` (`src/firmware/shared/python`, editable). **TensorFlow/Keras** y **LiteRT** van en el grupo opcional `ml`: quedan anclados en el lockfile (hoy TensorFlow 2.22.0 y LiteRT 2.4.1, con ruedas para Python 3.13 en Windows y Linux) pero no se instalan hasta la etapa 9.

```
uv sync --project src/worker               # sin TensorFlow
uv sync --project src/worker --extra ml    # con TensorFlow y LiteRT
uv run --project src/worker pytest src/worker
```

Los tests de `tests/test_base.py` graban una sesión sintética con el host, la leen de la base local y corren los notebooks; al terminar la borran. Se saltean si la base no está levantada; con `MARCHA_EXIGIR_BASE=1`, como en CI, fallan en vez de saltearse.

> **Contratos definidos:** el formato de los artefactos es el sobre de ADR-053 (escritor en el worker, lector en C, test de paridad en CI) y el crudo se lee por tramos con la recta de hora de la sesión (ADR-055/056). **Pendiente:** las features en Python (etapa 6 del plan), los modelos y el reentrenamiento.
