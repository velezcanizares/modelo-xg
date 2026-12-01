-- 005: reserva atómica de la actualización (E14, S30). Antes, actualizar.py leía la última fila de
-- `actualizaciones` y después insertaba la suya: dos clics casi simultáneos (o un clic y una rutina) podían
-- lanzar dos corridas a la vez. Ahora actualizar.py llama a reservar_actualizacion(), que bajo un candado de
-- transacción (pg_advisory_xact_lock):
--   1. cierra como error («sin cerrar») las corridas en_curso más viejas que p_en_curso_max minutos;
--   2. si queda una en_curso, o la última ok empezó hace menos de p_espera_min minutos (salvo p_origen =
--      'rutina'), no inserta nada y devuelve id nulo con el motivo (hora de inicio en hora de Chile);
--   3. si no, inserta la fila en_curso y devuelve su id.
-- El índice único parcial impide dos filas en_curso a la vez. La función es security definer y solo la puede
-- ejecutar service_role (la clave secreta): anon y authenticated no la ven.
-- Requiere la migración 003. Se puede correr más de una vez.
-- Para deshacer:
--   drop function if exists reservar_actualizacion(text, int, int);
--   drop index if exists actualizaciones_un_en_curso_idx;

-- Si ya hubiera más de una fila en_curso, se dejan como error todas menos la más nueva (si no, el índice falla).
update actualizaciones
   set estado = 'error', fin = coalesce(fin, now()), detalle = coalesce(detalle, 'sin cerrar')
 where estado = 'en_curso'
   and id <> (select max(id) from actualizaciones where estado = 'en_curso');

create unique index if not exists actualizaciones_un_en_curso_idx
  on actualizaciones (estado) where estado = 'en_curso';

create or replace function reservar_actualizacion(p_origen text, p_espera_min int, p_en_curso_max int)
returns table (id bigint, motivo text)
language plpgsql
security definer
set search_path = public, pg_temp
as $$
#variable_conflict use_column
declare
  v_inicio timestamptz;
  v_minutos int;
begin
  -- Una reserva a la vez; el candado se suelta solo al terminar la transacción.
  perform pg_advisory_xact_lock(5005001);

  update actualizaciones a
     set estado = 'error', fin = now(), detalle = 'sin cerrar'
   where a.estado = 'en_curso'
     and a.inicio <= now() - make_interval(mins => p_en_curso_max);

  select a.inicio into v_inicio
    from actualizaciones a
   where a.estado = 'en_curso'
   order by a.inicio desc
   limit 1;
  if found then
    id := null;
    motivo := format('Ya hay una actualización en curso. Empezó el %s (hora de Chile).',
                     to_char(v_inicio at time zone 'America/Santiago', 'DD-MM-YYYY HH24:MI'));
    return next;
    return;
  end if;

  if coalesce(p_origen, '') <> 'rutina' then
    select a.inicio into v_inicio
      from actualizaciones a
     where a.estado = 'ok'
     order by a.inicio desc
     limit 1;
    if found and now() - v_inicio < make_interval(mins => p_espera_min) then
      v_minutos := floor(extract(epoch from (now() - v_inicio)) / 60)::int;
      id := null;
      motivo := format('La última actualización fue hace %s min; espera %s min entre corridas. '
                       'Empezó el %s (hora de Chile).',
                       v_minutos, p_espera_min,
                       to_char(v_inicio at time zone 'America/Santiago', 'DD-MM-YYYY HH24:MI'));
      return next;
      return;
    end if;
  end if;

  insert into actualizaciones as a (origen, estado)
  values (coalesce(p_origen, 'manual'), 'en_curso')
  returning a.id into id;
  motivo := null;
  return next;
end;
$$;

revoke all on function reservar_actualizacion(text, int, int) from public, anon, authenticated;
grant execute on function reservar_actualizacion(text, int, int) to service_role;
