# Datos de goles en Supabase

Proyecto Supabase: **goles-chile** (región São Paulo), URL `https://hytahhpvixllmciwzybc.supabase.co`.
Panel: https://supabase.com/dashboard/project/hytahhpvixllmciwzybc

## Tablas

| Tabla | Contenido | Clave |
|---|---|---|
| partidos | base principal (antes resultados_chile.csv) | fecha, local, visita |
| fbref_calendario | calendario crudo de FBref por temporada, incluye partidos por jugar | se reemplaza por temporada |
| jugadores_partido | estadísticas por jugador y partido (`--jugadores`) | se reemplaza por temporada |
| equivalencia_equipos | nombres de fuente → nombre canónico | nombre_fuente |
| estadios, estadio_habitual | estadios con coordenadas y el habitual de cada equipo | |
| clima_partidos | estadio y clima Open-Meteo de cada partido | fecha, local, visita |
| pronosticos_backtest, metricas_backtest | backtest walk-forward 2025 y 2026 | |
| eventos_partido | goles, penales, goles en contra y tarjetas por evento (`extraer_eventos_fbref.py`) | match_id, minuto |
| estadisticas_equipo_partido | posesión, faltas, córners, centros, intercepciones, fueras de juego, tiros, tiros al arco y atajadas por equipo y partido | match_id, equipo |

Todas tienen RLS: cualquiera con la clave publicable puede **leer**; solo la clave **secreta** puede escribir.

## Claves (nunca en el código)

En el panel: Project Settings → API Keys.
- Clave **publicable** (`sb_publishable_...`): para la app Streamlit (solo lectura).
- Clave **secreta** (`sb_secret_...`): solo en tu Mac, para los scripts que escriben.

En el Mac, agrega a `~/.zshrc` (o crea un archivo `.env` que no compartas):
```
export SUPABASE_URL="https://hytahhpvixllmciwzybc.supabase.co"
export SUPABASE_KEY="sb_secret_..."
```
Para la app, en `estudio_goles/.streamlit/secrets.toml` (o en los secrets de Streamlit Cloud):
```
SUPABASE_URL = "https://hytahhpvixllmciwzybc.supabase.co"
SUPABASE_KEY = "sb_publishable_..."
```

## Uso

```
pip install supabase
cd "~/Documents/Modelo XG/supabase"
python3 cargar_supabase.py          # carga inicial de todo (se puede repetir sin duplicar; en Chile no toca nada desde 2026-11-29 ni el calendario y las planillas 2026)
cd ..
python3 bajar_espn.py CHI 2026      # Chile desde ESPN (solo desde 2026-11-29, más las planillas 2026)
python3 bajar_soccerdata.py --probar # FBref solo para consulta: no escribe (sin --probar sale con código 1)
```
Desde cualquier otro equipo basta `db_supabase.leer("partidos")` con la clave publicable.

## Fuentes de datos

- **Otras 7 ligas:** ESPN (`bajar_espn.py`, `actualizar.py`).
- **Chile:** FBref hasta el 2026-11-28 y ESPN desde el 2026-11-29 (`FECHA_CORTE_CHI` en `fuente_chile.py`, un solo lugar). Lo anterior al corte (`partidos`, `fbref_calendario`, `eventos_partido`, `estadisticas_equipo_partido`) se queda con FBref y ningún cargador lo modifica ni lo borra. Excepción: `jugadores_partido` de Chile 2026 viene de ESPN en toda la temporada (`bajar_espn.py CHI 2026` reemplaza partido a partido las planillas de los partidos que trae ESPN; las de partidos que ESPN descarta se conservan de FBref). Cada partido de Chile tiene una sola fuente en cada tabla de detalle (`match_id` `espn_<id>` o hexadecimal de FBref).
- **Scripts FBref (`bajar_soccerdata.py`, `extraer_eventos_fbref.py`): solo para consulta.** Ya no escriben en Supabase; sin `--probar` / `--simular` terminan con código 1 y el mensaje «Chile se carga desde ESPN desde el 2026-11-29 (FECHA_CORTE_CHI); este script quedó solo para consulta.»
- `centros`, `intercepciones` y `fueras_de_juego`: si ESPN los entrega se guardan con su valor (incluido el 0 real); si no, quedan vacíos (nunca 0) y la app los promedia sin contar los vacíos.
- `bajar_espn.py CHI <temporada>` revisa antes de borrar nada que ESPN haya traído todos los partidos **jugados** de Chile que ya están en la base desde el corte (los por jugar pueden reprogramarse). Las planillas de 2026 se reemplazan partido a partido: las de partidos que ESPN descarta se conservan de FBref. Si falta alguno, no escribe nada, muestra «CHI <temporada>: no se escribe nada; ESPN no trajo <n> partidos que ya están en <tabla>: …» y termina con código 1. Se vuelve a correr cuando ESPN los entregue.
- `cargar_supabase.py` no sube partidos de Chile con fecha ≥ corte ni reemplaza el calendario y las planillas de 2026, que son de ESPN.

## Catálogo de equipos

Supabase es la fuente de verdad: los nombres de equipo de todas las tablas deben ser los canónicos del catálogo.

- `equivalencia_equipos` (columnas `nombre_fuente,nombre`) mapea cada nombre de fuente al nombre canónico, y cada nombre canónico a sí mismo.
- `equipos.py` es el único lugar que normaliza nombres. Ignora tildes, mayúsculas y espacios en los extremos.
- La semilla es `equivalencia_equipos.csv`. `cargar_supabase.py` la sube completa a la tabla `equivalencia_equipos` antes de subir cualquier otra tabla.
- Los scripts homologan al escribir: `cargar_supabase.py` y `bajar_soccerdata.py` cambian `local`, `visita` (y `equipo` en jugadores) al nombre canónico antes de subir a `partidos`, `fbref_calendario` y `jugadores_partido`.
- `bajar_soccerdata.py` lee el catálogo desde la base (`equivalencia_equipos`), no desde el CSV.
- Se valida todo antes de escribir: si algún equipo no tiene equivalencia, el script imprime `Equipos sin equivalencia: [...]`, sale con código 1 y no escribe nada.

Para agregar un equipo o una variante de nombre:
1. Agrega una fila a `equivalencia_equipos.csv` (`nombre_fuente,nombre`).
2. Carga la semilla a la base con `cargar_supabase.py`.

### Migración de nombres

Las tablas ya cargadas con nombres no canónicos se corrigen con `homologar_supabase.py`, no con los scripts de carga.

Desde la carpeta del proyecto, con la clave secreta solo en la terminal (nunca en el código):
```
export SUPABASE_URL="https://hytahhpvixllmciwzybc.supabase.co"
export SUPABASE_KEY="sb_secret_..."
python3 supabase/homologar_supabase.py --simular    # 1.º: muestra qué cambiaría, no escribe en Supabase
python3 supabase/homologar_supabase.py --aplicar    # 2.º: sube la semilla y actualiza los nombres
```

- Sin ninguna opción el script se comporta como `--simular`.
- Lee `partidos`, `fbref_calendario`, `jugadores_partido`, `clima_partidos`, `pronosticos_backtest` y `estadio_habitual`. Una tabla que no existe se informa y se omite.
- Antes de planificar guarda un respaldo CSV de cada tabla leída en `./respaldos/<AAAAMMDD-HHMMSS>/`. La carpeta `respaldos/` está en `.gitignore`, así que los respaldos no se suben a git.
- Si hay nombres sin equivalencia, imprime `Equipos sin equivalencia: [...]` y sale con código 1.
- Si al homologar dos filas quedarían con la misma clave (`partidos` y `clima_partidos`: fecha, local, visita; `estadio_habitual`: equipo, desde; `pronosticos_backtest`: temporada, fecha, local, visita), imprime `Colisión de clave en <tabla>: <clave>` por cada una, sale con código 1 y no escribe nada (también en `--simular`).
- Cada ejecución crea su propia carpeta de respaldo. Si `<AAAAMMDD-HHMMSS>` ya existe, usa `<AAAAMMDD-HHMMSS>-2`, `-3`, ...; nunca sobrescribe un respaldo anterior.
- Si una escritura falla a mitad de `--aplicar`, el script no muestra traceback: imprime `Error al aplicar: <detalle>` y `Restaurar desde el respaldo: <carpeta>`, y sale con código 1.
- Si falla la relectura de verificación después de `--aplicar`, imprime `Error al verificar: <detalle>` y `Restaurar desde el respaldo: <carpeta>`, y sale con código 1. Los cambios ya quedaron aplicados; ejecutar `--simular` de nuevo muestra si queda algo por cambiar.
- Con `--aplicar`, al final vuelve a leer las tablas: si queda algún nombre fuera del catálogo lo lista y sale con código 1; si no queda ninguno imprime `Verificación: sin nombres fuera del catálogo`.

## Eventos y estadísticas por partido

Solo para consulta (ver «Fuentes de datos»): sin `--simular` no escribe. Fuente: las páginas de FBref guardadas en `~/soccerdata/data/FBref/match_<id>.html`. El script las **lee y no descarga nada**. El caché actual cubre 2024–2026; el script no filtra temporadas, así que procesa lo que haya en la carpeta.

Primero crea las tablas una sola vez: copia `supabase/migraciones/001_eventos_y_estadisticas.sql` en Supabase → SQL Editor → New query y ejecútalo.

Después, desde la raíz del repo:
```
.venv/bin/python extraer_eventos_fbref.py --simular   # lee y valida; muestra conteos por temporada y los partidos inconsistentes; no escribe
.venv/bin/python extraer_eventos_fbref.py             # sube: reemplaza cada temporada en eventos_partido y estadisticas_equipo_partido
```
- `--cache CARPETA` usa otra carpeta de páginas; `--csv CARPETA` además guarda `eventos_partido.csv` y `estadisticas_equipo_partido.csv`.
- La validación ocurre antes de escribir: un equipo sin equivalencia imprime `Equipos sin equivalencia: [...]`, sale con código 1 y no escribe nada.
- Un partido cuyos goles por evento no coinciden con el marcador de la página se informa y **no se sube**. Un caso típico son los partidos adjudicados en mesa (en FBref, marcador con `*`).
- Un gol en contra se asigna al equipo que lo suma; el jugador es quien lo anotó.

## Varias ligas (migración 002, E12)

`migraciones/002_ligas.sql` crea la tabla `ligas` (código, nombre, país, código ESPN, orden y si la temporada cruza el año) y agrega `liga` (por defecto `CHI`) a `partidos`, `fbref_calendario`, `eventos_partido`, `estadisticas_equipo_partido`, `jugadores_partido` y `equivalencia_equipos`, además de `torneo` y `fase` en `partidos` y `fbref_calendario`. No borra datos: lo anterior queda como Chile. Se corre una vez en el editor SQL de Supabase.

Carga de las otras ligas, con la clave secreta en el entorno:

```bash
python3 bajar_espn.py ARG 2026 --simular      # baja y valida, no escribe
python3 bajar_espn.py --todas 2024 2025 2026  # reemplaza esas temporadas de ARG, BRA, ENG, ESP, ITA, GER y FRA
python3 bajar_espn.py --todas 2026 --escudos  # actualizar la temporada en curso y guardar escudos nuevos
```

El script reemplaza por liga y temporada (nunca toca `CHI`) y no sube los partidos cuyos goles de eventos no cuadran con el marcador.

## Actualización incremental (migración 003, E13)

`migraciones/003_actualizaciones.sql` crea la tabla `actualizaciones` (inicio, fin, origen, estado, detalle). `actualizar.py` la usa:

```bash
python3 actualizar.py                  # todas las ligas, temporada en curso (solo lo que falta)
python3 actualizar.py CHI ENG          # algunas ligas
python3 actualizar.py --origen rutina  # como lo registran las corridas programadas
```

- Ligas ESPN: agrega los partidos terminados que faltan (partidos, eventos, estadísticas, planillas) y rehace el calendario de la temporada.
- Chile: mismo camino ESPN, pero solo desde el 2026-11-29: nunca agrega, cambia ni borra filas de partidos anteriores al corte (FBref) y no deja dos fuentes para el mismo partido.
- La app escribe con `SUPABASE_SECRET_KEY` (secrets de Streamlit). Los scripts siguen usando `SUPABASE_KEY` con la clave secreta, como siempre.

### Reserva de la corrida (migración 005, E14)

`migraciones/005_reserva_actualizacion.sql` crea la función `reservar_actualizacion(p_origen, p_espera_min, p_en_curso_max)` y un índice único parcial que impide dos filas `en_curso` a la vez. `actualizar.py` la llama (`db_supabase.rpc`) antes de escribir nada; bajo un candado de transacción (`pg_advisory_xact_lock`):

1. cierra como `error` («sin cerrar») las corridas `en_curso` de hace 20 minutos o más;
2. si queda una `en_curso`, o la última `ok` empezó hace menos de 15 minutos (la espera no aplica a `--origen rutina`), no inserta nada y devuelve el motivo, con la hora de inicio en hora de Chile: «Ya hay una actualización en curso. Empezó el 30-11-2026 08:55 (hora de Chile).» o «La última actualización fue hace 5 min; espera 15 min entre corridas. Empezó el …»;
3. si no, inserta la fila `en_curso` y devuelve su `id`.

Con la reserva rechazada, `actualizar.py` no actualiza nada, muestra el motivo y sale con código 0. La función es `security definer` y solo la ejecuta `service_role` (la clave secreta); `anon` y `authenticated` no la pueden llamar. Sin la migración 005 (la función no existe), `actualizar.py` sigue como antes: inserta su fila y la app mira la espera con `puede_correr`. Para deshacer: `drop function if exists reservar_actualizacion(text, int, int); drop index if exists actualizaciones_un_en_curso_idx;`.

## Archivo de pronósticos (migración 006, A1)

`migraciones/006_archivo_pronosticos.sql` crea `pronosticos_archivo`, el historial de lo que el modelo dijo antes de cada partido de la próxima fecha (`pronosticos_ml` se reescribe cada día). Se corre una vez en el editor SQL. Una fila por partido y foto distinta: `mercados` (24 mercados) y `variables` (entradas del modelo por equipo) en `jsonb`, y `huella` (sha256) para no repetir fotos sin cambios. `python -m modelo.pronosticar --guardar` la llena después de escribir `pronosticos_ml`; sin la migración avisa «falta aplicar la migración 006; no se archivó» y sigue, y cualquier otro error termina con código 1.

Protección en la base: un trigger pone `generado` y rechaza partidos con fecha anterior a hoy (Chile); otros impiden UPDATE, DELETE y TRUNCATE; `anon` y `authenticated` solo leen y `service_role` solo lee e inserta. Ocupa unos 40 KB por corrida como máximo. Para deshacer: `drop table pronosticos_archivo; drop function pronosticos_archivo_antes_insert(), pronosticos_archivo_inmutable();`.

## Cuotas de referencia (migración 007, E9)

`migraciones/007_cuotas.sql` crea la tabla `cuotas_ml` (clave `liga, fecha, local, visita, mercado, casa`; `cuota > 1`; lectura pública con RLS; escribe solo `service_role`). Guarda únicamente la última cuota de cada partido, mercado y casa, y `python -m cuotas.bajar --guardar` borra las de fechas pasadas en cada corrida, así que la tabla queda en unos cientos de filas. Se corre una vez en el editor SQL de Supabase; sin ella la página Pronósticos funciona igual, sin columna de cuotas. Para deshacer: `drop table cuotas_ml;`.

## Archivo de cuotas (migración 008)

`migraciones/008_cuotas_archivo.sql` crea `cuotas_archivo`, con las mismas columnas y clave que `cuotas_ml`, pero sin borrar nada: guarda la **última cuota bajada antes de cada partido** para comparar el modelo con la casa en `/historial/` del sitio. `python -m cuotas.bajar --guardar` la actualiza (upsert) en cada corrida con las filas de hoy en adelante; como la corrida es a las 08:00 de Chile, el día del partido queda la cuota de esa mañana. La base rechaza escribir o modificar partidos de un día ya pasado en Chile, y cualquier DELETE o TRUNCATE (triggers); lectura pública, `service_role` solo con SELECT, INSERT y UPDATE. Al aplicarla copia lo que haya en `cuotas_ml` de hoy en adelante. Sin la migración, `cuotas.bajar` avisa «no existe cuotas_archivo» y sigue; el sitio no muestra la comparación. Para deshacer: `drop table cuotas_archivo; drop function cuotas_archivo_antes_escribir(), cuotas_archivo_inmutable();`.
