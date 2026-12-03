-- 007: cuotas de casas de apuestas (OddsPapi) de los partidos por jugar, solo como referencia.
-- (La 006, archivo histórico de pronósticos, se escribe en paralelo en otra rama.)
-- Solo se guarda la ÚLTIMA cuota de cada partido, mercado y casa (upsert), y cuotas/bajar.py borra en
-- cada corrida las de fechas pasadas (fecha < hoy en Chile): la tabla queda siempre muy pequeña.
-- Tamaño estimado: una fecha de 8 partidos x 24 mercados x 1 casa = ~200 filas (< 100 KB).
-- Lectura pública; solo la clave secreta (service_role) escribe. Escritura: python -m cuotas.bajar --guardar
-- Para deshacer: drop table cuotas_ml;

create table if not exists cuotas_ml (
  liga            text not null default 'CHI',
  temporada       int,
  fecha           date not null,
  local           text not null,
  visita          text not null,
  mercado         text not null,                      -- mismo nombre que pronosticos_ml.mercado (p. ej. goles_mas_2.5)
  casa            text not null,                      -- slug de la casa en OddsPapi (p. ej. pinnacle)
  cuota           numeric not null check (cuota > 1), -- cuota decimal del evento "más de"/"sí"
  linea           numeric,                            -- línea del mercado (null en ambos_marcan)
  prob_implicita  numeric,                            -- 1 / cuota
  prob_sin_margen numeric,                            -- prob. implícita normalizada con el resultado contrario
  obtenido        timestamptz,                        -- instante del último cambio de la cuota según la casa
  actualizado     timestamptz not null default now(), -- cuándo la bajó nuestro script
  primary key (liga, fecha, local, visita, mercado, casa)
);
create index if not exists cuotas_ml_fecha_idx on cuotas_ml (fecha);

alter table cuotas_ml enable row level security;
create policy lectura_publica on cuotas_ml for select to anon, authenticated using (true);

revoke all on cuotas_ml from anon, authenticated;
grant select on cuotas_ml to anon, authenticated;
grant select, insert, update, delete on cuotas_ml to service_role;
