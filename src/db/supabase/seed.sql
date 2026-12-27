-- Datos de arranque de la base local y de la de CI (ADR-045, ADR-047). SOLO DATOS SINTETICOS:
-- aca nunca va nada de una persona real. Corre en `start` y en `db reset`; `db push` no lo lleva a
-- la nube, donde el usuario del investigador lo crean los autores.
--
-- Para tener una sesion completa -crudo, zancadas, eventos y canal de estado- no alcanza con SQL,
-- porque el crudo va al storage: se genera pasando una sesion sintetica por el host
-- (src/host/README.md).

-- El investigador: el usuario con el que escribe el host (ADR-032). La clave es publica y sirve
-- solo en la base local. Los campos en '' son los que el servicio de login no acepta nulos.
insert into auth.users (
  instance_id, id, aud, role, email, encrypted_password, email_confirmed_at,
  raw_app_meta_data, raw_user_meta_data, created_at, updated_at,
  confirmation_token, recovery_token, email_change_token_new, email_change
) values (
  '00000000-0000-0000-0000-000000000000', '00000000-0000-4000-8000-000000000001',
  'authenticated', 'authenticated', 'investigador@marcha.test',
  extensions.crypt('marcha-local', extensions.gen_salt('bf')), now(),
  '{"provider": "email", "providers": ["email"]}', '{}', now(), now(),
  '', '', '', ''
);

insert into auth.identities (provider_id, user_id, provider, identity_data, last_sign_in_at, created_at, updated_at)
values (
  '00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000001', 'email',
  '{"sub": "00000000-0000-4000-8000-000000000001", "email": "investigador@marcha.test", "email_verified": true}',
  now(), now(), now()
);

-- Un voluntario sano y dos pacientes, uno por lado afectado (ADR-063). El resto se da de alta con
-- public.create_patient(), que es lo que usa la interfaz.
insert into public.patients (id, external_code, cohort, affected_side, birth_year, sex) values
  ('00000000-0000-4000-8000-000000000101', 'SINTETICO-SANO',      'healthy',  null,    1990, 'F'),
  ('00000000-0000-4000-8000-000000000102', 'SINTETICO-IZQUIERDO', 'affected', 'left',  1955, 'M'),
  ('00000000-0000-4000-8000-000000000103', 'SINTETICO-DERECHO',   'affected', 'right', 1962, 'F');

insert into public.patient_access (user_id, patient_id, role)
select '00000000-0000-4000-8000-000000000001', id, 'owner' from public.patients;
