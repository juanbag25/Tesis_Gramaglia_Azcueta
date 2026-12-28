# Vista 4 — Backend y Aplicación

> **Nivel de abstracción:** todo lo que vive **fuera de los micros** — persistencia, worker de reentrenamiento, app host (ingesta + UI de control) y dashboard clínico. No entra en internals de firmware (Vista 2) ni en la definición de features/modelos (Vista 3).
>
> **Estado:** consolidada — aquí vive la **definición canónica** del backend y las aplicaciones. El maestro (§10–§12) mantiene una vista general breve y apunta acá; el mapa de entidades está en su §11.
>
> **Regla de layering:** los modelos se **definen** en la Vista 3 y el backend los **entrena, versiona y sirve**; el firmware (Vista 2) los ejecuta.

---

## 1. Persistencia — Supabase

**Plataforma gestionada** [ADR-006]: **PostgreSQL 17** con **particionado nativo** para las series [ADR-044] + **object storage** (crudo comprimido, artefactos de modelos, imágenes de firmware) + **auth** + **API REST/realtime autogenerada**. Elegida por mínima operación (sin sysadmin), Postgres real y extensible, y un camino de escalado limpio a la máxima con el reentrenamiento en un worker externo. **Supabase no entrena**: es el **sistema de registro** (sus Edge Functions sólo sirven como disparador liviano de jobs).

**Modelo de datos en tres capas** [ADR-007]:

| Capa | Qué guarda | Cómo |
|---|---|---|
| **Relacional** | Metadata: pacientes, dispositivos, sesiones, modelos, despliegues, jobs | Tablas Postgres |
| **Series (particionadas)** | Zancadas, eventos de marcha, vectores de features, scores de anomalía, canal de estado de los equipos | **Particionado nativo** por mes de inicio de la sesión, con `pg_partman` + `pg_cron` (ADR-044) |
| **Object storage** | Crudo continuo (Parquet), artefactos de modelos, imágenes de firmware | Blobs referenciados desde tablas (`storage_url` + `checksum`) |

> **Qué es el crudo que llega acá (ADR-042).** Señal de FSR + IMU a 100 Hz con el **AHRS ya aplicado en el micro**: `lin_accel` (sin gravedad), giro calibrado y **orientación** — y **ningún otro procesamiento**. El worker **consume y no re-procesa IMU**. La calibración es **irreversible por diseño**: no se persisten sus parámetros.

### 1.1 Tablas

**Metadata:** `patients` (con `external_code` anónimo + PII mínima, **tipo de sujeto** —sano (prueba) o afectado— y **lado afectado**, obligatorio si es afectado — ADR-063; el alta va por la función `create_patient()` — ADR-059), `devices` (rol `insole_left|insole_right|waist`, ID único de la placa, revisión de HW, versión de firmware), `sessions` (paciente, **fase** `exploratory`/`operational`/`edge`, `feature_set_version`, entorno, set de dispositivos, `host_type`, config de feedback usada, **pie de referencia** del emparejado — ADR-063 —, **calibración de los FSR** de la sesión — ADR-062 —, tiempos), `patient_access` (pertenencia user→patient→rol, base del RLS) y `feedback_config` (política de feedback per-paciente).
**Series (particionadas — ADR-044/046):** `strides` (una fila por zancada y por pie: la unidad del sistema), `gait_events` (IC/MS/TO de cada zancada, con `flags`), `feature_vectors` (vector por zancada o por ciclo bilateral + `features_source`), `anomaly_scores` (score por unidad y por modelo, umbral, flag, métrica de drift) y `device_status` (el canal de estado de cada equipo — ADR-059).
**Blobs:** `raw_blobs` (crudo continuo en Parquet) y `anomaly_raw_snippets` (crudo puntual retenido ante anomalía, con FK a su score).
**Registry y ciclo de vida:** `models` (clase L/E/H/W, `inference_target`, `retrain_target`, versión, linaje, sesión que la produjo, métricas, artefacto), `session_models` (qué modelos se provisionaron en cada sesión — ADR-059), `model_deployments` (qué corre en cada micro), `firmware_images` (OTA A/B), `retrain_jobs` (orquestación).

**Esquema ejecutable:** cambia **sólo** por **migraciones versionadas** (`src/db/supabase/migrations/`, CLI de Supabase) y se lee en **`src/db/schema.sql`**, un **snapshot generado** (ADR-045, revisa ADR-037) — tablas, índices, grants, RLS y políticas (§1.7). El maestro §11 mantiene sólo el mapa de entidades. Diagrama ER: `../esquema_base_de_datos.mermaid`.

### 1.2 `feature_vectors` — jsonb + columnas generadas [ADR-031, resuelve CP-05]

Una fila = **un vector de features por zancada** (con `time`, `session_id`, `patient_id`, `scope ∈ {left,right,bilateral}`, `feature_set_version`, **`features_source ∈ {device,offline}`**, `unit_seq` — la zancada o el ciclo bilateral que describe, ADR-046), guardado en una columna **`features jsonb`**.

- **Por qué jsonb:** el feature set **aún cambia** y está versionado (ADR-021/ADR-029), y el volumen es bajo (~1 vector/s por pie) → la flexibilidad pesa y el rendimiento no. Además la fila **es** el vector, que es el uso primario (entrenar).
- **Columnas generadas `STORED` + índices** para las pocas features "calientes" que el dashboard grafica seguido; se escriben solas desde el jsonb (el flujo de ingesta no cambia).
- **Series agregadas del dashboard:** vistas materializadas o tablas de resumen refrescadas por `pg_cron`; se decide cuando exista el dashboard (máxima). *(Los continuous aggregates de Timescale que preveía ADR-031 nunca estuvieron disponibles en Supabase — ADR-044.)*
- **Puerta de salida:** al congelarse el `feature_set_version` operativo se puede materializar una vista *wide*, si el perfilado lo pide. Descartadas como esquema base: columnas fijas (migración ante cada cambio del set) y *long/narrow* (complica el ML por el pivot).

### 1.3 Trazabilidad de la sesión

`sessions` registra la **fase** de captura (`exploratory` / `operational` / `edge` — ADR-005 rev c) y el **`feature_set_version`** vigente, de modo que cada dato sea reinterpretable. Además el **host declara su tipo** (`host_type ∈ {laptop, mobile}` + versión de app) al abrir la sesión: es **sólo trazabilidad del dataset**, no cambia el comportamiento de nada [ADR-034].

### 1.4 Retención tiered por fase [ADR-008]

- **Fase de dataset:** **crudo completo** (Parquet en storage) de las dos plantillas **y de la cintura** (ADR-048) + features + eventos + scores + modelos → máxima trazabilidad para re-extraer features y reevaluar algoritmos.
- **Uso real (modo `edge`):** features/eventos/scores continuos; el **crudo sólo alrededor de anomalías/drift** (snippet pedido al buffer circular de la plantilla). Evita del orden de **6,7 GB/mes/paciente** de crudo continuo conservando lo clínicamente interesante, y encaja con el sensor de drift de Mahalanobis.
- **Formato del crudo (ADR-055):** un archivo **Parquet** por sesión, equipo (izquierda, derecha, cintura) y tramo de unos minutos, con los campos del paquete tal como llegaron (enteros) y las escalas en los metadatos; compresión zstd; ruta `raw/{patient_id}/{session_id}/{equipo}/{kind}/{tramo}.parquet` (`kind` = `samples` o `sync`), así las políticas del storage usan la misma regla que la base. Cada archivo es una fila de `raw_blobs`, única por tramo y tipo: volver a subirlo no duplica. Junto al crudo de cada plantilla va el **registro de la sincronización** (beacons recibidos y correcciones aplicadas), con `raw_blobs.kind = 'sync'` (ADR-061). Los FSR van en cuentas del ADC, sin escala física (ADR-058).

> **Cómo sale ese número.** Con el paquete de **39 B** (ADR-042: orientación + `t_device` en `uint64`) a 100 Hz por dos plantillas son **7,8 KB/s**, o sea **~6,7 GB/mes** suponiendo **~8 h/día de uso** y **sin comprimir**; a 24 h/día serían ~20 GB, y Parquet comprime bastante por debajo de eso. El supuesto de las 8 h hay que declararlo: la cifra anterior (~4 GB) venía del paquete viejo de 29 B y tampoco lo decía, y la de ~6 GB (35 B) se había olvidado de los 4 B del `uint64`.

### 1.5 Series particionadas [ADR-044, resuelve CP-26]

Las cinco tablas de series —`strides`, `gait_events`, `feature_vectors`, `anomaly_scores` y `device_status` (ADR-059)— usan **particionado nativo** de Postgres 17: una partición por **mes de inicio de la sesión**. Cada fila lleva `session_started_at`, una copia de `sessions.started_at`, que es la clave de partición.

- **Por qué el inicio de la sesión y no la hora del dato:** la sesión queda entera en una partición; reenviar datos no duplica, porque la clave no depende de la hora corregida por la sincronización; y las FK entre series usan el mismo valor en las dos puntas (§1.6).
- **`pg_partman`** crea las particiones por adelantado (cuatro meses) más una *default*; **`pg_cron`** corre el mantenimiento todos los días y, después, la rutina que cierra las particiones nuevas (§2). Las cinco tablas llevan `infinite_time_partitions`: sin eso, `pg_partman` sólo agrega meses a las tablas que ya recibieron datos, y a los cuatro meses las filas de una tabla que venía vacía (`anomaly_scores`, por ejemplo) irían a parar a la *default*.
- **Sin retención automática:** las series se conservan; el crudo sigue la retención de §1.4. El archivo en frío de particiones viejas queda para la máxima (**CP-32**).
- **Lo que se dejó:** TimescaleDB, deprecado en Supabase sobre Postgres 17 y, en la edición Apache que ofrecía Supabase, sin continuous aggregates ni compresión. En las consultas, `time_bucket()` se reemplaza por `date_bin()` o `date_trunc()`.

### 1.6 Identidad de las series e integridad [ADR-046, resuelve CP-29]

La **zancada** es una entidad: cada fila de `strides` es una zancada de un pie, `[IC(k), IC(k+1))`. Los números que la identifican **nacen en el borde** y arrancan en `arm()` (SPEC-11):

| Número | Lo asigna | Qué identifica |
|---|---|---|
| `stride_seq` | la plantilla, por pie, en cada IC | la zancada, sus eventos (MS y TO llevan el número de su IC) y su vector por pie |
| `cycle_seq` | la cintura, al emparejar una zancada izquierda con una derecha | el ciclo bilateral: su vector y los scores evaluados sobre él |

- **Identidades:** zancada `(session_id, foot, stride_seq)`; evento = zancada + `type`; vector `(session_id, scope, unit_seq, features_source, feature_set_version)`, con `unit_seq` = `stride_seq` o `cycle_seq`; score `(session_id, model_id, scope, unit_seq)`, la misma unidad que el vector que lo disparó; el snippet de crudo apunta a su score. Todas llevan además `session_started_at` (§1.5).
- **FK reales:** evento → zancada; vector → su zancada (o sus dos, el bilateral); snippet → score; score → modelo del mismo paciente; y toda fila → `sessions (id, patient_id, started_at)`, que garantiza que el paciente y la fecha copiados sean los de su sesión. *Consecuencia:* un score persistido es siempre de un modelo del mismo paciente; un modelo global no los produce (ADR-000).
- **Ingesta idempotente:** el host escribe con *upsert* sobre esas claves, así que reenviar un lote después de un corte no duplica nada.
- **`flags`** en zancadas, eventos y vectores: lo que emiten SPEC-01/02 (`no_crossover`, baja confianza, features marcadas).
- Tras un corte o un reinicio nunca se retoma la misma sesión: se abre otra (ADR-049), así que los contadores arrancan de cero sin chocar.

### 1.7 Migraciones y CI [ADR-045, resuelve CP-23]

El esquema cambia **sólo** con una **migración nueva**: `src/db/supabase/migrations/<timestamp>_<nombre>.sql`, con la CLI de Supabase (`--workdir src/db`). Una migración aplicada **no se edita**, y nadie toca la base remota a mano.

- **CI (GitHub Actions), en cada push:** base efímera → todas las migraciones desde cero → tests pgTAP (§2) → regenera `schema.sql` y falla si difiere → si es `master` y todo pasó, `db push` al proyecto remoto. Las migraciones las aplica CI, no una persona: dos `push` desde computadoras distintas chocan.
- **`schema.sql`** es el snapshot para leer el esquema, generado sin las particiones hijas (sus nombres dependen de la fecha).
- **Requisitos:** Docker, Node y uv en las dos computadoras; la CLI va anclada en `src/db/package-lock.json` y todo se corre con `src/db/scripts/db.py`. `seed.sql` y los tests usan sólo datos sintéticos, nunca de pacientes reales.

---

## 2. Seguridad y privacidad

**Postura de defensa en capas** para datos de salud. El **aislamiento** se resuelve con RLS estricto [ADR-032, resuelve CP-04 a nivel técnico].

- **Aislamiento por paciente (RLS):** **Row-Level Security habilitado en todas las tablas con `patient_id`**, con políticas que filtran por una **tabla de pertenencia `patient_access`** (`user_id`, `patient_id`, `role ∈ {owner, clinician, patient}`). La base misma filtra las filas: la app no puede pedir de más. En la **mínima** hay un solo usuario (investigador = `owner`) con acceso a los pacientes del estudio; en la **máxima** se suman filas `clinician`/`patient` **sin cambiar el esquema**.
- **Worker con `service_role`:** saltea RLS por diseño (corre en backend seguro, **nunca** en el cliente).
- **Exposición por la Data API [ADR-047]:** ninguna tabla se expone sin **grant explícito** (Supabase dejó de hacerlo por defecto). `anon`: nada. `authenticated`: lee lo que la RLS le deja y escribe lo que escribe el host, **sin borrar**; `firmware_images` y `patient_access`, sólo lectura; los pacientes se dan de alta con la función `create_patient()`, que crea el paciente y su acceso `owner` en un paso (ADR-059). `service_role`: todo. **RLS en todas las tablas expuestas**, también en `devices`, `model_deployments` y `firmware_images`. La función de las políticas vive en el esquema `private`, fuera de la API, y se evalúa una vez por consulta. Las **particiones** quedan sin grants y con RLS: todo acceso pasa por la tabla madre. A una tabla nueva, Supabase le sigue dando a los roles de la API `TRUNCATE` y otros permisos que la RLS no frena: la migración base se los quita y un test lo verifica.
- **Storage:** tres buckets privados. En `raw` y `models`, el investigador sólo lee y escribe adentro de la carpeta de un paciente al que tiene acceso —la ruta empieza con el `patient_id` (ADR-055)—; un artefacto de modelo ya subido no se puede pisar; `firmware` es de sólo lectura, y borrar queda para `service_role`.
- **Tests en CI [ADR-047]:** una suite pgTAP verifica en cada push el aislamiento entre pacientes, que `anon` no lea nada, la RLS de todas las tablas y particiones, que las particiones no tengan grants, el rechazo de filas huérfanas y que reenviar un lote no duplique.
- **En tránsito:** WPA2 en el enlace plantillas↔cintura; **BLE LE Secure Connections** en cintura↔host; **HTTPS/TLS** hacia Supabase.
- **En reposo:** cifrado de base y object storage gestionado por la plataforma; artefactos validados por **checksum**.
- **Minimización:** **`external_code` anónimo** en lugar de PII directa; sólo se guardan año de nacimiento, sexo, tipo de sujeto (sano o afectado) y lado afectado.
- **Reasignación de equipo:** al pasar la cintura a otro paciente hay que **borrar bonds + datos** (ligado a ADR-028; factory-reset → máxima).

> **Nivel formal pendiente (CP-18):** consentimiento informado, alcance de la anonimización, auditoría de accesos y ratificación del nivel de pairing (passkey fijo v1) dependen del **comité de ética**. El diseño técnico ya está; falta el requisito externo.

---

## 3. Worker de reentrenamiento [ADR-009]

Servicio de cómputo **separado de Supabase**. Entrena las clases **E/H/W** (la clase **L** se reentrena sola en la cintura; el worker sólo calcula su **versión 1** —μ y Σ de Mahalanobis y los umbrales T1–T3— con la sesión de calibración, ADR-057).

- **Mínima:** la **laptop** es el worker. Corre los scripts de entrenamiento en Python sobre los datos capturados, produce artefactos, los sube a Supabase y los despliega al micro por OTA.
- **Máxima:** un **worker en la nube** (VPS / contenedor / instancia con GPU si hace falta) jala datos de Supabase, reentrena, escribe el artefacto, registra la versión y notifica al host, que ejecuta el despliegue. **Proveedor concreto: CP-06** (se decide al llegar a la máxima).
- **Orquestación:** un job en **`retrain_jobs`** se dispara por **drift** (Mahalanobis como sensor), **schedule** o **manual**; el worker lo toma, entrena, publica el modelo y actualiza el registry. La app observa el registry y ejecuta el OTA.
- **Cuantización:** TF/Keras → conversor TFLite/LiteRT con **PTQ int8** (representative dataset) → flatbuffer al registry [ADR-022]. El *representative dataset* sale de las **features del micro** (ADR-018).
- **Inferencia batch (clase W):** análisis, re-scoring histórico y reportes corren acá — **nunca** tiempo real [ADR-013].

---

## 4. App host / puente + UI de control [ADR-033, resuelve CP-15]

El **host** es el puente entre la cintura y la nube, **y** el lugar donde vive la UI de control del operador. La UI no es un panel de estado: es el **orquestador de la máquina de estados del sistema** — toda interacción con el equipo (abrir y cerrar sesión, elegir modo, calibrar, provisionar el modelo, disparar OTA) pasa por ella, y el micro nunca infiere nada [ADR-043 rev, ADR-034].

**Funciones:** ingesta por **BLE** (el servicio de ADR-051: notificaciones para el stream, las zancadas y el estado; escrituras con respuesta para el control; mensajes de ADR-050), **buffer local** (tolera cortes de conectividad), escritura a Supabase (crudo a storage en Parquet por tramos — ADR-055 — + zancadas/eventos/features/scores a la DB), **traducción de la hora** (`t_device` → UTC con una recta por sesión, ajustada intercambiando la hora con la cintura — ADR-056), **puente OTA** (baja el artefacto del registry y lo empuja a la cintura con el protocolo de ADR-052) y **runtime de inferencia espejo** para los modelos de clase **H** (ADR-011 rev).

**UI de control (mínima):** **app local en Python** — el mismo proceso que hace la ingesta (`bleak`) sirve una **UI web** (FastAPI + página) en la propia laptop. Permite: elegir paciente o **darlo de alta** —**sano (prueba)** o **afectado** y, si es afectado, el **lado afectado** (ADR-063)—, **abrir/cerrar sesión**, **cambiar el modo de las zapatillas** (captura exploratoria / operativa / edge), **guiar las dos poses de la calibración** (ADR-062), ver **estado** (conexión, muestras, batería) y **disparar OTA**. Un solo proceso y un solo lenguaje: el botón llama directo a la función que ya tiene la conexión BLE abierta.

**Máxima:** la UI pasa a una **app móvil nativa**. El firmware de la cintura **no cambia** (periférico BLE agnóstico al central — ADR-002/ADR-034); la app replica el mismo flujo.

> El **modo** de operación se manda como **comando explícito** por el canal confiable; el micro nunca lo infiere [ADR-034].

### 4.1 Ciclo de vida de la sesión [ADR-043 rev — definición canónica]

Una sesión no es "apretar grabar": es una **transacción de 9 fases (0 a 8)** que la UI orquesta y que garantiza que el equipo está en condiciones antes de tomar un solo dato. **Diagrama:** `../pipeline_sesion.mermaid`.

| # | Fase | Qué ocurre | Duración | Qué muestra la UI |
|---|---|---|---|---|
| 0 | **Encendido** | Switch físico (ADR-035); plantillas → WiFi de la cintura; cintura → advertising BLE. **Arranca el reloj térmico del IMU** | seg | — |
| 1 | **Conexión** | La cintura reporta plantillas asociadas, baterías, firmware, el **ID único de cada placa** (`hw_uid`: dice qué fila de `devices` es cada unidad — ADR-059), **paciente + versión de modelo en flash**, temperatura de los 3 IMU y uptime | seg | Panel de estado + **barra de estabilización** |
| 2 | **Configuración** | Paciente —o alta nueva: sano (prueba) o afectado y, si es afectado, lado afectado (ADR-063)—, modo (`exploratory`/`operational`/`edge`) y `adaptation_enabled`. El pie de referencia sale del paciente: el lado afectado o, en los sanos, el izquierdo | operador | Formulario; la barra sigue corriendo |
| 3 | **Provisioning** | Se bajan de la DB las versiones vigentes de los modelos del paciente + `feedback_config` + set activo y **se escriben a flash** (un par de slots A/B por modelo, checksum, estampado con `patient_id` + versión — ADR-059). Un paciente nuevo todavía no tiene modelo: la lista va vacía y las capturas arrancan igual (ADR-057). Si el paciente cambió, se limpian los ring buffers de crudo | seg | "Preparando equipo para \<paciente\>" |
| 4 | **Gate térmico** | Espera el remanente, ya descontado lo consumido en 1-3 | resto | Botón de calibrar **deshabilitado** con el faltante a la vista |
| 5 | **Calibración** | **Dos poses guiadas por la interfaz** (ADR-062): **sentado con los pies en el aire** (~5 s) → bias de giro y **cero de cada FSR**; **parado quieto, con el peso repartido** (~5 s) → gravedad, alineación anatómica de las plantillas y **carga de pie de cada FSR**. Bias y offset de los **tres IMU** (plantillas y cintura — SPEC-04). Con el cero y la carga, el host calcula `F_on`/`F_off` de cada pie (15 % y 10 % del camino) y se los manda a las plantillas (SPEC-11) | decenas de seg | Instrucción de cada pose + **indicador en vivo de quieto/movimiento**; repite la pose si hubo movimiento |
| 6 | **Verificación** | Modelo en flash = paciente, **sólo si la sesión puntúa** (modo edge — ADR-057) · calibración OK · dos plantillas conectadas · sync activa (sin umbral numérico mientras CP-28 esté diferida a la máxima) · batería. **Sin esto no arranca** | instantáneo | Checklist; si falla, dice qué |
| 7 | **Sesión** | Fila en `sessions`, con el pie de referencia y la calibración de los FSR; grabación/scoring según el modo; adaptación en RAM si está habilitada | la sesión | Panel en tiempo real |
| 8 | **Cierre** | Se sella `ended_at`; si hubo adaptación el micro sube el estado final y se versiona (N+1). **El flash no se toca** | seg | Confirmación + resumen |

**El warm-up corre en paralelo, no al final.** El reloj térmico arranca al **encender**, no al abrir la sesión, así que conexión, configuración y provisioning se consumen del mismo tiempo. Por eso la barra se muestra desde la fase 1: el operador tiene que entender que el reloj ya viene corriendo y que la app no lo hace esperar al final. **El gate se destraba por temperatura estable** del MPU-6050 (sensor integrado), no por temporizador — con temporizador fijo como respaldo. Entre sesiones seguidas sin apagar no vuelve a cerrarse. Cuánto tarda y con qué umbral: **CP-25**.

**Autoridad del modelo: la DB manda.** Lo que se flashea es **siempre** la última versión de la base; no hay reconciliación flash↔DB. El flash es una **copia de trabajo descartable** cuya única función es que un **reset a mitad de sesión** recargue el modelo sin depender del host. *Costo aceptado:* si la subida del cierre falla, esa sesión pierde su adaptación y la siguiente arranca de la versión anterior (ADR-043 rev; cierra **CP-24**). Los bordes —caída del enlace, reinicios, cierre sucio— están más abajo (ADR-049).

**Guardas contra el cruce de pacientes.** El artefacto en flash lleva `patient_id` + versión, y la cintura **se niega a scorear** si no coincide con la sesión abierta (fase 6). Del lado de la base, la FK compuesta `anomaly_scores (model_id, patient_id) → models (id, patient_id)` impide guardar un score de un paciente calculado con el modelo de otro. Como `anomaly_scores.patient_id` es obligatorio (ADR-046), esa FK se aplica siempre: un modelo global no puede dejar scores.

**Bordes: cortes, reinicios y cierre sucio [ADR-049, resuelve CP-30].**

| Qué pasa | Mínima (se implementa ahora) | Máxima (diferido) |
|---|---|---|
| Se corta el BLE cintura↔host | La cintura deja de scorear y vuelve a reposo; el host cierra la sesión (`end_reason` = `link_lost`) | La sesión sigue en la cintura; guarda lo que no puede mandar y lo reenvía al volver el host (sin duplicar — ADR-046) |
| Se pierde una plantilla (vence el heartbeat) | Se cierra la sesión (`insole_lost`) | La sesión sigue; las features bilaterales y el feedback se pausan, y queda marcado |
| Se reinicia un micro | Se cierra la sesión (`reboot`) | Se cierra y se abre una sesión de continuación; se recalibra sólo el micro reiniciado |
| Nadie cerró la sesión (apagado sin `close()`, host caído) | La cierra el host al detectarlo o en su próximo arranque (`unclean`; `ended_at` = último dato) | Ídem |

Perder paquetes sueltos **no** es un corte: se tolera y se cuenta con el `seq`. Para seguir después de un corte en la mínima se abre una **sesión nueva** por el pipeline: el gate térmico no vuelve a cerrarse si nadie se reinició, la calibración se repite, y la sesión nueva puede apuntar a la anterior con `continues_session_id`. Los cortes de **internet** entre el host y Supabase no cierran nada: los absorbe el buffer local del host. En la máxima, el comportamiento se elegirá por sesión (un parámetro de `provision`), no por tipo de host (ADR-034).

### 4.2 Canal de estado (separado del stream)

El pipeline y el panel necesitan datos que no son muestras. Van por un canal propio, de baja frecuencia:

| Canal | Rate | Contenido |
|---|---|---|
| **Stream** | 100 Hz | Las muestras (Vista 1 §4) |
| **Estado** | cada 1-2 s | Batería, **temperatura de los 3 IMU**, **uptime**, contadores de pérdida de paquetes (derivados del `seq`), error de sincronización estimado |
| **A demanda** | — | Paciente + versión de modelo en flash — al conectar y **después de todo reset** |

Temperatura y uptime siguen viajando **con la sesión corriendo**: la temperatura se aleja del punto de calibración durante el uso (el pie calienta la plantilla), así que es una **señal de calidad del dato** que permite explicar después una sesión anómala; y una caída del uptime es cómo se detecta un reset silencioso. El paciente y la versión en flash, en cambio, no van en el stream.

Este canal es lo que alimenta el panel de monitoreo y **la evidencia con la que se validan** la coexistencia WiFi-AP + BLE y la precisión de sincronización (**CP-28**, diferida a la máxima): el sistema produce esos números —el `seq` existe explícitamente para detectar pérdidas— y el host los **guarda en `device_status`**, una fila por equipo y por reporte (ADR-059), desde que existe la sesión (fase 7; antes de eso el panel los muestra pero no se guardan): lo que no se graba en el momento no se recupera.

### 4.3 Configuración de feedback per-paciente [ADR-027 / SPEC-09]

La política de feedback vibrotáctil es **parametrizable por paciente y vive en la DB**: `feedback_source` (qué tipo de detector alimenta la decisión; se usa siempre su versión vigente, porque cada sesión adaptada crea una nueva — ADR-059), **umbrales de las 3 bandas** (leve/marcada/riesgo), **N de la ventana** de zancadas, intensidad, refractario e histéresis, y patrones habilitados. El host los **baja a la cintura**. Los valores son **empíricos** (se fijan con la calibración y el análisis — Vista 3 §5).

---

## 5. Dashboard clínico [ADR-033 — diferido a la máxima]

Aplicación **web de solo-lectura** sobre Supabase (con RLS), para el profesional. **No controla las zapatillas.**

**Contenido previsto:** evolución temporal de los parámetros de marcha, frecuencia de anomalías, **WBA/PSV** y regresión de riesgo de caída (Jung), **Z-scores por paciente**, heatmaps de presión plantar, y comparación con escalas clínicas (Berg, Fugl-Meyer, Barthel).

**Timing y tecnología:** **diferido a la máxima**; en la fase exploratoria alcanzan **notebooks** (mismo stack de análisis; las plantillas están en `src/worker/notebooks/`). La tecnología (**Streamlit/Dash** rápido vs **React + supabase-js** producto) **se decide entonces**.

---

## 6. OTA — lado backend [ADR-012]

El backend **publica y versiona**; el firmware **valida y conmuta** (mecánica en Vista 2 §8).

- El worker sube el artefacto a object storage y registra la fila en **`models`** (versión, linaje `parent_version`, métricas, `checksum`, `artifact_format`). El artefacto es el **sobre** de ADR-053 (`artifact_format = envelope_v1`) y `checksum` es su huella SHA-256: la misma que anuncia el OTA y que verifica la cintura.
- El host observa el registry, **descarga** el artefacto y lo empuja por **BLE** a la cintura con el protocolo de ADR-052 (aviso, pedazos, acuses con retoma, huella, conmutación).
- El resultado del despliegue queda en **`model_deployments`** (`active` / `rolled_back`); las imágenes de firmware en **`firmware_images`**.
- **Respaldo.** Los modelos de clase **E/H/W** quedan respaldados como artefacto en el registry. Los de clase **L** no se reentrenan en el worker (sólo calcula la versión 1, ADR-057): su estado adaptado se sube en el **check-in** de cada sesión y se versiona en la DB (§4.1, ADR-043 rev), y en el provisioning siguiente baja a la cintura por el mismo protocolo de OTA. En los dos casos **la DB es la fuente de verdad** y el flash del micro una copia de trabajo descartable: si un micro se rompe o se pierde, se recupera desde la DB.

---

## ADRs relevantes
ADR-006 (Supabase), ADR-007 (modelo de datos en tres capas; capa de series revisada por ADR-044), ADR-008 (retención tiered), ADR-009 (worker de reentrenamiento), ADR-011 rev (ruteo model-agnostic / runtime espejo en el host), ADR-012 (OTA — lado backend), ADR-022 (cuantización int8), ADR-027 + SPEC-09 (config de feedback), ADR-031 (esquema de `feature_vectors`), ADR-032 (RLS y seguridad), ADR-033 (UI de control y dashboard), ADR-034 (`host_type` en la sesión), **ADR-043 rev** (ciclo de vida de la sesión, canal de estado, autoridad del modelo), **ADR-044** (series con particionado nativo), **ADR-045** (migraciones y CI), **ADR-046** (identidad de las series e integridad), **ADR-047** (exposición por la Data API), **ADR-048** (crudo de la cintura en las capturas), **ADR-049** (la sesión ante cortes y reinicios), **ADR-050 a 056** (contratos de interfaz: mensajes, enlace BLE, OTA, artefactos, catálogo, crudo en Parquet y hora UTC), **ADR-057** (arranque de un paciente nuevo), **ADR-058** (FSR en cuentas), **ADR-059** (ajustes del esquema: `create_patient()`, `device_status`, `session_models`), **ADR-061** (registro de la sincronización), **ADR-062** (calibración de dos poses), **ADR-063** (tipo de sujeto y pie de referencia).

## Stack (resumen; detalle en `../stack_tecnologico.md`)
**Supabase** (Postgres 17 + `pg_partman`/`pg_cron` + Storage + Auth) · **CLI de Supabase** + Docker (migraciones) · **pgTAP** + GitHub Actions (CI de la base) · **supabase-py** (worker y host) · **bleak** (BLE del host, mínima) · **protobuf** (mensajes, ADR-050) · **pyarrow** (Parquet, ADR-055) · **FastAPI** (UI de control) · **TensorFlow/Keras + conversor TFLite/LiteRT** (worker) · scikit-learn, numpy/scipy/pandas · framework de dashboard **a definir** (máxima) · stack móvil **a definir** (máxima).

## Diagramas de esta vista
- `../esquema_base_de_datos.mermaid` — modelo entidad-relación.
- `../componentes_backend_app.mermaid` — componentes y flujos del backend/app.
- `../pipeline_sesion.mermaid` — **pipeline de una sesión**, de encendido a cierre (**nuevo** — ADR-043 rev).

## Pendiente de definir / investigar (backlog)
- **CP-06 — Proveedor del worker en la nube** (VPS / contenedor gestionado / instancia con GPU). Se decide al llegar a la máxima.
- **CP-18 — Ratificación del nivel de seguridad/ética** con el comité (consentimiento, anonimización, auditoría, nivel de pairing).
- **Framework del dashboard** y **stack de la app móvil** (ambos, máxima — ADR-033).
- **Salidas clínicas concretas:** dónde se computan WBA/PSV, el modelo de Jung, los Z-scores y los heatmaps (worker vs dashboard).
- **Crear la base remota** (compuerta G1 del plan): el proyecto de Supabase en Postgres 17 y el `db push` desde CI. La cuenta y los secretos los configuran los autores, y tiene que estar **antes de la primera captura**. La base local —migración base, buckets, pgTAP, snapshot y CI— ya está (`src/db/README.md`).
- **CP-32 — Archivo en frío de las series** (máxima): cuándo y cómo se archivan las particiones viejas.
- **CP-20 — Columnas generadas `STORED`** sobre `features` (ADR-031): qué features se materializan depende de que se congele el `feature_set_version` y de qué grafique el dashboard (diferido a la máxima). *(El resto del esquema —RLS + `patient_access`, `sessions.host_type`, `feedback_config`, fases de captura— ya está escrito en `src/db/schema.sql`.)*
