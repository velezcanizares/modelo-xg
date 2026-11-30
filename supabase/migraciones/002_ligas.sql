-- 002: varias ligas en la misma base (E12).
-- Agrega la columna liga (código corto) a las tablas de partidos, eventos, estadísticas, jugadores,
-- calendario y catálogo. Todo lo existente queda como 'CHI', así que la app anterior sigue igual.
-- partidos y fbref_calendario suman torneo (Apertura/Clausura en Argentina; null en ligas de un torneo)
-- y fase ('regular' o el nombre de la ronda de playoffs).
-- Para deshacer: alter table <t> drop column liga; (y torneo, fase); drop table ligas;

create table if not exists ligas (
  codigo      text primary key,
  nombre      text not null,
  pais        text not null,
  espn        text,              -- código de la liga en la API de ESPN (chi.1, arg.1, ...)
  orden       int  not null default 100,
  temporada_cruzada boolean not null default false   -- true: la temporada 2025 es 2025-26
);
alter table ligas enable row level security;
drop policy if exists lectura_publica on ligas;
create policy lectura_publica on ligas for select to anon, authenticated using (true);

insert into ligas (codigo, nombre, pais, espn, orden, temporada_cruzada) values
  ('CHI', 'Primera División de Chile',        'Chile',      'chi.1', 1, false),
  ('ARG', 'Liga Profesional Argentina',       'Argentina',  'arg.1', 2, false),
  ('BRA', 'Brasileirão Serie A',              'Brasil',     'bra.1', 3, false),
  ('ENG', 'Premier League',                   'Inglaterra', 'eng.1', 4, true),
  ('ESP', 'LaLiga',                           'España',     'esp.1', 5, true),
  ('ITA', 'Serie A',                          'Italia',     'ita.1', 6, true),
  ('GER', 'Bundesliga',                       'Alemania',   'ger.1', 7, true),
  ('FRA', 'Ligue 1',                          'Francia',    'fra.1', 8, true)
on conflict (codigo) do update set nombre = excluded.nombre, pais = excluded.pais, espn = excluded.espn,
  orden = excluded.orden, temporada_cruzada = excluded.temporada_cruzada;

alter table partidos                    add column if not exists liga text not null default 'CHI';
alter table partidos                    add column if not exists torneo text;
alter table partidos                    add column if not exists fase text not null default 'regular';
alter table fbref_calendario            add column if not exists liga text not null default 'CHI';
alter table fbref_calendario            add column if not exists torneo text;
alter table fbref_calendario            add column if not exists fase text not null default 'regular';
alter table eventos_partido             add column if not exists liga text not null default 'CHI';
alter table estadisticas_equipo_partido add column if not exists liga text not null default 'CHI';
alter table jugadores_partido           add column if not exists liga text not null default 'CHI';
alter table equivalencia_equipos        add column if not exists liga text not null default 'CHI';

create index if not exists partidos_liga_temporada_idx         on partidos (liga, temporada);
create index if not exists fbref_calendario_liga_temporada_idx on fbref_calendario (liga, temporada);
create index if not exists eventos_partido_liga_temporada_idx  on eventos_partido (liga, temporada);
create index if not exists estadisticas_liga_temporada_idx     on estadisticas_equipo_partido (liga, temporada);
create index if not exists jugadores_partido_liga_temporada_idx on jugadores_partido (liga, temporada);
