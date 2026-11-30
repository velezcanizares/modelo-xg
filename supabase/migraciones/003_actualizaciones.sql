-- 003: registro de actualizaciones (E13): botón «Actualizar datos» de la app y rutinas programadas.
-- Lectura pública (la app muestra la última); escribe solo la clave secreta.
-- Para deshacer: drop table actualizaciones;
create table if not exists actualizaciones (
  id       bigint generated always as identity primary key,
  inicio   timestamptz not null default now(),
  fin      timestamptz,
  origen   text not null default 'manual',     -- app, rutina, manual
  estado   text not null default 'en_curso',   -- en_curso, ok, error
  detalle  text
);
create index if not exists actualizaciones_inicio_idx on actualizaciones (inicio);
alter table actualizaciones enable row level security;
create policy lectura_publica on actualizaciones for select to anon, authenticated using (true);
