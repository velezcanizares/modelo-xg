-- Esquema DuckDB del modelo de goles: el mismo de Supabase (esquema.sql + migraciones 001 a 007)
-- traducido a DuckDB. Lo usa db_duckdb.py, que lo aplica solo al abrir la base para escribir.
-- Diferencias con Supabase:
--   * sin seguridad por filas ni permisos: la base es un archivo local tuyo;
--   * numeric -> double y jsonb -> json;
--   * las columnas id usan una secuencia (no se aceptan valores explícitos de id distintos);
--   * sin índices secundarios: DuckDB filtra por columnas sin índice (zonemaps), y los índices
--     en tablas de millones de filas ocupan memoria y hacen lentas las cargas;
--   * las reglas de pronosticos_archivo (no modificar, no archivar fechas pasadas) y la función
--     reservar_actualizacion las aplica db_duckdb.py en Python.

create sequence if not exists partidos_id;
create table if not exists partidos (
  id            bigint default nextval('partidos_id'),
  temporada     int  not null,
  fecha         date not null,
  local         text not null,
  visita        text not null,
  goles_local   int,
  goles_visita  int,
  neutral       int  not null default 0,
  fin_partido   text,             -- F = jugado, ADJ = ganado en mesa
  total_goles   int,
  xg_local      double,
  xg_visita     double,
  actualizado   timestamptz not null default now(),
  liga text not null default 'CHI',
  torneo text,
  fase text not null default 'regular',
  unique (fecha, local, visita)
);

create sequence if not exists fbref_calendario_id;
create table if not exists fbref_calendario (
  id            bigint default nextval('fbref_calendario_id'),
  temporada     int not null,
  wk            text,
  dia           text,
  fecha         date,
  hora          text,
  local         text not null,
  marcador      text,
  visita        text not null,
  asistencia    text,
  estadio       text,
  arbitro       text,
  match_report  text,
  notas         text,
  xg_local      double,
  xg_visita     double,
  liga text not null default 'CHI',
  torneo text,
  fase text not null default 'regular'
);

create table if not exists equivalencia_equipos (
  nombre_fuente text primary key,
  nombre        text not null,
  liga text not null default 'CHI'
);

create table if not exists estadios (
  estadio    text primary key,
  ciudad     text,
  lat        double,
  lon        double,
  altitud_m  double
);

create table if not exists estadio_habitual (
  equipo   text not null,
  desde    int  not null,
  hasta    int  not null,
  estadio  text not null,
  primary key (equipo, desde)
);

create table if not exists clima_partidos (
  temporada         int  not null,
  fecha             date not null,
  local             text not null,
  visita            text not null,
  fecha_local       date,
  hora              text,
  estadio           text,
  fuente_estadio    text,
  ciudad            text,
  lat               double,
  lon               double,
  altitud_m         double,
  temp_c            double,
  sensacion_c       double,
  humedad_pct       double,
  lluvia_mm         double,
  lluvia_previa_mm  double,
  viento_kmh        double,
  rafaga_kmh        double,
  nubosidad_pct     double,
  altitud_dem_m     double,
  primary key (fecha, local, visita)
);

create sequence if not exists jugadores_partido_id;
create table if not exists jugadores_partido (
  id               bigint default nextval('jugadores_partido_id'),
  temporada        int not null,
  fecha            date,
  local            text,
  visita           text,
  marcador         text,
  match_id         text not null,
  equipo           text,
  condicion        text,
  jugador          text not null,
  jugador_id       text,
  titular          int,
  posicion         text,
  edad             text,
  minutes          double,
  goals            double,
  assists          double,
  pens_made        double,
  pens_att         double,
  shots            double,
  shots_on_target  double,
  cards_yellow     double,
  cards_red        double,
  xg               double,
  npxg             double,
  xg_assist        double,
  liga text not null default 'CHI'
);

create table if not exists metricas_backtest (
  temporada  int     not null,
  metrica    text    not null,
  modelo     text    not null,
  valor      double,
  primary key (temporada, metrica, modelo)
);

create table if not exists pronosticos_backtest (
  temporada int not null,
  fecha date not null,
  local text not null,
  visita text not null,
  goles_local int,
  goles_visita int,
  neutral int,
  dc_lambda_local double,
  dc_lambda_visita double,
  dc_p_local double,
  dc_p_empate double,
  dc_p_visita double,
  dc_p_over25 double,
  dc_p_btts double,
  dc_goles_esperados double,
  dc_p_total_real double,
  dc_p_marcador_real double,
  dc_marcador_mas_probable text,
  dcn_lambda_local double,
  dcn_lambda_visita double,
  dcn_p_local double,
  dcn_p_empate double,
  dcn_p_visita double,
  dcn_p_over25 double,
  dcn_p_btts double,
  dcn_goles_esperados double,
  dcn_p_total_real double,
  dcn_p_marcador_real double,
  dcn_marcador_mas_probable text,
  base_lambda_local double,
  base_lambda_visita double,
  base_p_local double,
  base_p_empate double,
  base_p_visita double,
  base_p_over25 double,
  base_p_btts double,
  base_goles_esperados double,
  base_p_total_real double,
  base_p_marcador_real double,
  base_marcador_mas_probable text,
  total_goles int,
  resultado text,
  over25 int,
  btts int,
  primary key (temporada, fecha, local, visita)
);

create sequence if not exists eventos_partido_id;
create table if not exists eventos_partido (
  id            bigint default nextval('eventos_partido_id'),
  temporada     int  not null,
  fecha         date,
  match_id      text not null,
  local         text,
  visita        text,
  equipo        text,
  jugador       text,
  tipo          text not null,   -- gol, gol_en_contra, penal, amarilla, segunda_amarilla, roja
  minuto        int,
  minuto_extra  int,
  liga text not null default 'CHI'
);

create table if not exists estadisticas_equipo_partido (
  temporada        int  not null,
  fecha            date,
  match_id         text not null,
  local            text,
  visita           text,
  equipo           text not null,
  condicion        text,          -- local o visita
  posesion         int,
  faltas           int,
  corners          int,
  centros          int,
  intercepciones   int,
  fueras_de_juego  int,
  tiros            int,
  tiros_al_arco    int,
  atajadas         int,
  liga text not null default 'CHI',
  primary key (match_id, equipo)
);

create sequence if not exists pronosticos_ml_id;
create table if not exists pronosticos_ml (
  id             bigint default nextval('pronosticos_ml_id'),
  generado       timestamptz not null default now(),
  version_modelo text not null,
  liga           text not null default 'CHI',
  temporada      int,
  fecha          date not null,
  jornada        int,
  local          text not null,
  visita         text not null,
  mercado        text not null,
  prob           double not null,
  lambda_local   double,
  lambda_visita  double,
  modelo         text not null,
  unique (fecha, local, visita, mercado)
);

create table if not exists validacion_ml (
  generado                 timestamptz not null default now(),
  mercado                  text primary key,
  objetivo                 text,
  n                        int,
  modelo_elegido           text,
  ll_liga                  double,
  ll_liga_condicion        double,
  ll_poisson               double,
  ll_gbm                   double,
  delta_liga               double,
  ci_bajo_liga             double,
  ci_alto_liga             double,
  veredicto_liga           text,
  delta_liga_condicion     double,
  ci_bajo_liga_condicion   double,
  ci_alto_liga_condicion   double,
  veredicto_liga_condicion text,
  periodo                  text
);

create table if not exists calibracion_ml (
  generado   timestamptz not null default now(),
  mercado    text not null,
  modelo     text not null,
  bin        int not null,
  p_media    double,
  frecuencia double,
  n          int,
  primary key (mercado, modelo, bin)
);

create sequence if not exists pronosticos_archivo_id;
create table if not exists pronosticos_archivo (
  id             bigint default nextval('pronosticos_archivo_id'),
  generado       timestamptz not null default now(),
  version_modelo text not null,
  liga           text not null default 'CHI',
  temporada      int,
  fecha          date not null,
  jornada        int,
  local          text not null,
  visita         text not null,
  -- {mercado: {"prob":…, "lambda_local":…, "lambda_visita":…, "modelo":…}}
  mercados       json not null,
  -- {"local": {variable: valor}, "visita": {variable: valor}}: entradas del modelo, una vez por partido
  variables      json,
  -- sha256 hex del JSON canónico de version_modelo + mercados + variables (flotantes a 4 decimales)
  huella         text not null,
  check (json_type(mercados) = 'OBJECT'),
  check (local <> visita),
  check (length(huella) = 64)
);

create table if not exists ligas (
  codigo      text primary key,
  nombre      text not null,
  pais        text not null,
  espn        text,              -- código de la liga en la API de ESPN (chi.1, arg.1, ...)
  orden       int  not null default 100,
  temporada_cruzada boolean not null default false   -- true: la temporada 2025 es 2025-26
);

create sequence if not exists actualizaciones_id;
create table if not exists actualizaciones (
  id       bigint default nextval('actualizaciones_id'),
  inicio   timestamptz not null default now(),
  fin      timestamptz,
  origen   text not null default 'manual',     -- app, rutina, manual
  estado   text not null default 'en_curso',   -- en_curso, ok, error
  detalle  text
);

create table if not exists cuotas_ml (
  liga            text not null default 'CHI',
  temporada       int,
  fecha           date not null,
  local           text not null,
  visita          text not null,
  mercado         text not null,                      -- mismo nombre que pronosticos_ml.mercado (p. ej. goles_mas_2.5)
  casa            text not null,                      -- slug de la casa en OddsPapi (p. ej. pinnacle)
  cuota           double not null check (cuota > 1), -- cuota decimal del evento "más de"/"sí"
  linea           double,                            -- línea del mercado (null en ambos_marcan)
  prob_implicita  double,                            -- 1 / cuota
  prob_sin_margen double,                            -- prob. implícita normalizada con el resultado contrario
  obtenido        timestamptz,                        -- instante del último cambio de la cuota según la casa
  actualizado     timestamptz not null default now(), -- cuándo la bajó nuestro script
  primary key (liga, fecha, local, visita, mercado, casa)
);
insert into ligas (codigo, nombre, pais, espn, orden, temporada_cruzada) values
  ('CHI', 'Primera División de Chile',        'Chile',      'chi.1', 1, false),
  ('ARG', 'Liga Profesional Argentina',       'Argentina',  'arg.1', 2, false),
  ('BRA', 'Brasileirão Serie A',              'Brasil',     'bra.1', 3, false),
  ('ENG', 'Premier League',                   'Inglaterra', 'eng.1', 4, true),
  ('ESP', 'LaLiga',                           'España',     'esp.1', 5, true),
  ('ITA', 'Serie A',                          'Italia',     'ita.1', 6, true),
  ('GER', 'Bundesliga',                       'Alemania',   'ger.1', 7, true),
  ('FRA', 'Ligue 1',                          'Francia',    'fra.1', 8, true)
on conflict (codigo) do nothing;
