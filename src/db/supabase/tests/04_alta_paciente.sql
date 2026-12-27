-- Alta de pacientes por public.create_patient() (ADR-059) con el tipo de sujeto y el lado afectado
-- (ADR-063): es la unica puerta de entrada del host.
begin;
\ir comun/datos.psql
select * from no_plan();

select pg_temp.entrar('A');
create temp table nuevo as select public.create_patient('TEST-NUEVO', 'affected', 'right', 1950, 'M') as id;

select results_eq(
  $$ select external_code, cohort, affected_side, birth_year, sex from public.patients where id = (select id from nuevo) $$,
  $$ values ('TEST-NUEVO', 'affected', 'right', 1950, 'M') $$,
  'quien lo da de alta lo ve con sus datos');
select results_eq(
  $$ select role from public.patient_access where patient_id = (select id from nuevo) $$,
  $$ values ('owner') $$,
  'y queda como owner');
select lives_ok(
  $$ insert into public.sessions (patient_id, mode, reference_foot) select id, 'exploratory', 'right' from nuevo $$,
  'puede abrirle una sesion');
select lives_ok($$ select public.create_patient('TEST-SANO', 'healthy') $$, 'un sano va sin lado afectado');

select throws_ok($$ select public.create_patient('TEST-X', 'affected') $$, '23514', null,
                 'un afectado sin lado se rechaza');
select throws_ok($$ select public.create_patient('TEST-X', 'healthy', 'left') $$, '23514', null,
                 'un sano con lado se rechaza');
select throws_ok($$ select public.create_patient('TEST-X', 'otro') $$, '23514', null,
                 'el tipo de sujeto es sano o afectado');
select throws_ok($$ select public.create_patient('TEST-NUEVO', 'healthy') $$, '23505', null,
                 'el codigo no se repite');

select throws_ok($$ insert into public.patients (external_code, cohort) values ('TEST-X', 'healthy') $$, '42501', null,
                 'el INSERT directo sobre patients esta cerrado');
select throws_ok(
  $$ insert into public.patient_access (user_id, patient_id, role)
     values (pg_temp.id('usuario', 'A'), pg_temp.id('paciente', 'B'), 'owner') $$, '42501', null,
  'nadie se da acceso a un paciente ajeno');

select pg_temp.entrar('B');
select is_empty($$ select 1 from public.patients where external_code = 'TEST-NUEVO' $$,
                'otro investigador no ve al paciente nuevo');

select set_config('request.jwt.claims', '{"role": "authenticated"}', true);
select throws_ok($$ select public.create_patient('TEST-X', 'healthy') $$, 'P0001', null,
                 'sin un usuario identificado no hay alta');
set local role anon;
select throws_ok($$ select public.create_patient('TEST-X', 'healthy') $$, '42501', null, 'anon no puede dar de alta');

reset role;
select * from finish();
rollback;
