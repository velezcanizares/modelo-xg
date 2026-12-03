# App de estadísticas: Tendencias, Previa del partido, Equipos, Jugadores y Posiciones

App Streamlit de `app/` que lee la base de Supabase del proyecto y dibuja estadísticas de la Primera División de Chile. Sus páginas se eligen con `st.navigation` en `app/app.py`:

- **Tendencias** (`app/pagina_tendencias.py`): tendencias de goles y localía, hechas sobre el boceto 03 «Por mercado» (`design/tendencias-liga/03-por-mercado.html`).
- **Previa del partido** (`app/pagina_previa.py`, url `previa`, segunda en el menú): informe guiado de un partido por jugar, hecho sobre el boceto 03 «Informe guiado» (`design/previa-partido/03-informe-guiado.html`).
- **Equipos** (`app/pagina_equipos.py`): tablero comparativo de córners, tarjetas, tiros y faltas por equipo, hecho sobre el boceto 03 «Tablero comparativo» (`design/equipos/03-tablero-comparativo.html`).
- **Jugadores** (`app/pagina_jugadores.py`): goleadores, asistidores y tarjetas por jugador con su minuto.
- **Posiciones** (`app/pagina_posiciones.py`): tabla de posiciones por temporada y hasta una jornada.

## Ligas (E12)

- **Selector «Liga»** en la barra lateral: Chile, Argentina, Brasil, Inglaterra, España, Italia, Alemania y Francia (tabla `ligas` de la base). Todas las páginas leen solo la liga elegida (`datos.liga_actual()`, columna `liga` en Supabase) y al cambiarla se reinician los filtros.
- **Temporadas:** en Europa se muestran como «2025-26» (la temporada se guarda con el año en que empieza). En Argentina cada torneo es una temporada: «2025 Apertura», «2025 Apertura (playoffs)», «2025 Clausura», «2025 Clausura (playoffs)»; un año sin torneos (2024) aparece como «2024».
- **Fuente:** Chile, FBref; las demás ligas, la API pública de ESPN (`bajar_espn.py`). La jornada de las ligas ESPN es aproximada: el número de partido de cada equipo en la fase regular (un partido postergado cae en una jornada posterior). Los minutos por jugador salen de titularidad, cambios y rojas (hasta el 90).
- La tabla de posiciones usa solo la fase regular.

## Actualizar datos (E13)

- En la barra lateral: «Última actualización: <fecha y hora de Chile> (correcta / con errores / en curso)» y el botón **Actualizar datos**, que trae de ESPN los partidos nuevos de todas las ligas (cerca de 1 minuto) y limpia la caché de la app.
- Para escribir, la app necesita `SUPABASE_SECRET_KEY` en sus secrets (Streamlit Cloud → Settings → Secrets); sin ella el botón avisa y no hace nada. Entre una corrida y la siguiente deben pasar 15 minutos.
- Muchos usuarios a la vez (E14): en cada servidor de Streamlit hay un candado compartido entre sesiones. Si otra sesión ya está actualizando, el clic responde enseguida «Ya hay una actualización en curso; los datos se refrescan solos al terminar.» sin consultar la base. El botón queda deshabilitado mientras corre la actualización iniciada por esa sesión. Entre servidores y frente a las rutinas decide la base (`reservar_actualizacion`, migración 005): si no concede la corrida, la app muestra su motivo con la hora de inicio en hora de Chile y no escribe nada.
- Además corre sola los lunes y jueves a las 00:00 y los sábados a las 20:00 (hora de Chile). Cada corrida queda en la tabla `actualizaciones`.

## Tendencias de la liga: qué muestra

- **Encabezado**: "Datos hasta el <fecha del último partido> · <n> partidos" de la temporada elegida.
- **Filtros**: temporada (2020–2026, por defecto la última), jornadas desde–hasta, equipo a resaltar y ventana de forma (Últimos 5, Últimos 10 o Ponderada por recencia).
- **Pestaña «Más/menos goles»**: selector de línea (más de 1,5, 2,5 o 3,5), métrica grande con su delta frente al histórico, goles por jornada (forma e histórico como línea punteada) y ranking por equipo con escudos.
- **Pestaña «Ambos marcan»**: métrica y ranking, con la valla invicta como marcador secundario.
- **Pestaña «Localía»**: % local, empate y visita frente al histórico y «Localía por equipo» de la temporada elegida (goles a favor y en contra por partido, de local y de visita).
- **Debajo de las pestañas**:
  - «Forma de <equipo>»: solo con un equipo elegido. Últimos 5 o 10 partidos (con «Ponderada» son 10, si el equipo los tiene), con fecha, rival, condición, marcador, si pasó la línea y si marcaron ambos. Resumen: «X de los últimos K pasaron <línea> · ambos marcaron en Y».
  - «Mapa de calor de goles por minuto»: filas los tramos 0-15, 16-30, 31-45+, 46-60, 61-75 y 76-90+, y columnas las jornadas de la temporada; cada celda son los goles de ese tramo en esa jornada. A la derecha, el % de los goles de la temporada en cada tramo. Sin equipo elegido muestra la liga; con equipo, sus partidos y un selector «A favor / En contra». Usa la tabla `eventos_partido` y muestra minutos desde 2024.
  - Distribución de goles por partido (0 a 6+): temporada en barras y histórico en línea punteada.
- **Escudos**: `escudos/<equipo>.png`, en la raíz del repo. Se generan con `python3 bajar_imagenes.py --todos --solo-escudos` y van al repo de GitHub. Donde aparecen: ranking por equipo, tablas por equipo, localía por equipo y junto al equipo elegido en «Forma de <equipo>». Un equipo sin escudo se muestra solo con el nombre, y si la carpeta no existe la página sigue igual.
- **Histórico**: solo aparece como línea punteada de referencia en los gráficos de la temporada elegida. No hay gráficos de evolución por temporada ni de localía por temporada.
- Las tablas de cada gráfico están en «Ver tabla de datos». Los números usan coma decimal.

## Previa del partido: qué muestra (E7, S28)

Usa la liga elegida en la barra lateral. Todo se calcula sobre la temporada del partido, sin partidos ADJ.

- **Partidos de la jornada <n>** (S29, vista panorámica de la fecha; reemplaza al selector de S28): todos los partidos por jugar de la próxima jornada (filas de `fbref_calendario` sin marcador y con fecha desde hoy; la jornada es la del primero por fecha y hora, y si el calendario no trae jornada, los 7 días desde ese partido, con el título «Partidos por jugar»). Van en tarjetas agrupadas por día («Sábado 5 de diciembre · 3 partidos»), en una grilla de 4 columnas (Streamlit las apila en pantallas angostas). Cada tarjeta lleva la hora rotulada «Hora de Chile», escudos, local y visita, estadio, árbitro o «Por confirmar» y el dato del modelo «Modelo · más de 2,5 goles» de `pronosticos_ml` («59,1 %»), o «Sin pronóstico». El botón «Ver previa» elige el partido y abre su previa debajo; el elegido dice «✓ Viendo» y tiene un borde más grueso. Por defecto, el primero por fecha y hora. Sin partidos por jugar: «No hay partidos por jugar en esta liga».
- **Hora de Chile**: `fbref_calendario` guarda fecha y hora en la hora local de la liga (FBref en Chile; `bajar_espn.py` convierte el instante UTC de ESPN a la zona de `bajar_espn.LIGAS`). La app ubica fecha + hora en la zona de la liga (`previa_stats.ZONAS_LIGA`, igual a la de `bajar_espn.LIGAS`) y la convierte a America/Santiago, como `modelo_app.hora_chile`, con horario de verano. Chile queda igual; en las ligas extranjeras el día puede cambiar (las 02:00 del domingo en Madrid son las 22:00 del sábado en Chile), y las tarjetas se agrupan por el día en Chile. El encabezado de la previa usa la misma hora.
- **Encabezado**: escudos, local y visita, fecha larga, hora de Chile, estadio, jornada y temporada, y árbitro, o «Por confirmar». A la derecha, «Datos hasta el <fecha> · <n> partidos de <temporada>» y la fecha del pronóstico del modelo.
- **Índice** «Preguntas del informe» en la barra lateral, con enlaces a cada sección, y el bloque **«En 30 segundos»** con una línea por pregunta y su insignia: «↑ Mejor que el promedio», «≈ Orientativo», «◐ En parte mejor que el promedio» o «● Datos reales».
- **Las 8 preguntas**, cada una con su conclusión de una línea arriba del gráfico, un expander «Ver los datos como tabla» y otro «¿Cómo leer esta sección?»:
  1. ¿Habrá más de 2,5 goles? Más de 1,5 / 2,5 / 3,5: modelo, % de los partidos de cada equipo en la temporada, cara a cara desde 2020 y la liga punteada; goles esperados por el modelo.
  2. ¿Ambos marcan? Ambos marcan, cada equipo marca y más de 1,5 propios; valla invicta de cada equipo frente a la liga.
  3. ¿En qué minutos suelen caer los goles? % de los goles de un equipo y de los que recibe el otro por tramo (0-15 … 76-90+), con la liga punteada; un selector cambia qué equipo ataca.
  4. ¿Cuántos córners habrá? Propios de cada equipo (3,5 / 4,5 / 5,5) y del partido (8,5 / 9,5 / 10,5).
  5. ¿Cuántas tarjetas habrá? Del partido (3,5 / 4,5 / 5,5) y de cada equipo (1,5 / 2,5); árbitro: tarjetas por partido, % sobre 4,5 y n en la temporada y desde la primera con datos, con «muestra baja» bajo 8 partidos. Sin árbitro, «Árbitro por confirmar» y la referencia de la liga.
  6. ¿Cómo llegan los dos equipos? Últimos 5 de cada uno, o el local de local y la visita de visita (fecha, rival con escudo, cancha, marcador, G/E/P, goles, ✓/✗ más de 2,5 y ambos marcan, córners y tarjetas).
  7. ¿Qué dice el cara a cara? Partidos desde 2020 con sus goles y la línea de 2,5; victorias por equipo, sin importar la cancha.
  8. ¿Qué dice el modelo en todos los mercados? Los 24 mercados con «Modelo: más / sí», «Menos / no» (1 − probabilidad), % de cada equipo, liga y validación; filtro por familia y «Solo los <k> mejores que el promedio».
- **Pronóstico**: de `pronosticos_ml` para ese partido. «Mejor que el promedio»: los mercados que en `validacion_ml` mejoran a `liga` y a `liga_condicion`; las conclusiones de los demás terminan en «Solo orientativo: este mercado no superó a las referencias en la validación.».
- **Estados**: «Cargando la previa desde Supabase…» mientras carga; si Supabase falla, «No se pudieron leer los datos de Supabase: …» con qué revisar. Sin pronóstico (ligas sin modelo), las conclusiones salen solo de frecuencias, con el aviso «Sin pronóstico del modelo para este partido: …». Un equipo con menos de 5 partidos en la temporada o que no jugó la temporada anterior de la liga lleva el aviso «<equipo> tiene pocos datos: … Sus conclusiones son menos firmes.».
- Cálculos en `app/previa_stats.py` (sin Streamlit), que reutiliza `estadisticas`, `equipos_stats` y `modelo_app`; gráficos `previa_barras`, `previa_minutos` y `previa_cara_a_cara` en `app/graficos.py`. Pruebas en `tests/test_previa_stats.py` y `tests/test_app_previa.py`.

## Equipos: qué muestra

Usa los mismos filtros de temporada, jornadas y equipo a resaltar que Tendencias, y agrega **Condición** (Todos, Local, Visita), que restringe las filas de cada equipo a sus partidos de local o de visita. Para los árbitros y los minutos de tarjetas la condición no aplica: solo cuentan la temporada y las jornadas.

- **Encabezado**: título «Equipos», bajada y «Datos hasta el <fecha> · <n> partidos».
- **Indicadores de liga** (5): córners por partido; % de partidos sobre la línea de córners elegida; tarjetas por partido; % sobre la línea de tarjetas elegida; goles por tiro al arco. Cada uno muestra su delta frente al histórico (temporadas anteriores con datos, desde 2024); sin histórico, dice «sin histórico para comparar».
- **Ficha de equipo** (S23): aparece entre los indicadores de liga y el tablero cuando «Equipo a resaltar» tiene un equipo. Sin equipo, una línea dice «Elige un equipo en «Equipo a resaltar» para ver su ficha.». Si el equipo no tiene partidos en la selección, lo dice en una línea.
  - **Encabezado**: escudo (si existe en `escudos/`), «Ficha de <equipo>», y debajo PJ, temporada y posesión media.
  - **4 indicadores frente a la liga**, con la misma selección de temporada, jornadas y condición: córners a favor por partido, tarjetas propias por partido, tiros al arco a favor por partido y faltas cometidas por partido. Cada uno muestra el valor del equipo, la diferencia con la liga en texto «+x (+y %)» (la liga es el promedio de los equipos) y debajo «Liga: … · N.º k de n (de más a menos)».
  - **4 secciones**, en dos columnas a 1440 px y en una en pantallas angostas:
    - **Córners**: % de los partidos del equipo sobre 8,5 / 9,5 / 10,5 córners del partido y sobre 3,5 / 4,5 / 5,5 córners propios.
    - **Tarjetas**: % sobre 3,5 / 4,5 / 5,5 tarjetas del partido y sobre 1,5 / 2,5 propias.
    - **Tiros y eficacia**: dos gráficos. Uno con tiros a favor y en contra por partido, y tiros al arco a favor y en contra; otro con goles por tiro al arco.
    - **Faltas**: cometidas y recibidas por partido.
    - En cada fila hay una barra del equipo, la liga como marcador punteado oscuro y el histórico de la liga (temporadas anteriores con datos, desde 2024) como marcador punteado fino gris, cuando hay histórico. Cada sección tiene una frase resumen (por ejemplo «En X % de sus partidos hay más de 9,5 córners (liga Y %)») y un expander «Ver los datos como tabla».
  - **Fila 3** (S26), en dos columnas a 1440 px y en una en pantallas angostas, con los mismos filtros (liga, temporada, jornadas y condición):
    - **Goles**: con el mismo formato que las secciones de arriba. % de los partidos del equipo con más de 1,5 / 2,5 / 3,5 goles del partido, % ambos marcan, % valla invicta (no recibe goles), % en que marca (más de 0,5 propios) y % con más de 1,5 goles propios; en un segundo gráfico, goles a favor y en contra por partido. Los goles salen del marcador, sin partidos ADJ; la liga es el promedio de los equipos de la selección. Frase resumen (más de 2,5 y goles a favor y en contra frente a la liga) y expander «Ver los datos como tabla» con el equipo, la liga, la diferencia y el histórico.
    - **Forma reciente**: selector «Últimos 5 / Últimos 10» (por defecto 5) y una tabla con los últimos partidos del equipo dentro de la selección, del más reciente al más antiguo: fecha, rival con escudo, L/V, marcador, resultado (G/E/P), goles del partido, ✓/✗ de más de 2,5 y de ambos marcan, y córners y tarjetas del partido (vacío si no hay dato). Si hay menos partidos que la ventana, se muestran los que haya. Debajo, «En los últimos <k>: <G>G <E>E <P>P · más de 2,5 en <x> · ambos marcan en <y>».
    - Cálculos en `equipos_stats.ficha_goles`, `forma_reciente` y `frase_forma` (y `goles_total` en `partidos_unicos`).
- **Tablero** ("Tablero por equipo"): tabla HTML (`st.html`) con encabezados en dos niveles: Córners, Tarjetas, Tiros y Faltas arriba, y las columnas debajo. Una fila por equipo con escudo, equipo (el resaltado va en negrita, con ◆ y un marco) y PJ.
  - **Ordenar por** (cualquier columna, por defecto «C. a favor») y **Sentido** (Mayor a menor / Menor a mayor). Los vacíos van al final y los empates salen por nombre de equipo. La fila de promedio queda siempre al final.
  - Bajo 900 px el tablero se desplaza dentro de su marco, con un aviso «← Desliza la tabla hacia el costado →». A 1440 px con la barra lateral abierta caben las cuatro familias sin desplazamiento.
  - Córners: a favor por partido, en contra por partido, % partido > línea (8,5 / 9,5 / 10,5; por defecto 9,5) y % propio > 4,5.
  - Tarjetas: propias por partido, del rival por partido, % partido > línea (3,5 / 4,5 / 5,5; por defecto 4,5) y % propio > 1,5.
  - Tiros al arco a favor y en contra por partido, y goles por tiro al arco (goles ÷ tiros al arco).
  - Faltas cometidas y recibidas por partido.
  - Cada celda se pinta por su percentil en la columna (un solo tono azul) y el número siempre está visible. ▲ y ▼ marcan los 3 valores más altos y los 3 más bajos de cada columna.
  - Cada celda lleva el nombre completo de la columna al pasar el cursor por el encabezado. La última fila es «Promedio de los <n> equipos».
  - Los dos controles segmentados cambian las líneas de córners y de tarjetas del partido.
- **Árbitros**: ranking por tarjetas por partido, con % sobre la línea de tarjetas y n partidos. Los árbitros con menos de 8 partidos se marcan como muestra baja (en gris). La línea punteada es el promedio histórico de tarjetas por partido. La tabla completa está en «Ver tabla de datos».
- **«¿En qué minuto salen las tarjetas?»**: % de tarjetas por tramo (0-15, 16-30, 31-45+, 46-60, 61-75, 76-90+) de la temporada, con el histórico como marcador punteado.
- **Estados**: mientras carga muestra «Cargando datos de Supabase…»; si Supabase falla, «No se pudieron leer los datos de Supabase: …»; si la selección no tiene partidos, «No hay partidos jugados en esta selección» con la sugerencia de ampliar los filtros.
- **Tabla de datos**: debajo del tablero, el expander «Ver tabla de datos» muestra la misma información como tabla plana (sin escudos ni colores), con la fila de promedio al final y los encabezados abreviados (C. a favor, T. propias, Gol/arco…).
- **Pie**: fuente (base Supabase del proyecto) y definiciones: tarjetas = amarilla + segunda amarilla + roja; los partidos ADJ se excluyen; «propio» es lo que hace el equipo y «rival» o «en contra» lo que recibe.
- Las cuentas están en `app/equipos_stats.py` (sin Streamlit) y tienen pruebas en `tests/test_equipos_stats.py`; la página, en `tests/test_app_equipos.py`.

## Jugadores: qué muestra

- **Filtros**: temporada, jornadas desde–hasta y **Equipos**: «Todos los equipos», «Los 6 primeros de la tabla» (según la tabla al cierre de la jornada «hasta») o un club.
- **Pestañas Goleadores, Asistidores y Goles + asistencias**: top 10 en barras (con los empates del puesto 10) y «Ver tabla de datos» con PJ, minutos, goles, asistencias, penales, tiros al arco y goles por 90.
- **Pestaña Tarjetas**: top 10 de jugadores por tarjetas, tabla con amarillas, 2.ª amarilla, rojas, total, conteo por tramo (0-15 … 76-90+) y tramo más frecuente; debajo, «¿En qué minuto ve las tarjetas?» para el jugador elegido, con el reparto de la liga como trazo punteado.
- **Fuentes**: goles, asistencias y minutos de `jugadores_partido` (homologada con `equivalencia_equipos.csv`); tarjetas y minuto de `eventos_partido`. Si hay planillas que no cruzan con un partido jugado, la página lo avisa con su cantidad.
- Cálculos en `app/jugadores_stats.py`.

## Posiciones: qué muestra

- Temporada, «Hasta la jornada» y cuántos primeros resaltar (por defecto 6).
- Pos, equipo con escudo, PJ, G, E, P, GF, GC, DG y Pts. Orden: puntos, diferencia de gol, goles a favor.
- Los partidos ADJ **sí cuentan** (suman puntos en la tabla oficial). No hay descuentos de puntos por sanciones: comparar con la tabla oficial antes de publicar.
- Cálculos en `app/posiciones.py`. En **Equipos**, el control «Equipos: 6 primeros» usa esta misma tabla.

## Cómo correrla localmente

Desde la raíz del repo:

1. Instalar las dependencias livianas de la app:

   ```bash
   pip install -r app/requirements.txt
   ```

   `jinja2` es necesario para el tablero de Equipos: Streamlit lo usa para dar formato con colores a la tabla (`DataFrame.style`).

2. Crear `.streamlit/secrets.toml` (no se versiona) con la URL del proyecto y la **clave publishable**:

   ```toml
   SUPABASE_URL = "https://<proyecto>.supabase.co"
   SUPABASE_KEY = "sb_publishable_..."
   ```

   La app solo necesita la clave publishable (solo lectura). **Nunca** pongas en la app la clave secreta: ni en `secrets.toml`, ni en el repo, ni en Streamlit Cloud.

3. Ejecutar:

   ```bash
   streamlit run app/app.py
   ```

Si Supabase no responde o faltan credenciales, la app muestra «No se pudieron leer los datos de Supabase» con lo que hay que revisar, en lugar de un error de Python.

## Definiciones estadísticas

Las cuentas viven en `app/estadisticas.py`, sin Streamlit, y tienen pruebas en `tests/test_estadisticas.py` (Tendencias v1) y `tests/test_estadisticas_e2c.py` (tramos de minuto, mapa de calor, forma y localía por equipo). Los escudos (`app/escudos.py`) tienen pruebas en `tests/test_escudos.py`; la pantalla y sus gráficos, en `tests/test_app_tendencias.py`.

- **Partidos adjudicados en mesa (ADJ) excluidos**: `fin_partido == "ADJ"` no entra en ninguna estadística de goles, porque su marcador no se jugó. Por eso, por ejemplo, 2026 cuenta 204 partidos y no 206.
- **Más de X**: un partido cuenta si `total_goles > X` (X = 1,5, 2,5 o 3,5).
- **Ambos marcan**: los dos equipos hacen al menos un gol.
- **Valla invicta**: el equipo no recibe goles en el partido.
- **Local, empate y visita**: salen del marcador. En cancha neutral el partido cuenta igual, con el «local» nominal.
- **Porcentajes**: se calculan sobre los partidos jugados de la selección y se redondean a 1 decimal solo al mostrarlos.
- **Histórico**: todas las temporadas anteriores a la elegida. Para 2026 es 2020–2025. Para 2020 no hay histórico, así que el delta no se muestra y el caption dice «sin histórico para comparar».
- **Jornada**: sale de `fbref_calendario` (columna `wk`), cruzando por temporada, local y visita después de homologar los nombres de equipo.
- **Ventana de forma**, sobre los goles por partido de cada jornada y solo con jornadas pasadas (sin datos futuros):
  - *Últimos 5* y *Últimos 10*: media móvil de las últimas 5 o 10 jornadas; las primeras jornadas usan las que haya.
  - *Ponderada por recencia*: media exponencial hacia atrás con vida media de 3 jornadas.
- **Ranking por equipo**: para la línea elegida, % de partidos sobre la línea en total, como local y como visita; % ambos marcan, % valla invicta, partidos jugados y goles a favor y en contra por partido.

## Vacíos de datos conocidos

- **Jornadas solo desde 2024**: `fbref_calendario` cubre 2024–2026. En 2020–2023 el filtro de jornadas y el gráfico por jornada muestran «Jornadas disponibles desde 2024». Las demás vistas sí usan esas temporadas.
- **Minutos de gol**: `eventos_partido` se carga con `extraer_eventos_fbref.py` y la crea el usuario en Supabase. Si la tabla falta o está vacía, el mapa muestra «Todavía no hay minutos de gol cargados en Supabase (tabla eventos_partido).» y el resto de la página sigue. Antes de 2024 no hay minutos: el aviso dice «Minutos de gol disponibles desde 2024».
- **Tarjetas, árbitros y córners**: están en la página Equipos (E10). Los minutos de tarjeta usan `eventos_partido`; si no hay tarjetas con minuto en la selección, el aviso lo dice.
- **Los bocetos no son la referencia de los números**: `design/tendencias-liga/datos-reales.json` incluía los partidos ADJ de 2026; con la exclusión de arriba, 2026 da más de 2,5 en 53,9 % y ambos marcan en 53,9 %.

### Equipos: pestañas (S24)

Debajo de los indicadores y de la ficha hay dos pestañas:

- **Tablero comparativo**: el tablero de calor (con «Todos / 6 primeros» y «Ordenar por»), el ranking de árbitros y los minutos de las tarjetas.
- **Por mercado**: subpestañas *Córners* (mercado Partido o Por equipo y su línea; % sobre la línea y córners por partido con delta; córners por jornada con el histórico punteado; ranking con escudos: barra a favor, rombo en contra, promedio de la liga punteado y a la derecha favor · contra · %), *Tarjetas* (línea 3,5/4,5/5,5; ranking de tarjetas propias y del rival; árbitros y minutos), *Tiros y eficacia* (dispersión de tiros al arco por partido contra goles por tiro al arco, un escudo por equipo, A favor/En contra, promedios de la liga punteados) y *Faltas* (cometidas y recibidas por partido, y la correlación entre faltas y tarjetas).

### Jugadores (S25)

Filtros: temporada, jornadas, equipos (con «Los 6 primeros»), condición, mínimo de minutos y Totales/Por 90'. Pestañas Goles, Asistencias, Goles + asistencias, Tiros, Tiros al arco y Tarjetas (amarillas, amarillas por 90' y % de partidos con tarjeta, más el reparto por tramo de minutos), con escudos. Debajo, «Ficha del jugador» (resumen y tabla partido a partido con el escudo del rival) y «Dependencia goleadora» (% de los goles del equipo por jugador, sin contar goles en contra).

App publicada: https://modelo-xg-chile.streamlit.app (Streamlit Community Cloud; se actualiza al subir a `main`; los datos se guardan en caché 1 hora).
