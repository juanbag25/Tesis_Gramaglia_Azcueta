-- Esquema de la base — Sistema de plantillas inteligentes de marcha (post-ACV)
-- Plataforma: Supabase sobre Postgres 17 (ADR-006, ADR-044): series con particionado nativo +
-- pg_partman + pg_cron; object storage para el crudo y los artefactos; auth.
--
-- MIGRACION BASE (ADR-045). Es el diseno de src/db/schema.sql -ADR-044 (particionado), ADR-046
-- (identidad de las series), ADR-047 (grants y RLS), ADR-049 (fin de sesion), ADR-053 (artefactos),
-- ADR-055 (crudo), ADR-056 (hora), ADR-059 (alta de pacientes, modelos por sesion, canal de estado),
-- ADR-061 (registro de la sincronizacion), ADR-062 (calibracion de los FSR) y ADR-063 (tipo de
-- sujeto y pie de referencia)-, mas lo que quedaba para el dia en que se creara la base: los
-- buckets del storage con sus politicas (ADR-055, ADR-059).
--
-- Una migracion aplicada NO se edita: un cambio es una migracion nueva (src/db/README.md). Para
-- leer el esquema vigente, el snapshot generado es src/db/schema.sql.
--
-- Definicion conceptual del backend: docs/arquitectura/vistas/4_vista_backend_app.md.
-- Mapa de entidades: maestro §11. Diagrama ER: docs/arquitectura/esquema_base_de_datos.mermaid.
--
-- El crudo continuo (100 Hz) NO entra a la base: va como Parquet a object storage, un archivo
-- por sesion, equipo y tramo, y se referencia desde raw_blobs (ADR-008, ADR-042, ADR-055).

-- ============================================================
-- Extensiones y esquemas
-- ============================================================
create schema if not exists partman;
create extension if not exists pg_partman with schema partman;  -- particiones por adelantado (ADR-044)
create extension if not exists pg_cron;                         -- mantenimiento programado (ADR-044)

-- Esquema NO expuesto por la Data API: funciones auxiliares de las politicas (ADR-047).
create schema if not exists private;

-- Lo que se cree en public nace sin ningun permiso para los roles de la API (ADR-047), sin depender
-- del valor por omision de la plataforma. Aun con la exposicion automatica apagada, Supabase les
-- deja TRUNCATE, REFERENCES, TRIGGER y MAINTAIN sobre cada tabla nueva, y un TRUNCATE no pasa por
-- la RLS. Alcanza tambien a las particiones que pg_partman crea cada mes.
alter default privileges for role postgres in schema public
  revoke all on tables from anon, authenticated, service_role;
alter default privileges for role postgres in schema public
  revoke all on sequences from anon, authenticated, service_role;
alter default privileges for role postgres in schema public
  revoke all on functions from anon, authenticated, service_role;

-- ============================================================
-- Metadata relacional
-- ============================================================
create table patients (
  id uuid primary key default gen_random_uuid(),
  external_code text unique,            -- codigo anonimo, no PII directa (ADR-032)
  birth_year int,
  sex text,
  -- Tipo de sujeto y lado afectado (ADR-063): los carga la interfaz al dar de alta y se pueden
  -- corregir. healthy = voluntario sano (prueba); affected = paciente, con su lado afectado.
  cohort text not null check (cohort in ('healthy','affected')),
  affected_side text check (affected_side in ('left','right')),
  clinical_notes jsonb,
  created_at timestamptz default now(),
  constraint patients_affected_side_ck check (
    (cohort = 'affected' and affected_side is not null)
    or (cohort = 'healthy' and affected_side is null))
);

create table devices (
  id uuid primary key default gen_random_uuid(),
  role text check (role in ('insole_left','insole_right','waist')),
  -- Identificador unico de la placa (p. ej. el ID unico del RP2350), que el micro reporta al
  -- conectar: es lo que le dice al host que fila es la unidad conectada (ADR-059).
  hw_uid text unique,
  hw_revision text,
  firmware_version text,
  created_at timestamptz default now()
);

-- Fases de captura (ADR-005 rev c):
--   exploratory  = crudo-solo; las features se calculan off-device (Python).
--   operational  = el micro calcula features + se sube crudo (incluye calibracion/baseline).
--   edge         = uso real: features/eventos/scores en vivo + crudo por snippet ante anomalia.
-- host_type es SOLO trazabilidad del dataset: el micro es agnostico al tipo de central (ADR-034).
create table sessions (
  id uuid primary key default gen_random_uuid(),
  patient_id uuid not null references patients(id),
  mode text not null check (mode in ('exploratory','operational','edge')),
  feature_set_version text,
  environment text,                     -- 'lab','clinic','home'
  device_set jsonb,                     -- {left, right, waist device ids}
  host_type text check (host_type in ('laptop','mobile')),
  host_app_version text,
  -- adaptation_enabled: la adaptacion online (clase L) se prende/apaga POR SESION desde la UI
  -- (ADR-043 rev). false = corre congelada en la version vigente y el check-in NO produce version
  -- nueva; true = arranca en N y produce EXACTAMENTE UNA version nueva al cerrar (parent_version=N).
  -- Es lo que habilita la comparacion pareada con y sin adaptacion.
  adaptation_enabled boolean not null default true,
  -- Pie de referencia del emparejado de zancadas (ADR-063, SPEC-05): el lado afectado del
  -- paciente; en los sanos, el izquierdo. El host lo copia al abrir la sesion, para que una
  -- sesion ya grabada no cambie si despues se corrige el dato del paciente.
  reference_foot text not null check (reference_foot in ('left','right')),
  -- Calibracion de los FSR de la sesion (ADR-062), en cuentas del ADC: por pie, el cero (sentado,
  -- pies en el aire) y la carga de pie (parado) de cada FSR y de F_total, los umbrales F_on/F_off
  -- que salen de ahi y los porcentajes usados. La mide la fase 5; el host la escribe al crear la
  -- fila (fase 7).
  fsr_calibration jsonb,
  -- started_at: inicio de la sesion (fase 7 del pipeline, ADR-043 rev). Cada fila de las series
  -- lo copia como session_started_at, que es la clave de particion (ADR-044): no cambia nunca.
  started_at timestamptz not null default now(),
  ended_at timestamptz,
  -- Por que termino la sesion (ADR-049). En la minima un corte de enlace o un reinicio la
  -- cierran; 'unclean' = la cerro el host porque nadie la cerro (apagado sin close()).
  end_reason text check (end_reason in ('normal','link_lost','insole_lost','reboot','unclean')),
  -- Sesion de la que esta es continuacion, tras un corte o un reinicio (ADR-049).
  continues_session_id uuid references sessions(id),
  -- Recta de la hora (ADR-056): utc = clock_t0_utc + (t_device - clock_t0_device) * (1 + clock_drift_ppm/1e6).
  -- t_device es la cuenta en us de la cintura. La ajusta el host intercambiando la hora con la
  -- cintura durante la sesion; aca queda la recta final, para poder rehacer la conversion.
  clock_t0_device bigint,
  clock_t0_utc timestamptz,
  clock_drift_ppm double precision,
  clock_fit_rmse_us real,               -- residuo del ajuste: calidad de la conversion
  -- Config de feedback que se provisiono en la sesion (ADR-059). La FK se agrega despues de crear
  -- feedback_config. Los modelos provisionados van en session_models.
  feedback_config_id uuid,
  notes text,
  -- Ancla de las FK compuestas de las series (ADR-046): una fila no puede declarar el paciente
  -- ni la fecha de otra sesion.
  constraint sessions_id_patient_start_uq unique (id, patient_id, started_at)
);

-- Pertenencia user -> patient -> rol: la base de toda la RLS (ADR-032).
-- Minima: un solo owner (el investigador). Maxima: se suman filas clinician/patient
-- SIN cambiar el esquema. El nivel formal (consentimiento, auditoria) es CP-18.
create table patient_access (
  user_id uuid not null,                        -- auth.users(id)
  patient_id uuid not null references patients(id) on delete cascade,
  role text not null check (role in ('owner','clinician','patient')),
  granted_at timestamptz default now(),
  primary key (user_id, patient_id)
);

-- ============================================================
-- Crudo (referenciado a object storage)
-- ============================================================
-- Un archivo Parquet por sesion, equipo y tramo de unos minutos (ADR-055), en
-- raw/{patient_id}/{session_id}/{equipo}/{kind}/{tramo}.parquet. Volver a subir un tramo no duplica:
-- (session_id, device_id, kind, chunk_index) es unica. kind distingue las muestras del registro
-- de la sincronizacion (beacons recibidos y correcciones aplicadas por cada plantilla — ADR-061).
create table raw_blobs (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references sessions(id),
  device_id uuid not null references devices(id),
  kind text not null default 'samples' check (kind in ('samples','sync')),
  chunk_index int not null,             -- numero de tramo dentro de la sesion, el equipo y el tipo
  storage_url text,                     -- object storage (Parquet)
  format text default 'parquet',
  start_time timestamptz,
  end_time timestamptz,
  n_samples bigint,
  checksum text,                        -- SHA-256 del archivo
  constraint raw_blobs_chunk_uq unique (session_id, device_id, kind, chunk_index)
);

-- ============================================================
-- Registry de modelos (respaldo + ruteo L/E/H/W)
-- ============================================================
create table models (
  id uuid primary key default gen_random_uuid(),
  patient_id uuid references patients(id),   -- null = modelo global: no produce scores (ADR-046)
  algo text,                                 -- 'mahalanobis','dense_ae','lstm_ae','iforest'...
  class text check (class in ('L','E','H','W')),
  inference_target text check (inference_target in ('hub','host','worker')),
  retrain_target text check (retrain_target in ('micro','worker')),
  granularity text check (granularity in ('online','periodic','async')),
  version int,
  parent_version int,
  feature_set_version text,
  artifact_url text,                         -- object storage
  -- Todo artefacto es el sobre de ADR-053: cabecera (tipo, model_id, patient_id, version,
  -- feature_set_version) + contenido segun el algo + SHA-256 al final. Un formato nuevo entra
  -- por migracion.
  artifact_format text check (artifact_format in ('envelope_v1')),
  checksum text,                             -- SHA-256 del sobre: la misma huella en registry, OTA y flash
  metrics jsonb,                             -- {auc, threshold, ...}
  status text check (status in ('active','shadow','archived','rolled_back')),
  -- Sesion que produjo esta version (ADR-059): la de calibracion para la version 1 (ADR-057) o la
  -- sesion adaptada para la N+1 (ADR-043 rev). Null si la entreno el worker con varias sesiones.
  source_session_id uuid references sessions(id),
  created_at timestamptz default now(),
  deployed_at timestamptz,
  -- Una version por (paciente, algoritmo): con una version nueva por sesion adaptada
  -- (ADR-043 rev) la colision deja de ser hipotetica.
  constraint models_patient_algo_version_uq unique (patient_id, algo, version),
  -- Ancla de la FK anomaly_scores (model_id, patient_id) -> models (id, patient_id):
  -- un score no puede calcularse con el modelo de OTRO paciente (ADR-043 rev, ADR-046).
  constraint models_id_patient_uq unique (id, patient_id)
);

-- "La version vigente" de cada detector de un paciente es la unica con status 'active' (ADR-059):
-- es la que se provisiona y la que usa el feedback.
create unique index models_active_uq on models (patient_id, algo) where status = 'active';

create table model_deployments (
  id uuid primary key default gen_random_uuid(),
  model_id uuid references models(id),
  device_id uuid references devices(id),
  deployed_at timestamptz default now(),
  status text check (status in ('active','rolled_back')),
  rolled_back_at timestamptz
);

-- Que modelos se provisionaron en cada sesion (ADR-059). provision() puede llevar varios (p. ej.
-- Mahalanobis como sensor de drift + el detector del feedback). Junto con models.source_session_id
-- es lo que permite saber con que version corrio cada sesion y que sesion produjo cada version:
-- la base de la comparacion con y sin adaptacion (ADR-043 rev).
create table session_models (
  session_id uuid not null references sessions(id),
  model_id uuid not null references models(id),
  primary key (session_id, model_id)
);

create table firmware_images (
  id uuid primary key default gen_random_uuid(),
  version text,
  target_role text check (target_role in ('insole','waist')),
  storage_url text,
  checksum text,                        -- SHA-256 de la imagen; la anuncia y verifica el OTA (ADR-052)
  created_at timestamptz default now()
);

create table retrain_jobs (
  id uuid primary key default gen_random_uuid(),
  trigger text check (trigger in ('drift','schedule','manual')),
  patient_id uuid references patients(id),
  model_in uuid references models(id),
  model_out uuid references models(id),
  status text check (status in ('queued','running','done','failed')),
  worker text,
  started_at timestamptz,
  finished_at timestamptz,
  logs_url text
);

-- ============================================================
-- Configuracion de feedback vibrotactil, por paciente (ADR-027 / SPEC-09)
-- Los valores son empiricos: se fijan con la calibracion y el analisis.
-- El host baja esta config a la cintura por el canal confiable.
-- ============================================================
create table feedback_config (
  id uuid primary key default gen_random_uuid(),
  patient_id uuid not null references patients(id),
  -- Que tipo de detector alimenta la decision ('mahalanobis', 'dense_ae'...): se usa siempre la
  -- version vigente de ese algo para el paciente (ADR-059). No apunta a una version puntual,
  -- porque cada sesion adaptada crea una nueva (ADR-043 rev).
  feedback_source text not null,
  window_strides int,                           -- N de la ventana de zancadas (SPEC-05)
  threshold_mild double precision,              -- T1 banda leve
  threshold_marked double precision,            -- T2 banda marcada
  threshold_risk double precision,              -- T3 banda riesgo (co-anclada a caida)
  intensity_pct int check (intensity_pct between 0 and 100),
  refractory_s int,                             -- alerta escasa: tiempo minimo entre avisos
  hysteresis double precision,
  patterns_enabled jsonb,                       -- {mild:true, marked:true, risk:true}
  active boolean default true,
  created_at timestamptz default now()
);

-- Una sola config vigente por paciente (ADR-059).
create unique index feedback_config_active_uq on feedback_config (patient_id) where active;

-- FK de sessions.feedback_config_id: feedback_config se crea despues de sessions (ADR-059).
alter table sessions
  add constraint sessions_feedback_config_fk foreign key (feedback_config_id) references feedback_config(id);

-- ============================================================
-- Funcion de las politicas (ADR-047). Vive en private, fuera de la Data API, y devuelve los
-- pacientes del usuario. Las politicas la llaman como "patient_id in (select ...)": asi el
-- optimizador la evalua una vez por consulta y no una vez por fila (patron que recomienda
-- Supabase). Reemplaza a la vieja public.has_patient_access().
-- ============================================================
create or replace function private.accessible_patient_ids()
returns setof uuid
language sql
stable
security definer
set search_path = ''
as $$
  select pa.patient_id
  from public.patient_access pa
  where pa.user_id = (select auth.uid());
$$;

-- ============================================================
-- Alta de pacientes (ADR-059). La politica de patients exige que el paciente ya figure en
-- patient_access del usuario, y patient_access solo la escribe service_role: sin esta funcion el
-- host no podria crear pacientes. Crea el paciente y el acceso 'owner' de quien la llama en un
-- solo paso. Esta en public porque el host la llama por la Data API (RPC).
-- ============================================================
-- p_cohort y p_affected_side son lo que pide la interfaz al dar de alta (ADR-063); el CHECK de
-- patients rechaza un afectado sin lado o un sano con lado.
create or replace function public.create_patient(
  p_external_code text,
  p_cohort text,
  p_affected_side text default null,
  p_birth_year int default null,
  p_sex text default null,
  p_clinical_notes jsonb default null
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_id uuid;
begin
  if (select auth.uid()) is null then
    raise exception 'create_patient: hace falta un usuario autenticado';
  end if;
  insert into public.patients (external_code, cohort, affected_side, birth_year, sex, clinical_notes)
  values (p_external_code, p_cohort, p_affected_side, p_birth_year, p_sex, p_clinical_notes)
  returning id into v_id;
  insert into public.patient_access (user_id, patient_id, role)
  values ((select auth.uid()), v_id, 'owner');
  return v_id;
end;
$$;

-- ============================================================
-- Series temporales: particionado nativo (ADR-044) e identidad de borde (ADR-046)
-- ------------------------------------------------------------
-- Clave de particion: session_started_at = sessions.started_at, igual en todas las filas de la
-- sesion. La sesion nunca queda partida, reenviar datos no duplica (la clave no depende de la
-- hora corregida por la sincronizacion) y las FK entre series comparten el valor.
-- Regla de Postgres: toda PK/UNIQUE de una tabla particionada incluye la clave de particion.
--
-- Numeracion en el borde (los contadores arrancan en arm(), SPEC-11):
--   stride_seq : la plantilla, por pie, en cada IC (SPEC-01/02).
--   cycle_seq  : la cintura, al emparejar una zancada izquierda con una derecha (SPEC-05).
-- La ingesta es idempotente: el host escribe con upsert sobre estas claves (ADR-046).
--
-- Toda fila lleva patient_id + session_started_at, y la FK compuesta a sessions garantiza que
-- sean los de su sesion. La RLS filtra por patient_id sin join por fila (ADR-047).
-- ============================================================

-- Zancada = [IC(k), IC(k+1)) de un pie: la unidad alrededor de la que gira el sistema.
create table strides (
  session_id          uuid        not null,
  patient_id          uuid        not null,
  session_started_at  timestamptz not null,
  foot                text        not null check (foot in ('left','right')),
  stride_seq          int         not null,                -- lo asigna la plantilla
  device_id           uuid        references devices(id),  -- plantilla que la detecto
  started_at          timestamptz not null,                -- IC que la abre
  ended_at            timestamptz,                         -- IC siguiente (null hasta conocerlo)
  flags               text[]      not null default '{}',   -- p. ej. IC de baja confianza (SPEC-01/02)
  primary key (session_id, foot, stride_seq, session_started_at),
  foreign key (session_id, patient_id, session_started_at)
    references sessions (id, patient_id, started_at)
) partition by range (session_started_at);

-- Eventos de marcha: IC / MS / TO de cada zancada (ADR-038). MS y TO llevan el stride_seq de su IC.
create table gait_events (
  session_id          uuid        not null,
  patient_id          uuid        not null,
  session_started_at  timestamptz not null,
  foot                text        not null check (foot in ('left','right')),
  stride_seq          int         not null,
  type                text        not null check (type in ('IC','TO','MS')),
  time                timestamptz not null,                -- instante del evento, en UTC (ADR-056)
  t_device            bigint      not null,                -- el mismo instante en la cuenta de la cintura (us): ancla exacta con el crudo
  confidence          real,
  flags               text[]      not null default '{}',   -- p. ej. 'no_crossover' en MS (ADR-038)
  primary key (session_id, foot, stride_seq, type, session_started_at),
  foreign key (session_id, foot, stride_seq, session_started_at)
    references strides (session_id, foot, stride_seq, session_started_at),
  foreign key (session_id, patient_id, session_started_at)
    references sessions (id, patient_id, started_at)
) partition by range (session_started_at);

-- Un vector por zancada (scope left/right) o por ciclo bilateral (scope bilateral):
-- unit_seq = stride_seq (por pie) o cycle_seq (bilateral). El bilateral guarda ademas el par de
-- zancadas que cerro el ciclo. features_source distingue el vector del micro del recalculado
-- off-device (ADR-036): en la fase operativa conviven los dos para la misma unidad.
create table feature_vectors (
  session_id          uuid        not null,
  patient_id          uuid        not null,
  session_started_at  timestamptz not null,
  scope               text        not null check (scope in ('left','right','bilateral')),
  unit_seq            int         not null,
  left_stride_seq     int,
  right_stride_seq    int,
  -- Columnas constantes: existen solo para que cada FK apunte a la zancada del pie correcto.
  left_foot           text        not null default 'left'  check (left_foot  = 'left'),
  right_foot          text        not null default 'right' check (right_foot = 'right'),
  features_source     text        not null check (features_source in ('device','offline')),
  feature_set_version text        not null,
  time                timestamptz not null,                -- cierre de la zancada o del ciclo
  features            jsonb       not null,                -- {feature: valor} (ADR-031)
  flags               text[]      not null default '{}',   -- features marcadas (SPEC-02)
  primary key (session_id, scope, unit_seq, features_source, feature_set_version, session_started_at),
  constraint feature_vectors_scope_ck check (
       (scope = 'left'      and left_stride_seq  = unit_seq and right_stride_seq is null)
    or (scope = 'right'     and right_stride_seq = unit_seq and left_stride_seq  is null)
    or (scope = 'bilateral' and left_stride_seq is not null and right_stride_seq is not null)
  ),
  -- Con MATCH SIMPLE (el default), una FK con alguna columna nula no se chequea: el vector de
  -- un pie solo verifica la zancada de ese pie; el bilateral verifica las dos.
  foreign key (session_id, left_foot, left_stride_seq, session_started_at)
    references strides (session_id, foot, stride_seq, session_started_at),
  foreign key (session_id, right_foot, right_stride_seq, session_started_at)
    references strides (session_id, foot, stride_seq, session_started_at),
  foreign key (session_id, patient_id, session_started_at)
    references sessions (id, patient_id, started_at)
) partition by range (session_started_at);

-- PENDIENTE (ADR-031 / CP-20): columnas generadas STORED + indices de expresion sobre
-- las features "calientes" del dashboard. No se pueden fijar todavia: dependen de que se
-- congele el feature_set_version y de que exista el dashboard (diferido a la maxima, ADR-033).

-- Un score por unidad evaluada y por modelo: se identifica igual que el vector que lo disparo
-- (scope + unit_seq), mas el modelo (ADR-046). La FK (model_id, patient_id) impide guardar el
-- score de un paciente calculado con el modelo de otro (ADR-043 rev); como patient_id es
-- obligatorio, un modelo global no puede dejar scores.
create table anomaly_scores (
  session_id          uuid        not null,
  patient_id          uuid        not null,
  session_started_at  timestamptz not null,
  model_id            uuid        not null,
  scope               text        not null check (scope in ('left','right','bilateral')),
  unit_seq            int         not null,
  time                timestamptz not null,
  window_strides      int,                                 -- N de la ventana evaluada (SPEC-05/09)
  score               double precision not null,
  threshold           double precision,
  is_anomaly          boolean,
  drift_metric        double precision,
  primary key (session_id, model_id, scope, unit_seq, session_started_at),
  foreign key (model_id, patient_id) references models (id, patient_id),
  foreign key (session_id, patient_id, session_started_at)
    references sessions (id, patient_id, started_at)
) partition by range (session_started_at);

-- Crudo puntual retenido ante anomalia (modo edge): FK real al score que lo pidio (ADR-046).
-- No se particiona: una fila por anomalia, volumen bajo.
create table anomaly_raw_snippets (
  id                  uuid primary key default gen_random_uuid(),
  session_id          uuid        not null,
  patient_id          uuid        not null,
  session_started_at  timestamptz not null,
  model_id            uuid        not null,
  scope               text        not null,
  unit_seq            int         not null,
  device_id           uuid        references devices(id),  -- plantilla de la que vino el crudo
  storage_url         text,
  start_time          timestamptz,
  end_time            timestamptz,
  foreign key (session_id, model_id, scope, unit_seq, session_started_at)
    references anomaly_scores (session_id, model_id, scope, unit_seq, session_started_at),
  foreign key (session_id, patient_id, session_started_at)
    references sessions (id, patient_id, started_at)
);

-- Canal de estado guardado (ADR-059): cada 1-2 s, por equipo, lo que publica la cintura (ADR-043
-- rev). Es la evidencia de la calidad de cada captura: explica despues una sesion rara (un IMU que
-- se calento, un tramo con perdidas, un reset) y da datos para CP-25 y CP-28 durante la sesion. Se guarda
-- desde que existe la fila de sessions (fase 7): lo de las fases 1-6 (warm-up, gate) se ve en el panel. Particionada como
-- las series (ADR-044); el host escribe con upsert sobre la clave.
create table device_status (
  session_id          uuid        not null,
  patient_id          uuid        not null,
  session_started_at  timestamptz not null,
  device_role         text        not null check (device_role in ('insole_left','insole_right','waist')),
  t_device            bigint      not null,                -- cuenta de la cintura (us) del reporte
  time                timestamptz not null,                -- el mismo instante en UTC (ADR-056)
  battery_mv          int,                                 -- tension de la celda (VSYS)
  imu_temp_c          real,                                -- sensor de temperatura del IMU
  uptime_s            int,                                 -- una caida delata un reset
  packets_lost        int,                                 -- acumulado de la sesion, derivado del seq
  sync_error_us       real,                                -- error estimado de la sincronizacion (plantillas)
  primary key (session_id, device_role, t_device, session_started_at),
  foreign key (session_id, patient_id, session_started_at)
    references sessions (id, patient_id, started_at)
) partition by range (session_started_at);

-- ============================================================
-- Indices (en las tablas particionadas se propagan solos a cada particion)
-- ============================================================
-- La RLS filtra por patient_id: tiene que encabezar un indice (ADR-047).
create index on strides              (patient_id, session_started_at);
create index on gait_events          (patient_id, session_started_at);
create index on feature_vectors      (patient_id, session_started_at);
create index on anomaly_scores       (patient_id, session_started_at);
create index on device_status        (patient_id, session_started_at);
create index on anomaly_raw_snippets (patient_id);
create index on sessions             (patient_id, started_at desc);
-- Pares de paridad device/offline de una sesion (ADR-036).
create index on feature_vectors      (session_id, features_source, time);

-- ============================================================
-- Particiones (ADR-044): pg_partman crea las mensuales por adelantado y una default.
-- ============================================================
select partman.create_parent(
  p_parent_table := 'public.strides',
  p_control      := 'session_started_at',
  p_type         := 'range',
  p_interval     := '1 month',
  p_premake      := 4
);
select partman.create_parent(
  p_parent_table := 'public.gait_events',
  p_control      := 'session_started_at',
  p_type         := 'range',
  p_interval     := '1 month',
  p_premake      := 4
);
select partman.create_parent(
  p_parent_table := 'public.feature_vectors',
  p_control      := 'session_started_at',
  p_type         := 'range',
  p_interval     := '1 month',
  p_premake      := 4
);
select partman.create_parent(
  p_parent_table := 'public.anomaly_scores',
  p_control      := 'session_started_at',
  p_type         := 'range',
  p_interval     := '1 month',
  p_premake      := 4
);
select partman.create_parent(
  p_parent_table := 'public.device_status',
  p_control      := 'session_started_at',
  p_type         := 'range',
  p_interval     := '1 month',
  p_premake      := 4
);

-- Por omision pg_partman solo agrega meses a las tablas que recibieron datos. Aca algunas van a
-- estar vacias mucho tiempo (anomaly_scores, hasta que haya modelos) y puede haber meses sin
-- capturas: sin esto se terminan los meses creados por adelantado, la sesion siguiente cae en la
-- particion default y el mantenimiento falla, porque el mes nuevo se superpone con esas filas.
update partman.part_config
   set infinite_time_partitions = true
 where parent_table in ('public.strides', 'public.gait_events', 'public.feature_vectors',
                        'public.anomaly_scores', 'public.device_status');

-- Cierra las particiones hijas (ADR-047): RLS habilitado y sin grants para los roles de la API.
-- Todo acceso pasa por la tabla madre, que es la que tiene las politicas: una particion nombrada
-- en forma directa se chequea sola. Corre despues de cada mantenimiento de pg_partman.
create or replace function private.secure_partitions()
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  part regclass;
begin
  for part in
    select i.inhrelid::regclass
    from pg_catalog.pg_inherits i
    join pg_catalog.pg_class madre on madre.oid = i.inhparent
    join pg_catalog.pg_namespace n on n.oid = madre.relnamespace
    where n.nspname = 'public'
      and madre.relname in ('strides', 'gait_events', 'feature_vectors', 'anomaly_scores', 'device_status')
  loop
    execute format('alter table %s enable row level security', part);
    execute format('revoke all on table %s from anon, authenticated', part);
  end loop;
end;
$$;

-- ============================================================
-- Grants explicitos (ADR-047). Supabase ya no expone tablas nuevas por defecto: lo que no
-- tiene grant no existe para la Data API. Los grants deciden QUE TABLAS; la RLS, QUE FILAS.
--   anon          -> nada.
--   authenticated -> lo que escribe el host (JWT del investigador, ADR-032); no borra nada.
--   service_role  -> todo (el worker; saltea la RLS por diseno).
-- Sobre las tablas particionadas, el grant es sobre la madre: las particiones no lo heredan.
-- ============================================================
grant select, insert, update on
  sessions, devices, models, model_deployments, feedback_config,
  strides, gait_events, feature_vectors, anomaly_scores, device_status
  to authenticated;
-- patients: el alta va por public.create_patient() (ADR-059), no por INSERT directo.
grant select, update on patients to authenticated;
grant select, insert, update on raw_blobs, anomaly_raw_snippets, retrain_jobs to authenticated;
grant select, insert on session_models to authenticated;
grant select on firmware_images, patient_access to authenticated;

grant select, insert, update, delete on
  patients, devices, sessions, patient_access, raw_blobs, anomaly_raw_snippets,
  models, model_deployments, session_models, firmware_images, retrain_jobs, feedback_config,
  strides, gait_events, feature_vectors, anomaly_scores, device_status
  to service_role;

revoke all on function private.accessible_patient_ids() from public, anon;
revoke all on function private.secure_partitions() from public, anon, authenticated;
grant usage on schema private to authenticated;
grant execute on function private.accessible_patient_ids() to authenticated;
-- Las funciones de Postgres se crean ejecutables por PUBLIC: se cierra y se abre solo al host.
revoke all on function public.create_patient(text, text, text, int, text, jsonb) from public, anon;
grant execute on function public.create_patient(text, text, text, int, text, jsonb) to authenticated;

-- ============================================================
-- RLS en TODAS las tablas expuestas (ADR-032 + ADR-047)
-- ============================================================
alter table patients             enable row level security;
alter table devices              enable row level security;
alter table sessions             enable row level security;
alter table patient_access       enable row level security;
alter table raw_blobs            enable row level security;
alter table anomaly_raw_snippets enable row level security;
alter table models               enable row level security;
alter table model_deployments    enable row level security;
alter table firmware_images      enable row level security;
alter table retrain_jobs         enable row level security;
alter table feedback_config      enable row level security;
alter table strides              enable row level security;
alter table gait_events          enable row level security;
alter table feature_vectors      enable row level security;
alter table anomaly_scores       enable row level security;
alter table device_status        enable row level security;
alter table session_models       enable row level security;

-- Datos de pacientes: filtro directo por patient_id (indexado).
create policy p_patients on patients
  for all to authenticated using (id in (select private.accessible_patient_ids()));

create policy p_sessions on sessions
  for all to authenticated using (patient_id in (select private.accessible_patient_ids()));

create policy p_feedback_config on feedback_config
  for all to authenticated using (patient_id in (select private.accessible_patient_ids()));

create policy p_retrain_jobs on retrain_jobs
  for all to authenticated using (patient_id in (select private.accessible_patient_ids()));

create policy p_strides on strides
  for all to authenticated using (patient_id in (select private.accessible_patient_ids()));

create policy p_gait_events on gait_events
  for all to authenticated using (patient_id in (select private.accessible_patient_ids()));

create policy p_feature_vectors on feature_vectors
  for all to authenticated using (patient_id in (select private.accessible_patient_ids()));

create policy p_anomaly_scores on anomaly_scores
  for all to authenticated using (patient_id in (select private.accessible_patient_ids()));

create policy p_anomaly_raw_snippets on anomaly_raw_snippets
  for all to authenticated using (patient_id in (select private.accessible_patient_ids()));

create policy p_device_status on device_status
  for all to authenticated using (patient_id in (select private.accessible_patient_ids()));

-- raw_blobs y session_models llegan al paciente por la sesion, que ya filtra con su propia RLS.
create policy p_raw_blobs on raw_blobs
  for all to authenticated using (session_id in (select s.id from public.sessions s));

create policy p_session_models on session_models
  for all to authenticated using (session_id in (select s.id from public.sessions s));

-- models: los globales (patient_id nulo) se leen; se escriben solo los de pacientes propios.
create policy p_models_read on models
  for select to authenticated
  using (patient_id is null or patient_id in (select private.accessible_patient_ids()));
create policy p_models_insert on models
  for insert to authenticated
  with check (patient_id in (select private.accessible_patient_ids()));
create policy p_models_update on models
  for update to authenticated
  using (patient_id in (select private.accessible_patient_ids()))
  with check (patient_id in (select private.accessible_patient_ids()));

-- Tablas sin datos de pacientes: igual con RLS, para que nada quede abierto por omision (ADR-047).
create policy p_devices on devices
  for all to authenticated using (true) with check (true);

create policy p_firmware_images on firmware_images     -- la escribe solo service_role (OTA)
  for select to authenticated using (true);

create policy p_model_deployments on model_deployments  -- models ya filtra con su propia RLS
  for all to authenticated using (model_id in (select m.id from public.models m));

-- Cada usuario ve sus propias concesiones; otorgarlas es tarea del service_role.
create policy p_patient_access on patient_access
  for select to authenticated using (user_id = (select auth.uid()));

-- Al reasignar la cintura a otro paciente se borran bonds + datos del equipo (ADR-028 / ADR-032);
-- el mecanismo en la minima es el provisioning (fase 3 del pipeline de sesion, ADR-043 rev): si cambio el paciente, wipe_raw_buffers (SPEC-11).

-- ============================================================
-- Storage: tres buckets privados (ADR-055, ADR-059) con las reglas de las tablas (ADR-032, ADR-047)
--   raw      : crudo en Parquet, raw/{patient_id}/{session_id}/{equipo}/{kind}/{tramo}.parquet
--   models   : artefactos del registry (el sobre de ADR-053), models/{patient_id}/...
--   firmware : imagenes que viajan por OTA (ADR-052)
-- anon, nada. authenticated entra a los archivos de sus pacientes -la primera carpeta del nombre es
-- el patient_id- y no borra. El worker usa service_role, que saltea la RLS.
-- ============================================================
insert into storage.buckets (id, name, public) values
  ('raw', 'raw', false),
  ('models', 'models', false),
  ('firmware', 'firmware', false);

create policy p_raw_files_read on storage.objects
  for select to authenticated
  using (bucket_id = 'raw'
         and (storage.foldername(name))[1] in (select p::text from private.accessible_patient_ids() p));
create policy p_raw_files_insert on storage.objects
  for insert to authenticated
  with check (bucket_id = 'raw'
              and (storage.foldername(name))[1] in (select p::text from private.accessible_patient_ids() p));
-- Volver a subir un tramo lo reemplaza, no lo duplica (ADR-055).
create policy p_raw_files_update on storage.objects
  for update to authenticated
  using (bucket_id = 'raw'
         and (storage.foldername(name))[1] in (select p::text from private.accessible_patient_ids() p))
  with check (bucket_id = 'raw'
              and (storage.foldername(name))[1] in (select p::text from private.accessible_patient_ids() p));

-- Sin UPDATE: un artefacto publicado no cambia, su huella es la del registry (ADR-053).
create policy p_model_files_read on storage.objects
  for select to authenticated
  using (bucket_id = 'models'
         and (storage.foldername(name))[1] in (select p::text from private.accessible_patient_ids() p));
create policy p_model_files_insert on storage.objects
  for insert to authenticated
  with check (bucket_id = 'models'
              and (storage.foldername(name))[1] in (select p::text from private.accessible_patient_ids() p));

-- Como la tabla firmware_images: se lee; la escribe solo service_role.
create policy p_firmware_files_read on storage.objects
  for select to authenticated
  using (bucket_id = 'firmware');

-- ============================================================
-- Mantenimiento diario (ADR-044): particiones nuevas y, despues, cerrarlas (ADR-047).
-- ============================================================
select private.secure_partitions();   -- cierra las que acaba de crear create_parent
select cron.schedule('partman-maintenance', '0 3 * * *', $$call partman.run_maintenance_proc()$$);
select cron.schedule('secure-partitions',   '30 3 * * *', $$select private.secure_partitions()$$);
