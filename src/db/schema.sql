-- GENERADO: no editar a mano (ADR-045).
--
-- Foto del esquema que arman las migraciones de src/db/supabase/migrations/, para leerlo de un
-- vistazo. La regenera `uv run src/db/scripts/db.py snapshot`, y CI falla si no coincide con las
-- migraciones. Para cambiar el esquema se agrega una migracion (src/db/README.md).
--
-- Lo que no aparece aca esta en las migraciones, junto con los comentarios que explican cada tabla:
-- las particiones de cada mes (sus nombres dependen de la fecha), las extensiones, la configuracion
-- de pg_partman, los trabajos de pg_cron y los buckets del storage con sus politicas.


CREATE SCHEMA IF NOT EXISTS private;
CREATE SCHEMA IF NOT EXISTS public;

COMMENT ON SCHEMA public IS 'standard public schema';

CREATE OR REPLACE FUNCTION private.accessible_patient_ids() RETURNS SETOF uuid
    LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path TO ''
    AS $$
  select pa.patient_id
  from public.patient_access pa
  where pa.user_id = (select auth.uid());
$$;

CREATE OR REPLACE FUNCTION private.secure_partitions() RETURNS void
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO ''
    AS $$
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

CREATE OR REPLACE FUNCTION public.create_patient(p_external_code text, p_cohort text, p_affected_side text DEFAULT NULL::text, p_birth_year integer DEFAULT NULL::integer, p_sex text DEFAULT NULL::text, p_clinical_notes jsonb DEFAULT NULL::jsonb) RETURNS uuid
    LANGUAGE plpgsql SECURITY DEFINER
    SET search_path TO ''
    AS $$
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

CREATE TABLE IF NOT EXISTS public.anomaly_raw_snippets (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    session_id uuid NOT NULL,
    patient_id uuid NOT NULL,
    session_started_at timestamp with time zone NOT NULL,
    model_id uuid NOT NULL,
    scope text NOT NULL,
    unit_seq integer NOT NULL,
    device_id uuid,
    storage_url text,
    start_time timestamp with time zone,
    end_time timestamp with time zone
);

CREATE TABLE IF NOT EXISTS public.anomaly_scores (
    session_id uuid NOT NULL,
    patient_id uuid NOT NULL,
    session_started_at timestamp with time zone NOT NULL,
    model_id uuid NOT NULL,
    scope text NOT NULL,
    unit_seq integer NOT NULL,
    time timestamp with time zone NOT NULL,
    window_strides integer,
    score double precision NOT NULL,
    threshold double precision,
    is_anomaly boolean,
    drift_metric double precision,
    CONSTRAINT anomaly_scores_scope_check CHECK ((scope = ANY (ARRAY['left'::text, 'right'::text, 'bilateral'::text])))
)
PARTITION BY RANGE (session_started_at);

CREATE TABLE IF NOT EXISTS public.device_status (
    session_id uuid NOT NULL,
    patient_id uuid NOT NULL,
    session_started_at timestamp with time zone NOT NULL,
    device_role text NOT NULL,
    t_device bigint NOT NULL,
    time timestamp with time zone NOT NULL,
    battery_mv integer,
    imu_temp_c real,
    uptime_s integer,
    packets_lost integer,
    sync_error_us real,
    CONSTRAINT device_status_device_role_check CHECK ((device_role = ANY (ARRAY['insole_left'::text, 'insole_right'::text, 'waist'::text])))
)
PARTITION BY RANGE (session_started_at);

CREATE TABLE IF NOT EXISTS public.devices (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    role text,
    hw_uid text,
    hw_revision text,
    firmware_version text,
    created_at timestamp with time zone DEFAULT now(),
    CONSTRAINT devices_role_check CHECK ((role = ANY (ARRAY['insole_left'::text, 'insole_right'::text, 'waist'::text])))
);

CREATE TABLE IF NOT EXISTS public.feature_vectors (
    session_id uuid NOT NULL,
    patient_id uuid NOT NULL,
    session_started_at timestamp with time zone NOT NULL,
    scope text NOT NULL,
    unit_seq integer NOT NULL,
    left_stride_seq integer,
    right_stride_seq integer,
    left_foot text DEFAULT 'left'::text NOT NULL,
    right_foot text DEFAULT 'right'::text NOT NULL,
    features_source text NOT NULL,
    feature_set_version text NOT NULL,
    time timestamp with time zone NOT NULL,
    features jsonb NOT NULL,
    flags text[] DEFAULT '{}'::text[] NOT NULL,
    CONSTRAINT feature_vectors_features_source_check CHECK ((features_source = ANY (ARRAY['device'::text, 'offline'::text]))),
    CONSTRAINT feature_vectors_left_foot_check CHECK ((left_foot = 'left'::text)),
    CONSTRAINT feature_vectors_right_foot_check CHECK ((right_foot = 'right'::text)),
    CONSTRAINT feature_vectors_scope_check CHECK ((scope = ANY (ARRAY['left'::text, 'right'::text, 'bilateral'::text]))),
    CONSTRAINT feature_vectors_scope_ck CHECK ((((scope = 'left'::text) AND (left_stride_seq = unit_seq) AND (right_stride_seq IS NULL)) OR ((scope = 'right'::text) AND (right_stride_seq = unit_seq) AND (left_stride_seq IS NULL)) OR ((scope = 'bilateral'::text) AND (left_stride_seq IS NOT NULL) AND (right_stride_seq IS NOT NULL))))
)
PARTITION BY RANGE (session_started_at);

CREATE TABLE IF NOT EXISTS public.feedback_config (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    patient_id uuid NOT NULL,
    feedback_source text NOT NULL,
    window_strides integer,
    threshold_mild double precision,
    threshold_marked double precision,
    threshold_risk double precision,
    intensity_pct integer,
    refractory_s integer,
    hysteresis double precision,
    patterns_enabled jsonb,
    active boolean DEFAULT true,
    created_at timestamp with time zone DEFAULT now(),
    CONSTRAINT feedback_config_intensity_pct_check CHECK (((intensity_pct >= 0) AND (intensity_pct <= 100)))
);

CREATE TABLE IF NOT EXISTS public.firmware_images (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    version text,
    target_role text,
    storage_url text,
    checksum text,
    created_at timestamp with time zone DEFAULT now(),
    CONSTRAINT firmware_images_target_role_check CHECK ((target_role = ANY (ARRAY['insole'::text, 'waist'::text])))
);

CREATE TABLE IF NOT EXISTS public.gait_events (
    session_id uuid NOT NULL,
    patient_id uuid NOT NULL,
    session_started_at timestamp with time zone NOT NULL,
    foot text NOT NULL,
    stride_seq integer NOT NULL,
    type text NOT NULL,
    time timestamp with time zone NOT NULL,
    t_device bigint NOT NULL,
    confidence real,
    flags text[] DEFAULT '{}'::text[] NOT NULL,
    CONSTRAINT gait_events_foot_check CHECK ((foot = ANY (ARRAY['left'::text, 'right'::text]))),
    CONSTRAINT gait_events_type_check CHECK ((type = ANY (ARRAY['IC'::text, 'TO'::text, 'MS'::text])))
)
PARTITION BY RANGE (session_started_at);

CREATE TABLE IF NOT EXISTS public.model_deployments (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    model_id uuid,
    device_id uuid,
    deployed_at timestamp with time zone DEFAULT now(),
    status text,
    rolled_back_at timestamp with time zone,
    CONSTRAINT model_deployments_status_check CHECK ((status = ANY (ARRAY['active'::text, 'rolled_back'::text])))
);

CREATE TABLE IF NOT EXISTS public.models (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    patient_id uuid,
    algo text,
    class text,
    inference_target text,
    retrain_target text,
    granularity text,
    version integer,
    parent_version integer,
    feature_set_version text,
    artifact_url text,
    artifact_format text,
    checksum text,
    metrics jsonb,
    status text,
    source_session_id uuid,
    created_at timestamp with time zone DEFAULT now(),
    deployed_at timestamp with time zone,
    CONSTRAINT models_artifact_format_check CHECK ((artifact_format = 'envelope_v1'::text)),
    CONSTRAINT models_class_check CHECK ((class = ANY (ARRAY['L'::text, 'E'::text, 'H'::text, 'W'::text]))),
    CONSTRAINT models_granularity_check CHECK ((granularity = ANY (ARRAY['online'::text, 'periodic'::text, 'async'::text]))),
    CONSTRAINT models_inference_target_check CHECK ((inference_target = ANY (ARRAY['hub'::text, 'host'::text, 'worker'::text]))),
    CONSTRAINT models_retrain_target_check CHECK ((retrain_target = ANY (ARRAY['micro'::text, 'worker'::text]))),
    CONSTRAINT models_status_check CHECK ((status = ANY (ARRAY['active'::text, 'shadow'::text, 'archived'::text, 'rolled_back'::text])))
);

CREATE TABLE IF NOT EXISTS public.patient_access (
    user_id uuid NOT NULL,
    patient_id uuid NOT NULL,
    role text NOT NULL,
    granted_at timestamp with time zone DEFAULT now(),
    CONSTRAINT patient_access_role_check CHECK ((role = ANY (ARRAY['owner'::text, 'clinician'::text, 'patient'::text])))
);

CREATE TABLE IF NOT EXISTS public.patients (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    external_code text,
    birth_year integer,
    sex text,
    cohort text NOT NULL,
    affected_side text,
    clinical_notes jsonb,
    created_at timestamp with time zone DEFAULT now(),
    CONSTRAINT patients_affected_side_check CHECK ((affected_side = ANY (ARRAY['left'::text, 'right'::text]))),
    CONSTRAINT patients_affected_side_ck CHECK ((((cohort = 'affected'::text) AND (affected_side IS NOT NULL)) OR ((cohort = 'healthy'::text) AND (affected_side IS NULL)))),
    CONSTRAINT patients_cohort_check CHECK ((cohort = ANY (ARRAY['healthy'::text, 'affected'::text])))
);

CREATE TABLE IF NOT EXISTS public.raw_blobs (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    session_id uuid NOT NULL,
    device_id uuid NOT NULL,
    kind text DEFAULT 'samples'::text NOT NULL,
    chunk_index integer NOT NULL,
    storage_url text,
    format text DEFAULT 'parquet'::text,
    start_time timestamp with time zone,
    end_time timestamp with time zone,
    n_samples bigint,
    checksum text,
    CONSTRAINT raw_blobs_kind_check CHECK ((kind = ANY (ARRAY['samples'::text, 'sync'::text])))
);

CREATE TABLE IF NOT EXISTS public.retrain_jobs (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    trigger text,
    patient_id uuid,
    model_in uuid,
    model_out uuid,
    status text,
    worker text,
    started_at timestamp with time zone,
    finished_at timestamp with time zone,
    logs_url text,
    CONSTRAINT retrain_jobs_status_check CHECK ((status = ANY (ARRAY['queued'::text, 'running'::text, 'done'::text, 'failed'::text]))),
    CONSTRAINT retrain_jobs_trigger_check CHECK ((trigger = ANY (ARRAY['drift'::text, 'schedule'::text, 'manual'::text])))
);

CREATE TABLE IF NOT EXISTS public.session_models (
    session_id uuid NOT NULL,
    model_id uuid NOT NULL
);

CREATE TABLE IF NOT EXISTS public.sessions (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    patient_id uuid NOT NULL,
    mode text NOT NULL,
    feature_set_version text,
    environment text,
    device_set jsonb,
    host_type text,
    host_app_version text,
    adaptation_enabled boolean DEFAULT true NOT NULL,
    reference_foot text NOT NULL,
    fsr_calibration jsonb,
    started_at timestamp with time zone DEFAULT now() NOT NULL,
    ended_at timestamp with time zone,
    end_reason text,
    continues_session_id uuid,
    clock_t0_device bigint,
    clock_t0_utc timestamp with time zone,
    clock_drift_ppm double precision,
    clock_fit_rmse_us real,
    feedback_config_id uuid,
    notes text,
    CONSTRAINT sessions_end_reason_check CHECK ((end_reason = ANY (ARRAY['normal'::text, 'link_lost'::text, 'insole_lost'::text, 'reboot'::text, 'unclean'::text]))),
    CONSTRAINT sessions_host_type_check CHECK ((host_type = ANY (ARRAY['laptop'::text, 'mobile'::text]))),
    CONSTRAINT sessions_mode_check CHECK ((mode = ANY (ARRAY['exploratory'::text, 'operational'::text, 'edge'::text]))),
    CONSTRAINT sessions_reference_foot_check CHECK ((reference_foot = ANY (ARRAY['left'::text, 'right'::text])))
);

CREATE TABLE IF NOT EXISTS public.strides (
    session_id uuid NOT NULL,
    patient_id uuid NOT NULL,
    session_started_at timestamp with time zone NOT NULL,
    foot text NOT NULL,
    stride_seq integer NOT NULL,
    device_id uuid,
    started_at timestamp with time zone NOT NULL,
    ended_at timestamp with time zone,
    flags text[] DEFAULT '{}'::text[] NOT NULL,
    CONSTRAINT strides_foot_check CHECK ((foot = ANY (ARRAY['left'::text, 'right'::text])))
)
PARTITION BY RANGE (session_started_at);

ALTER TABLE ONLY public.anomaly_raw_snippets
    ADD CONSTRAINT anomaly_raw_snippets_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.anomaly_scores
    ADD CONSTRAINT anomaly_scores_pkey PRIMARY KEY (session_id, model_id, scope, unit_seq, session_started_at);

ALTER TABLE ONLY public.device_status
    ADD CONSTRAINT device_status_pkey PRIMARY KEY (session_id, device_role, t_device, session_started_at);

ALTER TABLE ONLY public.devices
    ADD CONSTRAINT devices_hw_uid_key UNIQUE (hw_uid);

ALTER TABLE ONLY public.devices
    ADD CONSTRAINT devices_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.feature_vectors
    ADD CONSTRAINT feature_vectors_pkey PRIMARY KEY (session_id, scope, unit_seq, features_source, feature_set_version, session_started_at);

ALTER TABLE ONLY public.feedback_config
    ADD CONSTRAINT feedback_config_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.firmware_images
    ADD CONSTRAINT firmware_images_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.gait_events
    ADD CONSTRAINT gait_events_pkey PRIMARY KEY (session_id, foot, stride_seq, type, session_started_at);

ALTER TABLE ONLY public.model_deployments
    ADD CONSTRAINT model_deployments_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.models
    ADD CONSTRAINT models_id_patient_uq UNIQUE (id, patient_id);

ALTER TABLE ONLY public.models
    ADD CONSTRAINT models_patient_algo_version_uq UNIQUE (patient_id, algo, version);

ALTER TABLE ONLY public.models
    ADD CONSTRAINT models_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.patient_access
    ADD CONSTRAINT patient_access_pkey PRIMARY KEY (user_id, patient_id);

ALTER TABLE ONLY public.patients
    ADD CONSTRAINT patients_external_code_key UNIQUE (external_code);

ALTER TABLE ONLY public.patients
    ADD CONSTRAINT patients_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.raw_blobs
    ADD CONSTRAINT raw_blobs_chunk_uq UNIQUE (session_id, device_id, kind, chunk_index);

ALTER TABLE ONLY public.raw_blobs
    ADD CONSTRAINT raw_blobs_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.retrain_jobs
    ADD CONSTRAINT retrain_jobs_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.session_models
    ADD CONSTRAINT session_models_pkey PRIMARY KEY (session_id, model_id);

ALTER TABLE ONLY public.sessions
    ADD CONSTRAINT sessions_id_patient_start_uq UNIQUE (id, patient_id, started_at);

ALTER TABLE ONLY public.sessions
    ADD CONSTRAINT sessions_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.strides
    ADD CONSTRAINT strides_pkey PRIMARY KEY (session_id, foot, stride_seq, session_started_at);

CREATE INDEX anomaly_raw_snippets_patient_id_idx ON public.anomaly_raw_snippets USING btree (patient_id);
CREATE INDEX anomaly_scores_patient_id_session_started_at_idx ON ONLY public.anomaly_scores USING btree (patient_id, session_started_at);
CREATE INDEX device_status_patient_id_session_started_at_idx ON ONLY public.device_status USING btree (patient_id, session_started_at);
CREATE INDEX feature_vectors_patient_id_session_started_at_idx ON ONLY public.feature_vectors USING btree (patient_id, session_started_at);
CREATE INDEX feature_vectors_session_id_features_source_time_idx ON ONLY public.feature_vectors USING btree (session_id, features_source, time);
CREATE UNIQUE INDEX feedback_config_active_uq ON public.feedback_config USING btree (patient_id) WHERE active;
CREATE INDEX gait_events_patient_id_session_started_at_idx ON ONLY public.gait_events USING btree (patient_id, session_started_at);
CREATE UNIQUE INDEX models_active_uq ON public.models USING btree (patient_id, algo) WHERE (status = 'active'::text);
CREATE INDEX sessions_patient_id_started_at_idx ON public.sessions USING btree (patient_id, started_at DESC);
CREATE INDEX strides_patient_id_session_started_at_idx ON ONLY public.strides USING btree (patient_id, session_started_at);

ALTER TABLE ONLY public.anomaly_raw_snippets
    ADD CONSTRAINT anomaly_raw_snippets_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id);

ALTER TABLE ONLY public.anomaly_raw_snippets
    ADD CONSTRAINT anomaly_raw_snippets_session_id_model_id_scope_unit_seq_se_fkey FOREIGN KEY (session_id, model_id, scope, unit_seq, session_started_at) REFERENCES public.anomaly_scores(session_id, model_id, scope, unit_seq, session_started_at);

ALTER TABLE ONLY public.anomaly_raw_snippets
    ADD CONSTRAINT anomaly_raw_snippets_session_id_patient_id_session_started_fkey FOREIGN KEY (session_id, patient_id, session_started_at) REFERENCES public.sessions(id, patient_id, started_at);

ALTER TABLE public.anomaly_scores
    ADD CONSTRAINT anomaly_scores_model_id_patient_id_fkey FOREIGN KEY (model_id, patient_id) REFERENCES public.models(id, patient_id);

ALTER TABLE public.anomaly_scores
    ADD CONSTRAINT anomaly_scores_session_id_patient_id_session_started_at_fkey FOREIGN KEY (session_id, patient_id, session_started_at) REFERENCES public.sessions(id, patient_id, started_at);

ALTER TABLE public.device_status
    ADD CONSTRAINT device_status_session_id_patient_id_session_started_at_fkey FOREIGN KEY (session_id, patient_id, session_started_at) REFERENCES public.sessions(id, patient_id, started_at);

ALTER TABLE public.feature_vectors
    ADD CONSTRAINT feature_vectors_session_id_left_foot_left_stride_seq_sessi_fkey FOREIGN KEY (session_id, left_foot, left_stride_seq, session_started_at) REFERENCES public.strides(session_id, foot, stride_seq, session_started_at);

ALTER TABLE public.feature_vectors
    ADD CONSTRAINT feature_vectors_session_id_patient_id_session_started_at_fkey FOREIGN KEY (session_id, patient_id, session_started_at) REFERENCES public.sessions(id, patient_id, started_at);

ALTER TABLE public.feature_vectors
    ADD CONSTRAINT feature_vectors_session_id_right_foot_right_stride_seq_ses_fkey FOREIGN KEY (session_id, right_foot, right_stride_seq, session_started_at) REFERENCES public.strides(session_id, foot, stride_seq, session_started_at);

ALTER TABLE ONLY public.feedback_config
    ADD CONSTRAINT feedback_config_patient_id_fkey FOREIGN KEY (patient_id) REFERENCES public.patients(id);

ALTER TABLE public.gait_events
    ADD CONSTRAINT gait_events_session_id_foot_stride_seq_session_started_at_fkey FOREIGN KEY (session_id, foot, stride_seq, session_started_at) REFERENCES public.strides(session_id, foot, stride_seq, session_started_at);

ALTER TABLE public.gait_events
    ADD CONSTRAINT gait_events_session_id_patient_id_session_started_at_fkey FOREIGN KEY (session_id, patient_id, session_started_at) REFERENCES public.sessions(id, patient_id, started_at);

ALTER TABLE ONLY public.model_deployments
    ADD CONSTRAINT model_deployments_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id);

ALTER TABLE ONLY public.model_deployments
    ADD CONSTRAINT model_deployments_model_id_fkey FOREIGN KEY (model_id) REFERENCES public.models(id);

ALTER TABLE ONLY public.models
    ADD CONSTRAINT models_patient_id_fkey FOREIGN KEY (patient_id) REFERENCES public.patients(id);

ALTER TABLE ONLY public.models
    ADD CONSTRAINT models_source_session_id_fkey FOREIGN KEY (source_session_id) REFERENCES public.sessions(id);

ALTER TABLE ONLY public.patient_access
    ADD CONSTRAINT patient_access_patient_id_fkey FOREIGN KEY (patient_id) REFERENCES public.patients(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.raw_blobs
    ADD CONSTRAINT raw_blobs_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id);

ALTER TABLE ONLY public.raw_blobs
    ADD CONSTRAINT raw_blobs_session_id_fkey FOREIGN KEY (session_id) REFERENCES public.sessions(id);

ALTER TABLE ONLY public.retrain_jobs
    ADD CONSTRAINT retrain_jobs_model_in_fkey FOREIGN KEY (model_in) REFERENCES public.models(id);

ALTER TABLE ONLY public.retrain_jobs
    ADD CONSTRAINT retrain_jobs_model_out_fkey FOREIGN KEY (model_out) REFERENCES public.models(id);

ALTER TABLE ONLY public.retrain_jobs
    ADD CONSTRAINT retrain_jobs_patient_id_fkey FOREIGN KEY (patient_id) REFERENCES public.patients(id);

ALTER TABLE ONLY public.session_models
    ADD CONSTRAINT session_models_model_id_fkey FOREIGN KEY (model_id) REFERENCES public.models(id);

ALTER TABLE ONLY public.session_models
    ADD CONSTRAINT session_models_session_id_fkey FOREIGN KEY (session_id) REFERENCES public.sessions(id);

ALTER TABLE ONLY public.sessions
    ADD CONSTRAINT sessions_continues_session_id_fkey FOREIGN KEY (continues_session_id) REFERENCES public.sessions(id);

ALTER TABLE ONLY public.sessions
    ADD CONSTRAINT sessions_feedback_config_fk FOREIGN KEY (feedback_config_id) REFERENCES public.feedback_config(id);

ALTER TABLE ONLY public.sessions
    ADD CONSTRAINT sessions_patient_id_fkey FOREIGN KEY (patient_id) REFERENCES public.patients(id);

ALTER TABLE public.strides
    ADD CONSTRAINT strides_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id);

ALTER TABLE public.strides
    ADD CONSTRAINT strides_session_id_patient_id_session_started_at_fkey FOREIGN KEY (session_id, patient_id, session_started_at) REFERENCES public.sessions(id, patient_id, started_at);

ALTER TABLE public.anomaly_raw_snippets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.anomaly_scores ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.device_status ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.devices ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.feature_vectors ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.feedback_config ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.firmware_images ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.gait_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.model_deployments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.models ENABLE ROW LEVEL SECURITY;

CREATE POLICY p_anomaly_raw_snippets ON public.anomaly_raw_snippets TO authenticated USING ((patient_id IN ( SELECT private.accessible_patient_ids() AS accessible_patient_ids)));
CREATE POLICY p_anomaly_scores ON public.anomaly_scores TO authenticated USING ((patient_id IN ( SELECT private.accessible_patient_ids() AS accessible_patient_ids)));
CREATE POLICY p_device_status ON public.device_status TO authenticated USING ((patient_id IN ( SELECT private.accessible_patient_ids() AS accessible_patient_ids)));
CREATE POLICY p_devices ON public.devices TO authenticated USING (true) WITH CHECK (true);
CREATE POLICY p_feature_vectors ON public.feature_vectors TO authenticated USING ((patient_id IN ( SELECT private.accessible_patient_ids() AS accessible_patient_ids)));
CREATE POLICY p_feedback_config ON public.feedback_config TO authenticated USING ((patient_id IN ( SELECT private.accessible_patient_ids() AS accessible_patient_ids)));
CREATE POLICY p_firmware_images ON public.firmware_images FOR SELECT TO authenticated USING (true);
CREATE POLICY p_gait_events ON public.gait_events TO authenticated USING ((patient_id IN ( SELECT private.accessible_patient_ids() AS accessible_patient_ids)));

CREATE POLICY p_model_deployments ON public.model_deployments TO authenticated USING ((model_id IN ( SELECT m.id
   FROM public.models m)));

CREATE POLICY p_models_insert ON public.models FOR INSERT TO authenticated WITH CHECK ((patient_id IN ( SELECT private.accessible_patient_ids() AS accessible_patient_ids)));
CREATE POLICY p_models_read ON public.models FOR SELECT TO authenticated USING (((patient_id IS NULL) OR (patient_id IN ( SELECT private.accessible_patient_ids() AS accessible_patient_ids))));
CREATE POLICY p_models_update ON public.models FOR UPDATE TO authenticated USING ((patient_id IN ( SELECT private.accessible_patient_ids() AS accessible_patient_ids))) WITH CHECK ((patient_id IN ( SELECT private.accessible_patient_ids() AS accessible_patient_ids)));
CREATE POLICY p_patient_access ON public.patient_access FOR SELECT TO authenticated USING ((user_id = ( SELECT auth.uid() AS uid)));
CREATE POLICY p_patients ON public.patients TO authenticated USING ((id IN ( SELECT private.accessible_patient_ids() AS accessible_patient_ids)));

CREATE POLICY p_raw_blobs ON public.raw_blobs TO authenticated USING ((session_id IN ( SELECT s.id
   FROM public.sessions s)));

CREATE POLICY p_retrain_jobs ON public.retrain_jobs TO authenticated USING ((patient_id IN ( SELECT private.accessible_patient_ids() AS accessible_patient_ids)));

CREATE POLICY p_session_models ON public.session_models TO authenticated USING ((session_id IN ( SELECT s.id
   FROM public.sessions s)));

CREATE POLICY p_sessions ON public.sessions TO authenticated USING ((patient_id IN ( SELECT private.accessible_patient_ids() AS accessible_patient_ids)));
CREATE POLICY p_strides ON public.strides TO authenticated USING ((patient_id IN ( SELECT private.accessible_patient_ids() AS accessible_patient_ids)));

ALTER TABLE public.patient_access ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.patients ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.raw_blobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.retrain_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.session_models ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.strides ENABLE ROW LEVEL SECURITY;

GRANT USAGE ON SCHEMA private TO authenticated;
GRANT USAGE ON SCHEMA public TO postgres;
GRANT USAGE ON SCHEMA public TO anon;
GRANT USAGE ON SCHEMA public TO authenticated;
GRANT USAGE ON SCHEMA public TO service_role;

REVOKE ALL ON FUNCTION private.accessible_patient_ids() FROM PUBLIC;

GRANT ALL ON FUNCTION private.accessible_patient_ids() TO authenticated;

REVOKE ALL ON FUNCTION private.secure_partitions() FROM PUBLIC;
REVOKE ALL ON FUNCTION public.create_patient(p_external_code text, p_cohort text, p_affected_side text, p_birth_year integer, p_sex text, p_clinical_notes jsonb) FROM PUBLIC;

GRANT ALL ON FUNCTION public.create_patient(p_external_code text, p_cohort text, p_affected_side text, p_birth_year integer, p_sex text, p_clinical_notes jsonb) TO authenticated;
GRANT SELECT,INSERT,UPDATE ON TABLE public.anomaly_raw_snippets TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.anomaly_raw_snippets TO service_role;
GRANT SELECT,INSERT,UPDATE ON TABLE public.anomaly_scores TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.anomaly_scores TO service_role;
GRANT SELECT,INSERT,UPDATE ON TABLE public.device_status TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.device_status TO service_role;
GRANT SELECT,INSERT,UPDATE ON TABLE public.devices TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.devices TO service_role;
GRANT SELECT,INSERT,UPDATE ON TABLE public.feature_vectors TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.feature_vectors TO service_role;
GRANT SELECT,INSERT,UPDATE ON TABLE public.feedback_config TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.feedback_config TO service_role;
GRANT SELECT ON TABLE public.firmware_images TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.firmware_images TO service_role;
GRANT SELECT,INSERT,UPDATE ON TABLE public.gait_events TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.gait_events TO service_role;
GRANT SELECT,INSERT,UPDATE ON TABLE public.model_deployments TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.model_deployments TO service_role;
GRANT SELECT,INSERT,UPDATE ON TABLE public.models TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.models TO service_role;
GRANT SELECT ON TABLE public.patient_access TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.patient_access TO service_role;
GRANT SELECT,UPDATE ON TABLE public.patients TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.patients TO service_role;
GRANT SELECT,INSERT,UPDATE ON TABLE public.raw_blobs TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.raw_blobs TO service_role;
GRANT SELECT,INSERT,UPDATE ON TABLE public.retrain_jobs TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.retrain_jobs TO service_role;
GRANT SELECT,INSERT ON TABLE public.session_models TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.session_models TO service_role;
GRANT SELECT,INSERT,UPDATE ON TABLE public.sessions TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.sessions TO service_role;
GRANT SELECT,INSERT,UPDATE ON TABLE public.strides TO authenticated;
GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.strides TO service_role;

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public GRANT ALL ON SEQUENCES TO postgres;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public GRANT ALL ON FUNCTIONS TO postgres;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public GRANT ALL ON TABLES TO postgres;
