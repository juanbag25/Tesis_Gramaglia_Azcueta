# db/ — Base de datos (Supabase sobre Postgres 17)

Esquema, migraciones y tests de la base. Plataforma: **Supabase** (Postgres 17 + object storage + auth) — ADR-006/007. Las series usan **particionado nativo** con `pg_partman` + `pg_cron` (ADR-044); TimescaleDB quedó descartado (deprecado en Supabase sobre Postgres 17).

## Contenido

- `supabase/` — el proyecto de la CLI de Supabase: `migrations/` (**acá se define el esquema**; la primera, `…_baseline.sql`, trae los comentarios que explican cada tabla), `tests/` (pgTAP), `seed.sql` (sólo datos sintéticos) y `config.toml` (qué servicios corren).
- `schema.sql` — el esquema para **leer**: un **snapshot generado** desde las migraciones, que **no se edita a mano** (ADR-045). No trae las particiones hijas ni lo que vive fuera de las tablas (extensiones, `pg_partman`, `pg_cron`, buckets del storage): eso se lee en las migraciones.
- `scripts/db.py` — levantar, rehacer, probar y sacar el snapshot, en un comando cada uno.
- `package.json` y `package-lock.json` — la versión anclada de la CLI, que fija a su vez la del Postgres local y la del de CI.

## La base local

Hace falta **Docker** andando, **Node** y **uv**. Una vez por computadora se instala la CLI:

```
npm ci --prefix src/db
```

Y después, desde la raíz del repo:

```
uv run src/db/scripts/db.py levantar     # arranca; la primera vez baja las imágenes y crea la base
uv run src/db/scripts/db.py resetear     # la rehace: todas las migraciones desde cero + seed
uv run src/db/scripts/db.py probar       # la suite pgTAP
uv run src/db/scripts/db.py snapshot     # regenera schema.sql
uv run src/db/scripts/db.py apagar       # la frena; los datos quedan
```

- La API queda en `http://127.0.0.1:54321` y Postgres en el puerto `54322`. El panel web (Studio) está apagado; cómo prenderlo está en `config.toml`.
- El seed deja el usuario del investigador y tres pacientes sintéticos. Una sesión completa —crudo, zancadas, eventos y estado— se genera pasando una sesión sintética por el host (`src/host/README.md`).
- `levantar` escribe además `src/db/.env.local` (git lo ignora) con la dirección, las claves y el usuario de la base local: de ahí los toman el host y el worker.
- **Sólo datos sintéticos.** Los puertos se abren en todas las redes de la computadora, no sólo en `127.0.0.1`, y las claves de la base local son las públicas de Supabase: en una red compartida conviene apagarla al terminar.

## Cómo cambia el esquema (ADR-045)

1. **Sólo con una migración nueva:** `uv run src/db/scripts/db.py migracion <nombre>` → `src/db/supabase/migrations/<timestamp>_<nombre>.sql`.
2. Se prueba local: `resetear` (aplica todas las migraciones desde cero + seed) y `probar` (pgTAP). Si agrega una tabla, los tests fallan si no tiene RLS o si le quedan permisos de más.
3. Se regenera `schema.sql` con `snapshot` y se commitean juntos.
4. **La aplica CI desde `master`** (GitHub Actions: base efímera → migraciones → pgTAP → chequeo del snapshot → `db push`). Nadie hace `db push` desde su computadora. *El último paso falta: el proyecto remoto todavía no existe (compuerta G1 del plan).*

Reglas: una migración aplicada **no se edita** (se corrige con otra); la base remota **no se toca a mano**; una migración nueva tiene que quedar **después** de todas las ya aplicadas (si el `pull` trae una más nueva, se renombra la propia con un timestamp nuevo).

## Diseño

- **Relacional:** `patients`, `devices`, `sessions`, `patient_access`, `models`, `model_deployments`, `session_models`, `firmware_images`, `retrain_jobs`, `feedback_config`. El alta de pacientes va por la función `public.create_patient()`, que crea el paciente y su acceso `owner` en un paso (ADR-059).
- **Series (particionadas por mes de inicio de sesión — ADR-044):** `strides` (la zancada como entidad), `gait_events`, `feature_vectors`, `anomaly_scores` y `device_status` (el canal de estado — ADR-059). Se identifican con los números que asigna el borde —`stride_seq` (plantilla) y `cycle_seq` (cintura)—, con FK reales e ingesta idempotente por *upsert* (ADR-046).
- **Object storage (referenciado):** `raw_blobs` (crudo continuo en Parquet, una fila por sesión, equipo, tipo —muestras o registro de la sincronización, ADR-061— y tramo — ADR-055), `anomaly_raw_snippets` (FK a su score), artefactos de modelos (el sobre de ADR-053, `artifact_format = envelope_v1`) y firmware.
- **Hora (ADR-056):** las series guardan la hora en UTC; `sessions` guarda la recta con que el host la tradujo (`clock_*`) y `gait_events.t_device` conserva la cuenta original de la cintura.

Diagrama ER en `docs/arquitectura/esquema_base_de_datos.mermaid`; definición conceptual en la Vista 4 (`docs/arquitectura/vistas/4_vista_backend_app.md`).

## Retención

Política **tiered** (ADR-008): en la fase de dataset se guarda el crudo completo; en uso real, features/eventos/scores + crudo sólo alrededor de anomalías. Las series no tienen retención automática; el archivo en frío de particiones viejas es **CP-32**.

## Seguridad (ADR-032 + ADR-047)

**Grants explícitos** por rol (`anon`: nada; `authenticated`: lee lo que la RLS le deja y no borra; `service_role`: todo), **RLS en todas las tablas expuestas**, particiones sin grants y con RLS, y la función de las políticas en el esquema `private` (fuera de la Data API). En el **storage**, tres buckets privados: `raw` y `models` se leen y se escriben sólo en la carpeta de un paciente accesible —la ruta empieza con su `patient_id` (ADR-055)—, un modelo subido no se pisa, `firmware` es de sólo lectura y nadie borra. `external_code` anónimo en lugar de PII directa; cifrado en tránsito y en reposo.
