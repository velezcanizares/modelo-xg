# Changelog

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Sin publicar]

### Agregado
- Repositorio git en `main` (T0).
- `.gitignore` con entorno virtual, cachés, credenciales (`.env`, `.streamlit/secrets.toml`) y respaldos locales (T0).
- `requirements.txt` con las dependencias de los scripts y de las pruebas (T0).
- Agentes del equipo en `.pi/agents/`: `implementador` (Sonnet 5.5) y `explorador` (Haiku 5.5) (T0).
- Suite de pruebas con pytest en `tests/` (T0).
- `equipos.py`: único módulo que normaliza nombres de equipos, con `cargar_equivalencias`, `normalizar`, `homologar` y la excepción `EquipoSinEquivalencia` (T1).
- Migración `supabase/homologar_supabase.py` (T3): respalda cada tabla con nombres de equipo en `respaldos/<AAAAMMDD-HHMMSS>/` (CSV) antes de planificar; `--simular` (por defecto) muestra `tabla.columna: crudo -> canónico (n filas)` y no escribe en Supabase; `--aplicar` sube la semilla a `equivalencia_equipos` y actualiza los nombres no canónicos; antes de escribir detecta colisiones de clave en `partidos`, `clima_partidos`, `estadio_habitual` y `pronosticos_backtest` (`Colisión de clave en <tabla>: <clave>`, código 1); si una escritura falla a mitad de `--aplicar`, imprime `Error al aplicar: <detalle>` y `Restaurar desde el respaldo: <carpeta>` y sale con código 1, sin traceback; si falla la relectura de verificación posterior, imprime `Error al verificar: <detalle>` y `Restaurar desde el respaldo: <carpeta>` y sale con código 1; cada ejecución crea su propia carpeta de respaldo, con sufijo `-2`, `-3`, ... si la marca de tiempo ya existe; al final vuelve a leer y verifica (`Verificación: sin nombres fuera del catálogo`, o código 1 con la lista de sobrantes); omite con aviso las tablas que no existen (T3).
- `db_supabase.actualizar(tabla, valores, **filtros)`: actualiza las filas que cumplen los filtros y devuelve cuántas cambiaron (T3).

- Tendencias de la liga v1 (E2): `app/estadisticas.py` con los cálculos de S10 (excluye partidos ADJ, histórico, ventanas de forma y ranking por equipo), `app/datos.py` (lectura con `db_supabase.leer` y caché de 1 hora), `app/graficos.py` (gráficos Plotly con la paleta del boceto 03), `app/app.py` (pantalla con filtros, pestañas Más/menos goles, Ambos marcan y Localía, y distribución de goles) y `app/requirements.txt` liviano. Se ejecuta con `streamlit run app/app.py`; documentación en `app/LEEME.md` (E2).
- Pruebas de la pantalla y los gráficos en `tests/test_app_tendencias.py` (AppTest con `db_supabase` falso, sin red) (E2).
- Rediseño de Tendencias con foco en la temporada elegida (E2c, S14, S15, S17): «Mapa de calor de goles por minuto» (tramos × jornadas, con equipo y selector a favor/en contra, y % por tramo; datos de `eventos_partido`), «Forma de <equipo>» (últimos 5 o 10 partidos, o 10 con ponderada), «Localía por equipo» de la temporada y escudos desde `escudos/` (`app/escudos.py`, con `nombre_archivo`, `ruta` y `data_uri`; sin escudo se muestra el nombre). Pruebas en `tests/test_estadisticas_e2c.py`, `tests/test_escudos.py` y `tests/test_app_tendencias.py` (E2c).
- Extracción de eventos y estadísticas por partido desde las páginas FBref guardadas (E4, S16): `extraer_eventos_fbref.py` (`--simular`, `--cache`, `--csv`), que llena `eventos_partido` (goles, penales, goles en contra, tarjetas) y `estadisticas_equipo_partido` (posesión, faltas, córners, centros, intercepciones, fueras de juego, tiros, tiros al arco y atajadas). Valida nombres con el catálogo, excluye los partidos cuyo marcador no coincide con los eventos y reemplaza cada temporada solo después de validar todo. Migración `supabase/migraciones/001_eventos_y_estadisticas.sql` y pruebas en `tests/test_extraer_eventos_fbref.py` con páginas sintéticas en `tests/fixtures/fbref/` (E4).

- Página Equipos (E10, S18-S21): `app/pagina_equipos.py` con el tablero comparativo del boceto 03 (córners, tarjetas, tiros al arco y faltas por equipo, con percentil en la columna, ▲/▼ en los 3 valores extremos, ordenable, equipo resaltado y fila de promedio), indicadores de liga con delta frente al histórico, ranking de árbitros con muestra baja y «¿En qué minuto salen las tarjetas?». Filtro de condición Todos/Local/Visita. Cálculos puros en `app/equipos_stats.py` (sin Streamlit). Pruebas en `tests/test_equipos_stats.py` (33) y `tests/test_app_equipos.py` (7, AppTest con `db_supabase` falso de 16 equipos) (E10).
- Tablero agrupado (E10, S22): el tablero de Equipos es una tabla HTML con encabezados en dos niveles (Córners, Tarjetas, Tiros y Faltas), selector «Ordenar por» con «Sentido» (mayor a menor o menor a mayor; vacíos al final y empates por equipo), aviso de desplazamiento bajo 900 px y la tabla plana de datos en el expander «Ver tabla de datos». Función pura `ordenar_tablero` en `app/equipos_stats.py`; pruebas en `tests/test_equipos_stats.py` y `tests/test_app_equipos.py` (E10, S22).
- Ficha de equipo (E10, S23): con un equipo en «Equipo a resaltar», aparece «Ficha de <equipo>» entre los indicadores de liga y el tablero, con escudo, PJ, temporada y posesión media; 4 indicadores frente a la liga con diferencia y puesto N.º de n; y las secciones Córners, Tarjetas, Tiros y eficacia (dos gráficos) y Faltas, con barras del equipo, liga y histórico. Funciones puras `ficha_kpis`, `ficha_lineas` y `ficha_valores` en `app/equipos_stats.py`; gráfico `ficha_barras` en `app/graficos.py`; pruebas en `tests/test_equipos_stats.py` y `tests/test_app_equipos.py` (E10, S23).

- Páginas Jugadores y Posiciones (E11): `app/pagina_jugadores.py` con goleadores, asistidores, goles + asistencias y tarjetas por jugador (amarillas, segundas amarillas, rojas, conteo por tramo de minutos, tramo más frecuente y gráfico «¿En qué minuto ve las tarjetas?» frente a la liga), con filtro de equipos «Todos», «Los 6 primeros de la tabla» o un club; `app/pagina_posiciones.py` con la tabla de posiciones por temporada y hasta una jornada, con los primeros resaltados. Cálculos puros en `app/jugadores_stats.py` y `app/posiciones.py`; `app/datos.py` agrega `cargar_jugadores` (filtra la temporada en Supabase) y `cargar_catalogo`. Pruebas en `tests/test_posiciones_jugadores.py` (12) (E11).
- Página Equipos: control «Equipos» (Todos / 6 primeros) que limita el tablero a los 6 primeros de la tabla al cierre de la selección; los indicadores de liga no cambian (E11).

### Cambiado
- `graficos.minutos_tarjetas_barras` acepta `nombre_ref` para nombrar el trazo de referencia (por defecto «Histórico») (E11).
- Las planillas de jugadores se homologan con el catálogo antes de cruzarlas con `partidos`: FBref usa nombres largos («Universidad Católica») y sin homologar más de la mitad de las filas de 2026 no cruzaba (E11).
- La app tiene dos páginas con `st.navigation` en `app/app.py`: Tendencias (`app/pagina_tendencias.py`, sin cambios de comportamiento) y Equipos. `app/datos.py` agrega `cargar_equipos` para las estadísticas por equipo (E10). `app/requirements.txt` suma `jinja2`, que Streamlit necesita para dar formato con colores al tablero de Equipos (E10).
- `equivalencia_equipos.csv` es la semilla completa del catálogo: 53 filas, con todas las variantes de `armar_base_chile.py` y `completar_base_chile.py` y una fila por cada nombre canónico que apunta a sí mismo (T1).
- `homologar` lanza `EquipoSinEquivalencia` con el mensaje `Equipos sin equivalencia: [...]` y no modifica el DataFrame de entrada. `completar_base_chile.py` imprime ese mensaje y sale con código 1 (T1).
- `armar_base_chile.py` lee el catálogo desde `equipos.py` y ya no sobrescribe `equivalencia_equipos.csv` con una lista parcial (T1).
- `supabase/cargar_supabase.py` sube primero la semilla completa a `equivalencia_equipos` y homologa `partidos`, `fbref_calendario` y `jugadores_partido` (`local`, `visita` y `equipo`) antes de subir (T2).
- `bajar_soccerdata.py` lee el catálogo desde la base (`cargar_catalogo`) y homologa calendarios y jugadores antes de escribir (T2).
- Si un equipo no tiene equivalencia, `cargar_supabase.py` y `bajar_soccerdata.py` imprimen `Equipos sin equivalencia: [...]`, salen con código 1 y no escriben nada en Supabase. Se valida todo antes de la primera escritura (T2).

### Eliminado
- Gráficos de evolución por temporada (Más/menos goles y Ambos marcan), resultado por temporada y local vs visita por temporada (Localía). El histórico queda como línea punteada de referencia (E2c, S17).
- Diccionarios duplicados `EQUIVALENCIA` (en `armar_base_chile.py`) y `EQUIVALENCIA_EXTRA` (en `completar_base_chile.py`), junto con las funciones `sin_tildes` y `normalizar` de `completar_base_chile.py` (T1).

### Pendiente
- Ejecución de `homologar_supabase.py` contra Supabase (T4): la hace el usuario con su clave secreta, primero `--simular` y después `--aplicar`.
