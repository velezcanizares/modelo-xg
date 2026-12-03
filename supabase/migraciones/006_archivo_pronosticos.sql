-- 006: archivo de pronósticos (A1). Guarda, solo agregando, lo que el modelo dijo de cada partido
-- de la próxima fecha antes de jugarse, para poder mostrar «dijimos X, pasó Y».
-- pronosticos_ml se borra y reescribe cada día; esta tabla nunca se modifica.
-- Una fila por partido y foto distinta (la huella cambia si cambian versión, mercados o variables).
-- Lectura pública; solo service_role inserta. La base misma impide archivar partidos ya pasados
-- y modificar o borrar lo archivado (triggers), además de los permisos mínimos.
-- Para deshacer: drop table pronosticos_archivo;
--                drop function pronosticos_archivo_antes_insert(), pronosticos_archivo_inmutable();

create table if not exists pronosticos_archivo (
  id             bigint generated always as identity primary key,
  generado       timestamptz not null default now(),
  version_modelo text not null,
  liga           text not null default 'CHI',
  temporada      int,
  fecha          date not null,
  jornada        int,
  local          text not null,
  visita         text not null,
  -- {mercado: {"prob":…, "lambda_local":…, "lambda_visita":…, "modelo":…}}
  mercados       jsonb not null,
  -- {"local": {variable: valor}, "visita": {variable: valor}}: entradas del modelo, una vez por partido
  variables      jsonb,
  -- sha256 hex del JSON canónico de version_modelo + mercados + variables (flotantes a 4 decimales)
  huella         text not null,
  check (jsonb_typeof(mercados) = 'object'),
  check (local <> visita),
  check (char_length(huella) = 64)
);
create index if not exists pronosticos_archivo_fecha_idx on pronosticos_archivo (liga, fecha);
-- Para leer la última foto de cada partido (la deduplicación de «sin cambios» la hace el código).
create index if not exists pronosticos_archivo_ultima_idx on pronosticos_archivo (liga, fecha, local, visita, generado);

-- Al insertar: la hora la pone la base (se ignora la del cliente) y no se acepta un partido de un
-- día ya pasado en Chile (el mismo día sí: la corrida es a las 08:00 y los partidos son después).
create or replace function pronosticos_archivo_antes_insert() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.generado := pg_catalog.now();
  if new.fecha < (pg_catalog.now() at time zone 'America/Santiago')::date then
    raise exception 'no se archivan pronósticos de partidos ya pasados (fecha %)', new.fecha;
  end if;
  return new;
end $$;

create or replace function pronosticos_archivo_inmutable() returns trigger
language plpgsql set search_path = '' as $$
begin
  raise exception 'el archivo de pronósticos no se modifica';
end $$;

drop trigger if exists antes_insert on pronosticos_archivo;
create trigger antes_insert before insert on pronosticos_archivo
  for each row execute function pronosticos_archivo_antes_insert();
drop trigger if exists no_modificar on pronosticos_archivo;
create trigger no_modificar before update or delete on pronosticos_archivo
  for each row execute function pronosticos_archivo_inmutable();
drop trigger if exists no_truncar on pronosticos_archivo;
create trigger no_truncar before truncate on pronosticos_archivo
  for each statement execute function pronosticos_archivo_inmutable();

alter table pronosticos_archivo enable row level security;
create policy lectura_publica on pronosticos_archivo for select to anon, authenticated using (true);

-- Permisos mínimos: leer todos; insertar solo service_role (que además salta RLS).
-- No hace falta dar uso de la secuencia de identidad: en una columna «generated always as
-- identity» el valor lo genera la propia columna con los privilegios del dueño de la tabla.
revoke all on table pronosticos_archivo from anon, authenticated, service_role;
grant select on pronosticos_archivo to anon, authenticated;
grant select, insert on pronosticos_archivo to service_role;
