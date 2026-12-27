-- (e) y (f) de ADR-047: las FK reales de ADR-046 rechazan lo que no corresponde y reenviar el mismo
-- lote no duplica filas. Todo corre como el investigador A, igual que cuando escribe el host.
begin;
\ir comun/datos.psql
select * from no_plan();

-- Inserta la fila de A de esa tabla con algunos campos cambiados; devuelve '1' o el error.
create function pg_temp.variante(p_tabla text, p_cambios jsonb) returns text
language sql as $$
  select pg_temp.intentar(
    format('insert into public.%1$I select (jsonb_populate_record(null::public.%1$I, $1)).*', p_tabla),
    fila || p_cambios)
  from filas where tabla = p_tabla and quien = 'A'
$$;

insert into public.models (id, patient_id, algo, version)
values (pg_temp.id('modelo', 'global'), null, 'mahalanobis', 1);

-- ---- (e) Integridad -------------------------------------------------------------------------
select pg_temp.entrar('A');

-- Vectores: cada uno, con su zancada.
select is(pg_temp.variante('feature_vectors', '{"unit_seq": 2, "left_stride_seq": 2}'), '1',
          'un vector de una zancada que existe entra');
select is(pg_temp.variante('feature_vectors', '{"unit_seq": 99, "left_stride_seq": 99}'), '23503',
          'un vector sin su zancada se rechaza');
select is(pg_temp.variante('strides', '{"stride_seq": 3}'), '1', 'tercera zancada, solo del pie izquierdo');
select is(pg_temp.variante('feature_vectors',
                           '{"scope": "right", "unit_seq": 3, "left_stride_seq": null, "right_stride_seq": 3}'),
          '23503', 'un vector del derecho no puede apoyarse en una zancada del izquierdo');
select is(pg_temp.variante('feature_vectors',
                           '{"scope": "bilateral", "unit_seq": 1, "left_stride_seq": 1, "right_stride_seq": 1}'),
          '1', 'un vector bilateral con sus dos zancadas entra');
select is(pg_temp.variante('feature_vectors',
                           '{"scope": "bilateral", "unit_seq": 2, "left_stride_seq": 3, "right_stride_seq": 3}'),
          '23503', 'un vector bilateral al que le falta una zancada se rechaza');
select is(pg_temp.variante('feature_vectors', '{"unit_seq": 1, "left_stride_seq": 2, "features_source": "offline"}'),
          '23514', 'un vector por pie no puede nombrar otra zancada que la suya');

-- Eventos, scores y snippets.
select is(pg_temp.variante('gait_events', '{"stride_seq": 99}'), '23503', 'un evento sin su zancada se rechaza');
select is(pg_temp.variante('anomaly_scores', '{"unit_seq": 2}'), '1', 'un score con el modelo del paciente entra');
select is(pg_temp.variante('anomaly_scores', jsonb_build_object('model_id', pg_temp.id('modelo', 'B'))), '23503',
          'un score con el modelo de otro paciente se rechaza');
select is(pg_temp.variante('anomaly_scores', jsonb_build_object('model_id', pg_temp.id('modelo', 'global'))), '23503',
          'un modelo global no puede dejar scores');
select is(pg_temp.variante('anomaly_raw_snippets', jsonb_build_object('id', gen_random_uuid(), 'unit_seq', 99)), '23503',
          'un snippet sin el score que lo pidio se rechaza');

-- Toda fila de las series declara el paciente y el inicio de SU sesion.
select is(pg_temp.variante(tabla, jsonb_build_object('session_started_at', now() - interval '40 days')), '23503',
          'fecha de otra sesion en ' || tabla)
from unnest(array['strides', 'device_status']) tabla;
reset role;
select is(pg_temp.variante(tabla, jsonb_build_object('patient_id', pg_temp.id('paciente', 'B')) || distinta), '23503',
          'paciente de otra sesion en ' || tabla)
from (values ('strides', '{"stride_seq": 50}'::jsonb), ('device_status', '{"t_device": 50}')) v(tabla, distinta);

-- Una sola version vigente por detector y una sola config de feedback vigente (ADR-059).
select pg_temp.entrar('A');
select is(pg_temp.variante('models', jsonb_build_object('id', gen_random_uuid(), 'version', 2)), '23505',
          'no puede haber dos versiones activas del mismo detector');
select is(pg_temp.variante('models', jsonb_build_object('id', gen_random_uuid(), 'version', 2, 'status', 'shadow')), '1',
          'una segunda version en sombra si');
select is(pg_temp.variante('feedback_config', jsonb_build_object('id', gen_random_uuid())), '23505',
          'no puede haber dos configuraciones de feedback vigentes');

-- ---- (f) Reenviar el mismo lote -------------------------------------------------------------
-- El upsert que arma la Data API: ON CONFLICT sobre la identidad de cada tabla (ADR-046, ADR-055).
create temp table identidades (tabla text, clave text);
insert into identidades values
  ('sessions',        'id'),
  ('devices',         'hw_uid'),
  ('strides',         'session_id, foot, stride_seq, session_started_at'),
  ('gait_events',     'session_id, foot, stride_seq, type, session_started_at'),
  ('feature_vectors', 'session_id, scope, unit_seq, features_source, feature_set_version, session_started_at'),
  ('anomaly_scores',  'session_id, model_id, scope, unit_seq, session_started_at'),
  ('device_status',   'session_id, device_role, t_device, session_started_at'),
  ('raw_blobs',       'session_id, device_id, kind, chunk_index');

create function pg_temp.contar(p_tabla text) returns bigint
language plpgsql as $$
declare n bigint;
begin
  execute format('select count(*) from public.%I', p_tabla) into n;
  return n;
end $$;

create temp table antes as select tabla, pg_temp.contar(tabla) as n from identidades;

select is(pg_temp.intentar(
            format('insert into public.%1$I select (jsonb_populate_record(null::public.%1$I, $1)).*
                    on conflict (%2$s) do update set %3$s', tabla, clave,
                   (select string_agg(format('%1$I = excluded.%1$I', k), ', ') from jsonb_object_keys(fila) k)), fila),
          '1', 'reenviar una fila de ' || tabla || ' (vez ' || vez || ') no da error')
from identidades join filas using (tabla), generate_series(1, 2) vez
where quien = 'A' order by tabla, vez;

select is(pg_temp.contar(tabla), n, 'reenviar no duplico filas en ' || tabla) from antes order by tabla;

-- El tramo se reconoce por su numero aunque la fila llegue con otro id.
select is(pg_temp.variante('raw_blobs', jsonb_build_object('id', gen_random_uuid())), '23505',
          'un tramo no puede estar dos veces');
select is(pg_temp.variante('raw_blobs', jsonb_build_object('id', gen_random_uuid(), 'kind', 'sync')), '1',
          'el registro de la sincronizacion lleva su propia numeracion');

reset role;
select * from finish();
rollback;
