-- (a) de ADR-047: un usuario con acceso al paciente A no ve ni escribe datos del paciente B, en
-- ninguna tabla. Ademas, nadie borra (authenticated no tiene DELETE en ninguna).
begin;
\ir comun/datos.psql
select * from no_plan();

select set_eq(
  $$ select distinct tabla from filas $$,
  $$ select relname::text from pg_class
     where relnamespace = 'public'::regnamespace and relkind in ('r', 'p') and not relispartition $$,
  'los datos de prueba cubren todas las tablas de public');

-- Sin datos de pacientes: las ve cualquier investigador (ADR-047).
create temp table abiertas (tabla text primary key);
insert into abiertas values ('devices'), ('firmware_images');
grant select on abiertas to authenticated;

-- La primera columna de cada tabla, para probar un UPDATE que no cambia nada.
create temp table columna as
  select c.relname::text as tabla, a.attname as nombre
  from pg_class c join pg_attribute a on a.attrelid = c.oid and a.attnum = 1
  where c.relnamespace = 'public'::regnamespace and not c.relispartition;
grant select on columna to authenticated;

select pg_temp.entrar('A');

-- Primero, que lo propio se vea: si no, lo que sigue daria bien por el motivo equivocado.
select is(pg_temp.intentar(format('select 1 from public.%I t where to_jsonb(t) = $1', tabla), fila),
          '1', 'A ve lo suyo en ' || tabla)
from filas where quien = 'A' order by tabla;

select is(pg_temp.intentar(format('select 1 from public.%I t where to_jsonb(t) = $1', tabla), fila),
          '0', 'A no ve lo de B en ' || tabla)
from filas where quien = 'B' and tabla not in (select tabla from abiertas) order by tabla;

-- La RLS se evalua antes que las claves unicas: repetir la fila de B tiene que dar 42501, no 23505.
select is(pg_temp.intentar(
            format('insert into public.%1$I select (jsonb_populate_record(null::public.%1$I, $1)).*', tabla), fila),
          '42501', 'A no inserta datos de B en ' || tabla)
from filas where quien = 'B' and tabla not in (select tabla from abiertas) order by tabla;

-- 0 filas (la RLS no se las muestra) o 42501 (sin permiso de UPDATE sobre la tabla).
select ok(pg_temp.intentar(format('update public.%1$I t set %2$I = t.%2$I where to_jsonb(t) = $1', tabla, nombre), fila)
            in ('0', '42501'), 'A no modifica datos de B en ' || tabla)
from filas join columna using (tabla)
where quien = 'B' and tabla not in (select tabla from abiertas) order by tabla;

-- Tampoco puede pasarle una fila propia al paciente B.
select is(pg_temp.intentar(format('update public.%I t set patient_id = pg_temp.id(''paciente'', ''B'') where to_jsonb(t) = $1', tabla), fila),
          '42501', 'A no puede asignarle a B una fila de ' || tabla)
from filas where quien = 'A' and fila ? 'patient_id' order by tabla;

select is(pg_temp.intentar(format('delete from public.%I t where to_jsonb(t) = $1', tabla), fila),
          '42501', 'A no borra ni lo suyo en ' || tabla)
from filas where quien = 'A' order by tabla;

-- Un usuario conectado pero sin pacientes asignados no ve ninguno.
select pg_temp.entrar('C');
select is(pg_temp.intentar(format('select 1 from public.%I', tabla)), '0', 'sin acceso a pacientes no se ve nada en ' || tabla)
from filas where quien = 'A' and tabla not in (select tabla from abiertas) order by tabla;

reset role;
select * from finish();
rollback;
