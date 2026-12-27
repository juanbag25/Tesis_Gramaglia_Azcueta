-- Storage: tres buckets privados con las reglas de las tablas (ADR-032, ADR-047, ADR-055, ADR-059).
begin;
\ir comun/datos.psql
select * from no_plan();

select set_eq($$ select id, public from storage.buckets $$,
              $$ values ('raw', false), ('models', false), ('firmware', false) $$,
              'hay tres buckets y los tres son privados');

create temp table archivos (bucket text, quien text, nombre text);
grant select on archivos to authenticated, anon;
insert into archivos values
  ('raw',      'A', pg_temp.id('paciente', 'A') || '/' || pg_temp.id('sesion', 'A') || '/insole_left/samples/00000.parquet'),
  ('raw',      'B', pg_temp.id('paciente', 'B') || '/' || pg_temp.id('sesion', 'B') || '/insole_left/samples/00000.parquet'),
  ('models',   'A', pg_temp.id('paciente', 'A') || '/v1.bin'),
  ('models',   'B', pg_temp.id('paciente', 'B') || '/v1.bin'),
  ('firmware', '',  'insole/test.bin');
insert into storage.objects (bucket_id, name) select bucket, nombre from archivos;

create function pg_temp.subir(p_bucket text, p_nombre text) returns text
language sql as $$
  select pg_temp.intentar(format('insert into storage.objects (bucket_id, name) values (%L, %L)', p_bucket, p_nombre))
$$;
create function pg_temp.cambiar(p_bucket text, p_nombre text) returns text
language sql as $$
  select pg_temp.intentar(format('update storage.objects set metadata = ''{}'' where bucket_id = %L and name = %L', p_bucket, p_nombre))
$$;

select pg_temp.entrar('A');
select set_eq($$ select bucket_id, name from storage.objects $$,
              $$ select bucket, nombre from archivos where quien in ('A', '') $$,
              'A ve los archivos de su paciente y el firmware, nada mas');

select is(pg_temp.subir('raw', pg_temp.id('paciente', 'A') || '/s/waist/samples/00001.parquet'), '1', 'A sube crudo de su paciente');
select is(pg_temp.subir('raw', pg_temp.id('paciente', 'B') || '/s/waist/samples/00001.parquet'), '42501', 'A no sube crudo a la carpeta de B');
select is(pg_temp.subir('raw', 'suelto.parquet'), '42501', 'A no sube crudo fuera de la carpeta de un paciente');
select is(pg_temp.subir('models', pg_temp.id('paciente', 'A') || '/v2.bin'), '1', 'A sube un modelo de su paciente (check-in)');
select is(pg_temp.subir('models', pg_temp.id('paciente', 'B') || '/v2.bin'), '42501', 'A no sube un modelo de B');
select is(pg_temp.subir('firmware', 'insole/otro.bin'), '42501', 'A no sube firmware');

select is(pg_temp.cambiar(bucket, nombre), esperado, format('A reescribe %s de %s: %s', bucket, quien, esperado))
from archivos join (values ('raw', 'A', '1'), ('raw', 'B', '0'), ('models', 'A', '0'), ('models', 'B', '0'), ('firmware', '', '0'))
  v(bucket, quien, esperado) using (bucket, quien);
select is(pg_temp.intentar(format('update storage.objects set name = %L where bucket_id = ''raw'' and name = %L',
                                  pg_temp.id('paciente', 'B') || '/robado.parquet', nombre)), '42501',
          'A no puede mover un archivo a la carpeta de B')
from archivos where bucket = 'raw' and quien = 'A';

set local role anon;
select is_empty($$ select 1 from storage.objects $$, 'anon no ve ningun archivo');
select is(pg_temp.subir('raw', 'x/y.parquet'), '42501', 'anon no sube nada');
reset role;

select is_empty($$ select policyname from pg_policies where schemaname = 'storage' and cmd in ('DELETE', 'ALL') $$,
                'ninguna politica deja borrar archivos');

select * from finish();
rollback;
