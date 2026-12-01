-- 004: métricas de la cuenta de X (E14). Panel «Rendimiento en X» de la app.
-- posts_x: un post por fila con su clasificación (serie, tema, tipo). metricas_x: una medición por post y día.
-- cuenta_x: seguidores por día. Lectura pública (las cifras de X ya son públicas); escribe solo la clave secreta.
-- Para deshacer: drop table metricas_x; drop table posts_x; drop table cuenta_x;
create table if not exists posts_x (
  post_id      text primary key,
  url          text not null,
  publicado    timestamptz not null,
  tipo         text not null,          -- post (inicio de hilo), hilo (respuesta dentro de nuestro hilo), comentario (en cuenta ajena)
  serie        text,                   -- chile, ligas, comentario
  tema         text,                   -- p. ej. «Lunes – Resumen de la J29»
  posicion     int,                    -- 0 = primer post del hilo; 1..5 = hilo
  imagenes     int not null default 0,
  caracteres   int,
  hashtags     int,
  texto        text
);
create table if not exists metricas_x (
  post_id      text not null references posts_x(post_id) on delete cascade,
  medido       date not null,
  vistas       int, respuestas int, reposts int, likes int, guardados int,
  primary key (post_id, medido)
);
create table if not exists cuenta_x (
  medido       date primary key,
  seguidores   int, siguiendo int, posts int
);
alter table posts_x enable row level security;
alter table metricas_x enable row level security;
alter table cuenta_x enable row level security;
create policy lectura_publica on posts_x for select to anon, authenticated using (true);
create policy lectura_publica on metricas_x for select to anon, authenticated using (true);
create policy lectura_publica on cuenta_x for select to anon, authenticated using (true);
