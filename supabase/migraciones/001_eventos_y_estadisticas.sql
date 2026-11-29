-- Migración 001: tablas eventos_partido y estadisticas_equipo_partido (E4, S16).
-- Pegar en Supabase > SQL Editor > New query y ejecutar una vez.
-- Ejecutar una sola vez: las políticas (create policy) no tienen 'if not exists' y fallarían si se repite.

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

-- Lectura pública (igual que las demás tablas); solo la clave secreta escribe
alter table eventos_partido enable row level security;
create policy lectura_publica on eventos_partido for select to anon, authenticated using (true);
alter table estadisticas_equipo_partido enable row level security;
create policy lectura_publica on estadisticas_equipo_partido for select to anon, authenticated using (true);
