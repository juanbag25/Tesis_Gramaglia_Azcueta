-- (b), (c) y (d) de ADR-047: anon no lee nada, RLS en toda tabla (madres y particiones) y
-- particiones cerradas. Ademas, la matriz de permisos exacta y el mantenimiento que crea y cierra
-- las particiones de cada mes (ADR-044).
begin;
\ir comun/datos.psql
select * from no_plan();

create temp table tablas as
  select c.oid, c.relname::text as tabla, c.relkind, c.relispartition as particion, c.relrowsecurity as rls
  from pg_class c
  where c.relnamespace = 'public'::regnamespace and c.relkind in ('r', 'p');
create temp table permisos as
  select unnest(array['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER','MAINTAIN']) as permiso;
grant select on tablas, permisos to anon, authenticated;

-- ---- (c) RLS en todas -----------------------------------------------------------------------
select ok(rls, 'RLS habilitado en ' || tabla) from tablas order by tabla;

-- ---- (b) anon, nada -------------------------------------------------------------------------
select is_empty(
  $$ select tabla, permiso from tablas, permisos where has_table_privilege('anon', oid, permiso) $$,
  'anon no tiene ningun permiso sobre ninguna tabla');
select is_empty(
  $$ select oid::regprocedure from pg_proc
     where pronamespace in ('public'::regnamespace, 'private'::regnamespace)
       and has_function_privilege('anon', oid, 'EXECUTE') $$,
  'anon no ejecuta ninguna funcion');
set local role anon;
select is(pg_temp.intentar(format('select 1 from public.%I', tabla)), '42501', 'anon no lee ' || tabla)
from tablas where not particion order by tabla;
reset role;

-- ---- Matriz de permisos (ADR-047, precisada por ADR-059) ------------------------------------
select set_eq(
  $$ select tabla, string_agg(permiso, ',' order by permiso) from tablas, permisos
     where not particion and has_table_privilege('authenticated', oid, permiso) group by tabla $$,
  $$ values ('patients',             'SELECT,UPDATE'),
            ('patient_access',       'SELECT'),
            ('firmware_images',      'SELECT'),
            ('session_models',       'INSERT,SELECT'),
            ('devices',              'INSERT,SELECT,UPDATE'),
            ('sessions',             'INSERT,SELECT,UPDATE'),
            ('raw_blobs',            'INSERT,SELECT,UPDATE'),
            ('models',               'INSERT,SELECT,UPDATE'),
            ('model_deployments',    'INSERT,SELECT,UPDATE'),
            ('retrain_jobs',         'INSERT,SELECT,UPDATE'),
            ('feedback_config',      'INSERT,SELECT,UPDATE'),
            ('strides',              'INSERT,SELECT,UPDATE'),
            ('gait_events',          'INSERT,SELECT,UPDATE'),
            ('feature_vectors',      'INSERT,SELECT,UPDATE'),
            ('anomaly_scores',       'INSERT,SELECT,UPDATE'),
            ('anomaly_raw_snippets', 'INSERT,SELECT,UPDATE'),
            ('device_status',        'INSERT,SELECT,UPDATE') $$,
  'authenticated tiene exactamente los permisos de la matriz');
select is_empty(
  $$ select tabla, permiso from tablas, permisos
     where not particion and permiso in ('SELECT','INSERT','UPDATE','DELETE')
       and not has_table_privilege('service_role', oid, permiso) $$,
  'service_role lee y escribe en todas las tablas');
select set_eq(
  $$ select oid::regprocedure::text from pg_proc
     where pronamespace in ('public'::regnamespace, 'private'::regnamespace)
       and has_function_privilege('authenticated', oid, 'EXECUTE') $$,
  $$ values ('create_patient(text,text,text,integer,text,jsonb)'), ('private.accessible_patient_ids()') $$,
  'authenticated ejecuta solo el alta de pacientes y la funcion de las politicas');

-- ---- (d) Particiones cerradas ---------------------------------------------------------------
select is_empty(
  $$ select tabla, rol, permiso from tablas, permisos, unnest(array['anon', 'authenticated']) rol
     where particion and has_table_privilege(rol, oid, permiso) $$,
  'ninguna particion tiene permisos para anon ni authenticated');
select pg_temp.entrar('A');
select is(pg_temp.intentar(format('select 1 from public.%I', tabla)), '42501', 'no se puede leer directo ' || tabla)
from tablas where particion order by tabla;
select is(pg_temp.intentar(format('insert into public.%1$I select (jsonb_populate_record(null::public.%1$I, ''{}'')).*', tabla)),
          '42501', 'no se puede escribir directo ' || tabla)
from tablas where particion order by tabla;
reset role;

-- ---- Mantenimiento (ADR-044) ----------------------------------------------------------------
select set_eq(
  $$ select parent_table from partman.part_config where infinite_time_partitions and premake >= 4 $$,
  $$ select 'public.' || tabla from tablas where relkind = 'p' $$,
  'pg_partman mantiene todas las tablas particionadas, aunque no reciban datos');
select set_eq(
  $$ select schedule, command from cron.job where active $$,
  $$ values ('0 3 * * *', 'call partman.run_maintenance_proc()'),
            ('30 3 * * *', 'select private.secure_partitions()') $$,
  'cada dia se crean las particiones y despues se cierran');

-- Se piden dos meses mas por adelantado, con una de las tablas vacia.
delete from public.anomaly_raw_snippets;
delete from public.anomaly_scores;
update partman.part_config set premake = premake + 2;
select partman.run_maintenance();
create temp view nuevas as
  select c.oid, c.relname::text as tabla, c.relrowsecurity as rls from pg_class c
  where c.relnamespace = 'public'::regnamespace and c.relispartition and c.relkind = 'r'
    and c.oid not in (select oid from tablas);
-- Al menos dos: pg_partman cuenta los meses desde hoy y redondea, asi que hacia fin de mes suma uno mas.
select cmp_ok((select count(*) from nuevas where tabla ~ ('^' || madre || '_p\d{8}$')), '>=', 2::bigint,
              'el mantenimiento le agrega meses a ' || madre)
from (select tabla as madre from tablas where relkind = 'p') m order by madre;
select is_empty(
  $$ select tabla, rol, permiso from nuevas, permisos, unnest(array['anon', 'authenticated']) rol
     where has_table_privilege(rol, oid, permiso) $$,
  'las particiones nuevas nacen sin permisos');
select private.secure_partitions();
select is_empty($$ select tabla from nuevas where not rls $$, 'la rutina les habilita RLS');

select * from finish();
rollback;
