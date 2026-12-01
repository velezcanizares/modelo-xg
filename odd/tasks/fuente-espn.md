# ESPN como fuente única desde la jornada 29 de 2026 (Chile)

Chile deja de cargarse desde FBref. Desde la jornada 29 de 2026 (partidos con fecha ≥ 2026-11-29) todo lo de Chile viene de ESPN, igual que las otras 7 ligas. Lo anterior a esa fecha se conserva de FBref, salvo las planillas de jugadores de 2026, que se recargan desde ESPN para que cada jugador tenga un solo nombre en la temporada.
Equipo: orquestador (Opus 5.5), `implementador` (Sonnet 5.5) y `explorador` (Haiku 5.5). El cargador ESPN (`bajar_espn.py`, `actualizar.py`) lo creó otro agente; durante este trabajo no debería tocarlo.

## Specs

- **S1** (usuario, literal): "ESPN para todo".
- **S2** (usuario, cuestionario): "FBref hasta el 28-11, ESPN desde la jornada 29, y planillas 2026 desde ESPN (recomendado)". Pregunta del usuario: "Hay algun problema en dejar la fuente fbref para los datos que uya están?"
- **S3** Corte: `FECHA_CORTE_CHI = 2026-11-29`, en un solo lugar del código.
  - **Partidos de Chile con fecha < corte:** `partidos`, `fbref_calendario`, `eventos_partido` y `estadisticas_equipo_partido` se quedan con FBref y ningún cargador los modifica ni los borra.
  - **Partidos de Chile con fecha ≥ corte:** todo viene de ESPN (`match_id` "espn_<id>").
  - **Excepción:** `jugadores_partido` de Chile 2026 viene de ESPN en todas las fechas de la temporada, partido a partido. Si ESPN descarta un partido porque sus eventos no cuadran con el marcador, se conserva su planilla de FBref (L44).
- **S4** Una sola fuente por partido: para cada tabla de detalle (`eventos_partido`, `estadisticas_equipo_partido`, `jugadores_partido`) y cada partido de Chile (temporada, fecha, local, visita), todas las filas tienen el mismo tipo de `match_id`: ESPN, o FBref hexadecimal.
- **S5** Código:
  - **`bajar_espn.py`:** Chile deja de estar bloqueado. Para Chile, la carga histórica solo escribe partidos con fecha ≥ corte, más las planillas de 2026 completas.
  - **`actualizar.py`:** Chile usa el mismo camino ESPN que las demás ligas, respetando S3: nunca borra ni reemplaza filas de Chile con fecha < corte, salvo las planillas de 2026.
  - **Scripts FBref de Chile** (`bajar_soccerdata.py`, `extraer_eventos_fbref.py`): ya no escriben en Supabase. Sin `--simular`, terminan con código 1 y el mensaje exacto "Chile se carga desde ESPN desde el 2026-11-29 (FECHA_CORTE_CHI); este script quedó solo para consulta." El modo `--simular` sigue funcionando.
- **S6** App y modelo:
  - **Columnas `centros`, `intercepciones` y `fueras_de_juego`:** si ESPN las trae se guardan con su valor (incluido el 0 real); si no las trae, quedan vacías, nunca en 0. La app promedia sin contar los vacíos. (Decisión del usuario en L7; antes decía que en ESPN siempre quedaban vacías, pero ESPN las trae en el 100 % de las filas de las otras 7 ligas, L5.)
  - **Modelo:** sigue funcionando con las dos fuentes, porque las variables que usa coinciden entre FBref y ESPN.
- **S7** Migración de datos, por MCP y después de que el código esté en `main`:
  1. Respaldo en CSV de las filas de Chile que se van a borrar (local, fuera de git).
  2. Jornada 29 (29-11): borrar las filas FBref de eventos, estadísticas y planillas de esos 6 partidos e insertar las de ESPN.
  3. Planillas de Chile 2026: borrar las filas FBref e insertar todas las de ESPN.
  4. Verificar S4 (0 partidos con dos fuentes), el cruce de goles con marcador en todos los partidos y los conteos por temporada.

- **S8** Protección ante cargas incompletas de `bajar_espn.py` para Chile (avisos R3-002 y R4-001 de la revisión, L6; decisión del usuario en L7):
  - Antes de borrar nada, para cada tabla (`partidos`, `fbref_calendario`, `eventos_partido`, `estadisticas_equipo_partido` y `jugadores_partido` fuera de 2026), todo partido **jugado** (fecha, local, visita) de Chile que ya está en la base con fecha ≥ corte tiene que venir en la carga nueva. Los partidos por jugar del calendario no se revisan, porque pueden reprogramarse. Las planillas de 2026 tampoco se revisan, porque se reemplazan partido a partido y nada se pierde (L44).
  - Si falta alguno, no se escribe ni se borra nada de Chile en esa temporada, se informa "CHI <temporada>: no se escribe nada; ESPN no trajo <n> partidos que ya están en <tabla>: <local>–<visita> (<fecha>), …" (hasta 8) y el script termina con código 1.
  - Pruebas: los tres casos que propuso el verificador (borde de medianoche en Santiago, jornada 29 con filas FBref que pasan a ESPN sin dos fuentes, e idempotencia de `bajar_espn CHI 2026`), más una carga ESPN incompleta que no escribe nada.
- **S9** `supabase/cargar_supabase.py` respeta S3 (aviso 2 del verificador, L5; decisión del usuario en L7): no sube partidos de Chile con fecha ≥ corte, no reemplaza el calendario de la temporada 2026 ni las planillas de 2026 (que son de ESPN) y lo informa en la salida. Las temporadas anteriores se cargan igual que antes.

## Tasks

| ID | Specs | Ruta | Estado | Commit |
|---|---|---|---|---|
| F1 | S3-S6 | explorador RED → implementador → GREEN + docs | hecho; verificado (L5) y revisión nativa aprobada (L6) | 216c7af, ede49f1 |
| F3 | S6, S8, S9 | protecciones, cargar_supabase y texto de S6: orquestador inline, RED → GREEN + docs (Risk: item 1) | hecho (807 passed); verificado (L8) y revisión nativa aprobada | 10651a0 + corrección L8 |
| F4 | S3, S8 | ajuste de la protección y planillas 2026 partido a partido (Risk: item 1) | hecho (895 passed); verificado (L45) | de5cb78 + corrección L45 |
| F2 | S7 | migración por MCP con respaldo y verificación (Risk: item 1) | hecho (L46) | — |

## Log

- **L1** (usuario): "ESPN para todo".
- **L2** Exploración (solo lectura): `bajar_espn.py` (histórico, excluye Chile en `:468-469`) y `actualizar.py` (incremental, con rama propia de Chile en `:251-282`). Las actualizaciones automáticas no están en el repo. Duplicados: los `match_id` hexadecimales de FBref y los "espn_" de ESPN nunca se reemplazan entre sí.
- **L3** Comparación real FBref frente a ESPN (2 partidos del 28-11, 4 equipos): córners, faltas, tiros y tiros al arco idénticos; posesión igual salvo redondeo; tarjetas totales iguales. Nombres de jugadores con coincidencia exacta del 81 % al 94 % (por ejemplo, "pepe" y "gedeon diaz" difieren).
- **L4** (usuario): eligió el corte en la jornada 29 con las planillas de 2026 desde ESPN, y que el cambio lo haga este equipo.
- **L5** Verificación independiente de F1 (gentle-ai-verify): S3, S4 y S5 cumplidos, 804 passed. Probó por consulta de solo lectura que ESPN trae centros, intercepciones y fueras de juego en el 100 % de las filas de las otras 7 ligas, lo que contradice el texto de S6. Avisos: `bajar_soccerdata.py` usa `--probar` (no `--simular`); `supabase/cargar_supabase.py` todavía reemplaza la temporada completa de Chile desde los CSV de FBref y rompería S3; una planilla de un partido que ESPN descarta se pierde.
- **L6** Revisión nativa aprobada (lineage review-84bf4ece460366f8), con 3 avisos: R3-001 (falta la prueba de un partido posterior al corte con filas FBref), R3-002 (el reemplazo de planillas 2026 no revisa que la carga esté completa) y R4-001 (`borrar_desde_corte` borra partidos que la corrida no repone si ESPN falla).
- **L7** (usuario, cuestionario): S6 "Guardar los valores reales"; protecciones "Sí, agregar protecciones"; `cargar_supabase.py` "Bloquear Chile después del corte"; copias del Finder con " 2" "Sí, borrarlas" (107 archivos no versionados, borrados).
- **L8** F3: revisión nativa aprobada (review-a483df506a4adee6) con un aviso aceptado: la protección no tiene forma de saltarse, así que un partido que ESPN reprograme o renombre frena las cargas de la temporada hasta corregir la base (es la decisión de S8). Verificación independiente: S6, S8 y S9 cumplidos, 805 passed. Se corrigieron sus avisos: una descarga ESPN vacía con datos ya cargados ahora sale con código 1 y el mensaje de S8; con más de 8 faltantes, la lista termina en ", …"; se actualizó el comentario de `app/equipos_stats.py`. 2 pruebas nuevas, 807 passed. Pendiente para F2: comprobar con `bajar_espn.py CHI 2026 --simular` y una lectura de la base que las claves (fecha, local, visita) de las planillas FBref de 2026 coinciden con las de ESPN; si no, la protección frena la carga.
- **L9** F2, chequeo de solo lectura (con `procesar` de ESPN y la base real): (1) los 6 partidos de la jornada 29 tienen hoy eventos, estadísticas y planillas de FBref (ids hexadecimales; el extractor FBref se volvió a correr después de L31 de app-estadisticas); (2) en la jornada 30 (por jugar) ESPN y la base difieren: La Serena–Audax es el 05-12 en ESPN y el 06-12 en la base, y las horas son 18:00 en ESPN y 20:30 en la base (FBref); (3) ESPN descarta 2 partidos de 2026 porque sus eventos no cuadran con el marcador: Everton–U. La Calera (02-02, 3–0) y U. La Calera–Cobresal (09-02, 0–3). La protección S8 frenaba la carga por (2) y por (3).
- **L44** (usuario, cuestionario): partidos por jugar "Revisar solo los jugados"; planillas "Conservar esas 2 de FBref". Se ajustan S3 y S8 (F4). Con el cambio, la protección pasa contra la base real (solo lectura): "la carga pasaría".
- **L45** F4: verificación independiente sin bloqueos (S3 y S8 cumplidos, 894 passed, 12 pruebas propias del verificador). La revisión nativa no estuvo disponible por los archivos sin versionar de las herramientas del otro agente (L40). Se corrigieron sus avisos: un `marcador` vacío cuenta como partido por jugar (prueba nueva; RED → GREEN) y los textos de `LEEME` y de `bajar_espn.py` describen el reemplazo partido a partido; 895 passed. Pendiente para el paso 4 de S7: comprobar que ningún partido quede con dos fuentes en las planillas por fechas distintas entre FBref y ESPN (aviso 2). Respaldo previo a F2: `respaldos/f2_chile_2026_20261201_145513/`.
- **L46** F2 hecho por MCP, con el OK del usuario ("OK, ejecutar") después de ver el SQL. Respaldo previo: `respaldos/f2_chile_2026_20261201_145513/`. El SQL se generó desde la carga ESPN de `bajar_espn.procesar`, pasando por `revisar_carga_completa`, y antes se comprobó que ninguna tabla tiene claves foráneas ni triggers sobre estas 5.
  - Transacción 1: desde el corte se reemplazaron 6 partidos, 14 filas de calendario, 57 eventos y 12 filas de estadísticas.
  - Transacción 2: los 7.130 ESPN se cargaron primero en una tabla temporal (`f2_staging_jugadores`, ya borrada). Después, en una sola transacción, se borraron las planillas de los 230 `match_id` que trae ESPN y se insertaron esas filas.
  - Verificación:
    - 0 partidos con dos fuentes en eventos, estadísticas y planillas.
    - Toda planilla de 2026 tiene su partido, y ningún partido quedó con planillas en dos fechas (aviso 2 de L45).
    - Desde el corte, todo es ESPN (0 eventos FBref).
    - Los goles de los eventos cuadran con el marcador en los 230 partidos de 2026.
    - Las planillas de 2026 quedaron con 7.130 filas ESPN (230 partidos) y 59 de FBref (los 2 que ESPN descarta).
  - Hallazgo anterior a esta migración (2024 y 2025 no se tocaron): 86 partidos de 2024 y 49 de 2025 de `eventos_partido` no cruzan con `partidos` por (fecha, local, visita), probablemente por diferencias de fecha entre FBref y `resultados_chile.csv`. La app cruza por (temporada, local, visita), así que no la afecta. Queda para revisar.
