-- 008: archivo de cuotas de referencia (OddsPapi), para comparar el modelo con la casa en partidos ya jugados.
-- cuotas_ml borra las cuotas de fechas pasadas en cada corrida; esta tabla las conserva.
-- Una fila por partido, mercado y casa: cada corrida de `python -m cuotas.bajar --guardar` la actualiza
-- (upsert) mientras el partido está por jugar, así que queda la ÚLTIMA cuota bajada antes del partido
-- (la corrida diaria es a las 08:00 de Chile: el día del partido queda la cuota de esa mañana).
-- La base misma impide escribir partidos de un día ya pasado en Chile y borrar lo archivado (triggers).
-- Tamaño estimado: ~200 filas por fecha (8 partidos x ~25 cuotas), ~7.000 por temporada (< 2 MB).
-- Lectura pública; solo service_role escribe.
-- Para deshacer: drop table cuotas_archivo;
--                drop function cuotas_archivo_antes_escribir(), cuotas_archivo_inmutable();

create table if not exists cuotas_archivo (
  liga            text not null default 'CHI',
  temporada       int,
  fecha           date not null,
  local           text not null,
  visita          text not null,
  mercado         text not null,                      -- mismo nombre que pronosticos_ml.mercado
  casa            text not null,                      -- slug de la casa en OddsPapi (p. ej. pinnacle)
  cuota           numeric not null check (cuota > 1), -- cuota decimal del evento "más de"/"sí"
  linea           numeric,
  prob_implicita  numeric,                            -- 1 / cuota
  prob_sin_margen numeric,                            -- prob. implícita normalizada con el resultado contrario
  obtenido        timestamptz,                        -- último cambio de la cuota según la casa
  actualizado     timestamptz not null default now(), -- cuándo la bajó nuestro script (lo pone la base)
  primary key (liga, fecha, local, visita, mercado, casa),
  check (local <> visita)
);
create index if not exists cuotas_archivo_fecha_idx on cuotas_archivo (liga, fecha);

-- Insertar o actualizar solo partidos de hoy en adelante (hora de Chile). Una fila de un partido ya
-- pasado no se toca más: así lo archivado es siempre una cuota de ANTES del partido.
create or replace function cuotas_archivo_antes_escribir() returns trigger
language plpgsql set search_path = '' as $$
declare
  hoy date := (pg_catalog.now() at time zone 'America/Santiago')::date;
begin
  if tg_op = 'UPDATE' and old.fecha < hoy then
    raise exception 'no se modifican cuotas archivadas de partidos ya pasados (fecha %)', old.fecha;
  end if;
  if new.fecha < hoy then
    raise exception 'no se archivan cuotas de partidos ya pasados (fecha %)', new.fecha;
  end if;
  new.actualizado := pg_catalog.now();
  return new;
end $$;

create or replace function cuotas_archivo_inmutable() returns trigger
language plpgsql set search_path = '' as $$
begin
  raise exception 'el archivo de cuotas no se borra';
end $$;

drop trigger if exists antes_escribir on cuotas_archivo;
create trigger antes_escribir before insert or update on cuotas_archivo
  for each row execute function cuotas_archivo_antes_escribir();
drop trigger if exists no_borrar on cuotas_archivo;
create trigger no_borrar before delete on cuotas_archivo
  for each row execute function cuotas_archivo_inmutable();
drop trigger if exists no_truncar on cuotas_archivo;
create trigger no_truncar before truncate on cuotas_archivo
  for each statement execute function cuotas_archivo_inmutable();

alter table cuotas_archivo enable row level security;
create policy lectura_publica on cuotas_archivo for select to anon, authenticated using (true);

revoke all on table cuotas_archivo from anon, authenticated, service_role;
grant select on cuotas_archivo to anon, authenticated;
grant select, insert, update on cuotas_archivo to service_role;

-- Primera carga: lo que hoy está en cuotas_ml (partidos por jugar) entra al archivo.
insert into cuotas_archivo (liga, temporada, fecha, local, visita, mercado, casa, cuota, linea, prob_implicita,
                            prob_sin_margen, obtenido)
select liga, temporada, fecha, local, visita, mercado, casa, cuota, linea, prob_implicita, prob_sin_margen, obtenido
from cuotas_ml
where fecha >= (now() at time zone 'America/Santiago')::date
on conflict do nothing;
