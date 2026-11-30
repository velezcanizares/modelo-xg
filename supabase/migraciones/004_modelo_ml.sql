-- 004: tablas del modelo de machine learning (M5): pronósticos, validación y calibración.
-- Lectura pública; solo la clave secreta escribe (igual que las demás tablas).
-- Para deshacer: drop table pronosticos_ml, validacion_ml, calibracion_ml;

-- Una fila por partido por jugar y mercado (24 mercados). Se reemplaza en cada corrida.
create table if not exists pronosticos_ml (
  id             bigint generated always as identity primary key,
  generado       timestamptz not null default now(),
  version_modelo text not null,
  liga           text not null default 'CHI',
  temporada      int,
  fecha          date not null,
  jornada        int,
  local          text not null,
  visita         text not null,
  mercado        text not null,
  prob           numeric not null,
  lambda_local   numeric,
  lambda_visita  numeric,
  modelo         text not null,
  unique (fecha, local, visita, mercado)
);
create index if not exists pronosticos_ml_fecha_idx on pronosticos_ml (fecha);
create index if not exists pronosticos_ml_jornada_idx on pronosticos_ml (temporada, jornada);

-- Resumen por mercado de la última validación walk-forward (M3).
create table if not exists validacion_ml (
  generado                 timestamptz not null default now(),
  mercado                  text primary key,
  objetivo                 text,
  n                        int,
  modelo_elegido           text,
  ll_liga                  numeric,
  ll_liga_condicion        numeric,
  ll_poisson               numeric,
  ll_gbm                   numeric,
  delta_liga               numeric,
  ci_bajo_liga             numeric,
  ci_alto_liga             numeric,
  veredicto_liga           text,
  delta_liga_condicion     numeric,
  ci_bajo_liga_condicion   numeric,
  ci_alto_liga_condicion   numeric,
  veredicto_liga_condicion text,
  periodo                  text
);

-- Bins de calibración (por cuantiles) por mercado y modelo.
create table if not exists calibracion_ml (
  generado   timestamptz not null default now(),
  mercado    text not null,
  modelo     text not null,
  bin        int not null,
  p_media    numeric,
  frecuencia numeric,
  n          int,
  primary key (mercado, modelo, bin)
);

alter table pronosticos_ml enable row level security;
create policy lectura_publica on pronosticos_ml for select to anon, authenticated using (true);
alter table validacion_ml enable row level security;
create policy lectura_publica on validacion_ml for select to anon, authenticated using (true);
alter table calibracion_ml enable row level security;
create policy lectura_publica on calibracion_ml for select to anon, authenticated using (true);
