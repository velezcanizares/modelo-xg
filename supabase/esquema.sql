-- Esquema de datos del modelo de goles (Primera División de Chile)
-- Lectura pública (datos no sensibles); escritura solo con la clave secreta (service_role).

create table if not exists partidos (
  id            bigint generated always as identity primary key,
  temporada     int  not null,
  fecha         date not null,
  local         text not null,
  visita        text not null,
  goles_local   int,
  goles_visita  int,
  neutral       int  not null default 0,
  fin_partido   text,             -- F = jugado, ADJ = ganado en mesa
  total_goles   int,
  xg_local      numeric,
  xg_visita     numeric,
  actualizado   timestamptz not null default now(),
  unique (fecha, local, visita)
);
create index if not exists partidos_temporada_idx on partidos (temporada);

-- Calendario crudo de FBref por temporada (incluye partidos por jugar)
create table if not exists fbref_calendario (
  id            bigint generated always as identity primary key,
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
  xg_local      numeric,
  xg_visita     numeric
);
create index if not exists fbref_calendario_temporada_idx on fbref_calendario (temporada);

create table if not exists equivalencia_equipos (
  nombre_fuente text primary key,
  nombre        text not null
);

create table if not exists estadios (
  estadio    text primary key,
  ciudad     text,
  lat        numeric,
  lon        numeric,
  altitud_m  numeric
);

create table if not exists estadio_habitual (
  equipo   text not null,
  desde    int  not null,
  hasta    int  not null,
  estadio  text not null,
  primary key (equipo, desde)
);

-- Estadio y clima de cada partido (Open-Meteo)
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
  lat               numeric,
  lon               numeric,
  altitud_m         numeric,
  temp_c            numeric,
  sensacion_c       numeric,
  humedad_pct       numeric,
  lluvia_mm         numeric,
  lluvia_previa_mm  numeric,
  viento_kmh        numeric,
  rafaga_kmh        numeric,
  nubosidad_pct     numeric,
  altitud_dem_m     numeric,
  primary key (fecha, local, visita)
);

-- Estadísticas por jugador y partido (bajar_soccerdata.py --jugadores)
create table if not exists jugadores_partido (
  id               bigint generated always as identity primary key,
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
  minutes          numeric,
  goals            numeric,
  assists          numeric,
  pens_made        numeric,
  pens_att         numeric,
  shots            numeric,
  shots_on_target  numeric,
  cards_yellow     numeric,
  cards_red        numeric,
  xg               numeric,
  npxg             numeric,
  xg_assist        numeric
);
create index if not exists jugadores_partido_match_idx on jugadores_partido (match_id);
create index if not exists jugadores_partido_temporada_idx on jugadores_partido (temporada);

-- Resultados del backtest walk-forward
create table if not exists metricas_backtest (
  temporada  int     not null,
  metrica    text    not null,
  modelo     text    not null,
  valor      numeric,
  primary key (temporada, metrica, modelo)
);

-- Seguridad: lectura para todos, escritura solo con service_role (que salta RLS)

-- Pronósticos del backtest (una fila por partido y temporada evaluada)
create table if not exists pronosticos_backtest (
  temporada int not null,
  fecha date not null,
  local text not null,
  visita text not null,
  goles_local int,
  goles_visita int,
  neutral int,
  dc_lambda_local numeric,
  dc_lambda_visita numeric,
  dc_p_local numeric,
  dc_p_empate numeric,
  dc_p_visita numeric,
  dc_p_over25 numeric,
  dc_p_btts numeric,
  dc_goles_esperados numeric,
  dc_p_total_real numeric,
  dc_p_marcador_real numeric,
  dc_marcador_mas_probable text,
  dcn_lambda_local numeric,
  dcn_lambda_visita numeric,
  dcn_p_local numeric,
  dcn_p_empate numeric,
  dcn_p_visita numeric,
  dcn_p_over25 numeric,
  dcn_p_btts numeric,
  dcn_goles_esperados numeric,
  dcn_p_total_real numeric,
  dcn_p_marcador_real numeric,
  dcn_marcador_mas_probable text,
  base_lambda_local numeric,
  base_lambda_visita numeric,
  base_p_local numeric,
  base_p_empate numeric,
  base_p_visita numeric,
  base_p_over25 numeric,
  base_p_btts numeric,
  base_goles_esperados numeric,
  base_p_total_real numeric,
  base_p_marcador_real numeric,
  base_marcador_mas_probable text,
  total_goles int,
  resultado text,
  over25 int,
  btts int,
  primary key (temporada, fecha, local, visita)
);
alter table pronosticos_backtest enable row level security;
create policy lectura_publica on pronosticos_backtest for select to anon, authenticated using (true);

-- Eventos de partido (goles, penales, tarjetas) extraídos de las páginas FBref (extraer_eventos_fbref.py)
create table if not exists eventos_partido (
  id            bigint generated always as identity primary key,
  temporada     int  not null,
  fecha         date,
  match_id      text not null,
  local         text,
  visita        text,
  equipo        text,
  jugador       text,
  tipo          text not null,   -- gol, gol_en_contra, penal, amarilla, segunda_amarilla, roja
  minuto        int,
  minuto_extra  int
);
create index if not exists eventos_partido_temporada_idx on eventos_partido (temporada);
create index if not exists eventos_partido_match_idx on eventos_partido (match_id);

-- Estadísticas de equipo por partido (una fila por equipo y partido)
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
  primary key (match_id, equipo)
);
create index if not exists estadisticas_equipo_partido_temporada_idx on estadisticas_equipo_partido (temporada);

do $$ declare t text; begin
  foreach t in array array['partidos','fbref_calendario','equivalencia_equipos','estadios','estadio_habitual',
                           'clima_partidos','jugadores_partido','metricas_backtest',
                           'eventos_partido','estadisticas_equipo_partido'] loop
    execute format('alter table %I enable row level security', t);
    execute format('create policy lectura_publica on %I for select to anon, authenticated using (true)', t);
  end loop; end $$;
