# App de estadísticas para apuestas (Streamlit)

App Streamlit nueva en `app/`: lee Supabase con la clave publishable y dibuja gráficos Plotly para analizar los mercados de goles, jugadores, tarjetas y córners de la Primera División de Chile. Se publica en Streamlit Community Cloud.
Equipo (igual que en homologacion-equipos): orquestador Opus 5.5, `implementador` Sonnet 5.5, `explorador` Haiku 5.5. Una rama por entrega → pruebas → revisión → `main` → GitHub.

## Specs

- **S1** (usuario, literal): "quiero que trabajemos en estadísca con ellos, podemos hacerlo con gráficos en streamlit de python? primero definamos las tecnologías y cuando definamos eso, quiero que me ayudes a planificar que se puede mostrar en el gráfico, hazme preguntas para ir definiendo las estadísticas más importantes de cara a modelo que asistirá en apuestas deportivas"
- **S2** Tecnologías: Streamlit + Plotly. Datos desde Supabase con la clave publishable (solo lectura) y caché `st.cache_data`. Los cálculos van en un módulo sin Streamlit, con pruebas pytest. Publicación en Streamlit Community Cloud, con su propio requirements liviano. La usan el usuario y otras personas.
- **S3** Mercados: más/menos 1.5, 2.5 y 3.5; goles de cada equipo; ambos marcan; jugador (anotador, remates y remates al arco, tarjetas); tarjetas del partido por equipo y árbitro; córners. El 1X2 no es foco.
- **S4** Forma: "ponderada por recencia y filtro de la app, para evaluar 5, 10 partidos o recencia". Ninguna estadística que alimente el modelo puede usar partidos posteriores al partido que se analiza.
- **S5** Vistas: previa de un partido, ficha de equipo, tendencias de la liga y confiabilidad del modelo. Primero va Tendencias de la liga; dentro de ella el usuario prioriza "los goles y la estadistica" (goles y localía). Tarjetas y árbitros, minutos de gol y córners van en una versión posterior.
- **S6** Filtros de Tendencias: temporada, rango de fechas o jornadas, equipo (resaltado) y ventana de forma.
- **S7** Bocetos antes de programar ("vamos con los bocetos"): 2–3 propuestas de la pantalla Tendencias v1 en `design/tendencias-liga/`, hechas con datos reales (`design/tendencias-liga/datos-reales.json`, calculado de `resultados_chile.csv` y `fuentes/fbref_chile_2026.csv`, la misma data cargada en Supabase).
- **S8** Contenido de Tendencias v1: tarjetas de resumen (goles por partido, % más de 1.5/2.5/3.5, % ambos marcan, % local/empate/visita, comparados con el histórico 2020–2025); evolución por temporada; goles por jornada con media móvil; distribución de goles por partido; localía; tabla por equipo (% más de 2.5, ambos marcan y valla invicta, ordenable, con el equipo filtrado resaltado).
- **S9** (handoff, literal): "Implement the design artboard design/tendencias-liga/03-por-mercado.html [...] Implement it in the project's real stack. Use the artboard as the visual spec: map its parts to the project's existing components and styles, and do not copy the artboard HTML verbatim." El usuario eligió el boceto 03 "Por mercado".
- **S10** Cálculos de Tendencias v1 (módulo `app/estadisticas.py`, sin Streamlit). La entrada son los partidos de la tabla `partidos` (`temporada, fecha, local, visita, goles_local, goles_visita, neutral, fin_partido, total_goles`). Los partidos adjudicados en mesa (`fin_partido == "ADJ"`) se excluyen de todas las estadísticas de goles, porque su marcador no se jugó.
  - Más de X (X = 1.5, 2.5 o 3.5): un partido cuenta si `total_goles > X`.
  - Ambos marcan: los dos equipos hacen al menos un gol.
  - Valla invicta de un equipo: no recibe goles.
  - Local, empate y visita salen del marcador. En cancha neutral el partido cuenta igual, con el "local" nominal.
  - Los porcentajes se calculan sobre los partidos jugados de la selección y se redondean a 1 decimal solo al mostrarlos.
  - **Histórico**: todas las temporadas anteriores a la elegida. Para 2026 es 2020–2025; para 2020 no hay histórico y el delta no se muestra.
  - **Jornada**: sale de `fbref_calendario.wk` (solo 2024–2026), cruzando por temporada, local y visita después de homologar. En temporadas sin jornada, el filtro y el gráfico por jornada muestran el aviso "Jornadas disponibles desde 2024".
  - **Ventana de forma**, sobre la serie de goles por partido de cada jornada: "Últimos 5" es la media móvil de las últimas 5 jornadas y "Últimos 10" la de las últimas 10; las dos usan solo jornadas pasadas (ventana hacia atrás; las primeras jornadas usan las que haya). "Ponderada por recencia" es una media exponencial hacia atrás con vida media de 3 jornadas.
  - Ranking por equipo, para la línea elegida: % de partidos sobre la línea en total, como local y como visita, más % ambos marcan, % valla invicta, partidos jugados, y goles a favor y en contra por partido.
- **S11** Pantalla (`app/app.py`, siguiendo el boceto 03):
  - Título "Tendencias de la liga" y bajada "Primera División de Chile · goles y localía". Arriba a la derecha, "Datos hasta el <fecha del último partido> · <n> partidos".
  - Fila de filtros: Temporada (2020–2026, por defecto la última), Jornadas desde–hasta, Equipo a resaltar (por defecto ninguno) y Ventana de forma (Últimos 5, Últimos 10, Ponderada por recencia).
  - Pestañas "Más/menos goles", "Ambos marcan" y "Localía".
  - En "Más/menos goles", un selector de línea (Más de 1,5 / 2,5 / 3,5) que actualiza la métrica grande (% con delta frente al histórico y n partidos), la evolución por temporada con la línea del histórico, los goles por jornada con la media de la ventana y el ranking por equipo, con marcadores de local (círculo) y visita (cuadrado) y el equipo resaltado.
  - "Ambos marcan": métrica, evolución y ranking con la valla invicta como marcador secundario.
  - "Localía": % local/empate/visita frente al histórico, barras apiladas por temporada y goles de local frente a visita por temporada.
  - Debajo de las pestañas, la "Distribución de goles por partido" (0 a 6+), de la temporada frente al histórico.
  - Números con coma decimal. Pie con la fuente de los datos.
  - Paleta del boceto: acento `#1d5fa8`, texto `#1b2430`, secundario `#556070`, fondo `#f5f7fa`, tarjetas `#fff`, líneas `#dde2ea`.
- **S12** Estados (gentle-ui-design):
  - Mientras carga, se muestra que está cargando.
  - Si Supabase falla o faltan credenciales, aparece un error explicado ("No se pudieron leer los datos de Supabase: …") con lo que hay que revisar, y la app no se cae con un traceback.
  - Si la selección no tiene partidos, se avisa "No hay partidos jugados en esta selección" y se ofrece ampliar los filtros.
- **S13** Datos y despliegue:
  - Los datos se leen con `db_supabase.leer` (clave publishable desde `st.secrets` o del entorno), con `st.cache_data` de 1 hora.
  - `app/requirements.txt` es liviano (streamlit, plotly, pandas, supabase).
  - Se ejecuta con `streamlit run app/app.py` desde la raíz del repo.
  - Las credenciales locales van en `.streamlit/secrets.toml`, que no se versiona.

- **S14** (usuario, literal): "creo que es más importante destacar la temporada/ año en curso que la comparación con los años anteriores, ya que, para las apuestas impacta de manera importante la forma actual del equipo y los goles, si es impoirtante ver lo hístorico como linea punteada en los graficos como está actualmente, pero gráficos enteros para comparar lo actual vs años anteriores no esta bueno, mejor ahi un mapa de calor de en que rango de minutos se marca más goles a nivel liga y que se pueda filtrar por equipo"
- **S15** (usuario, literal): "agrega en las visualizaciones los escudos de los equipos, descargados que dejé en carpeta modelo xg". Decisión del usuario: los escudos se guardan en el repo de GitHub (`escudos/<equipo>.png`, generados por `bajar_imagenes.py --todos --solo-escudos`).
- **S16** E4, extracción de las páginas FBref guardadas (`~/soccerdata/data/FBref/match_<id>.html`, lectura autorizada por el usuario) con un script nuevo `extraer_eventos_fbref.py`. Decisión del usuario: extraer en la misma pasada "también tarjetas, faltas y córners".
  - Tabla `eventos_partido`, una fila por evento: temporada, fecha, match_id, local, visita, equipo, jugador, tipo (`gol`, `gol_en_contra`, `penal`, `amarilla`, `segunda_amarilla`, `roja`), minuto, minuto_extra. Un gol en contra se le asigna al equipo que suma el gol.
  - Tabla `estadisticas_equipo_partido`, una fila por equipo y partido: posesión, faltas, córners, centros, intercepciones, fueras de juego, tiros, tiros al arco y atajadas.
  - Los nombres se homologan con el catálogo de la base, y todo se valida antes de escribir; un equipo desconocido aborta con el mensaje de S4 de homologacion-equipos.
  - `--simular` no escribe y muestra conteos.
  - Control de consistencia: en cada partido, los goles por equipo que salen de los eventos tienen que coincidir con el marcador de la página. Las diferencias se informan y esos partidos no se suben.
  - La escritura reemplaza cada temporada.
  - Las tablas nuevas van en `supabase/esquema.sql`, con lectura pública igual que las demás; el usuario las crea en el editor SQL.
- **S17** E2c, rediseño de Tendencias con foco en la temporada elegida:
  - Se eliminan los gráficos de evolución por temporada (Más/menos goles y Ambos marcan) y los de resultado por temporada y local vs visita por temporada (Localía).
  - El histórico queda solo como línea punteada de referencia en los gráficos de la temporada (goles por jornada, ranking y distribución, donde reemplaza a las barras rayadas).
  - Nuevo "Mapa de calor de goles por minuto" con tramos 0-15, 16-30, 31-45+, 46-60, 61-75 y 76-90+ como filas y las jornadas de la temporada como columnas; la celda muestra los goles del tramo en esa jornada. Sin equipo elegido muestra la liga. Con equipo elegido muestra sus partidos, con un selector "A favor / En contra". Al costado, el % de goles de cada tramo en la temporada.
  - Nuevo "Forma del equipo elegido": sus últimos 5 o 10 partidos según la ventana (fecha, rival con escudo, condición, marcador, si pasó la línea elegida y si marcaron ambos). Con "Ponderada" se muestran los últimos 10.
  - En la pestaña Localía, "Localía por equipo" de la temporada: goles a favor y en contra por partido, de local y de visita.
  - Escudos en el ranking, en las tablas por equipo y junto al equipo elegido. Un equipo sin escudo se muestra solo con el nombre.

- **S18** (usuario, literal): "Podemos trabajar en añadir unos gráficos más con los datos que acabamamos de obtener [...] hagamos una sesión de preguntas para definir que se puede hacer, propone ideas también para evaluarlas, pero a priori se me ocurre tarjetas por jugador, minutos por jugador, goles por jugador, pases buenos como porcentaje del total. Todas estadisticas que queden enlazadas a filtro de liga, equipo". Restricción verificada en la base: FBref no publica pases ni xG para Chile (`xg` y `xg_assist` vacíos y sin tablas de pases), así que el % de pases buenos queda fuera mientras no haya otra fuente.
- **S19** Decisiones (cuestionario):
  - Se incluyen: A, ranking de jugadores (goles, tiros, tiros al arco y tarjetas, en totales y por 90'); B, ficha de jugador partido a partido; C, dependencia goleadora (% de los goles del equipo); D, córners por equipo; E, tarjetas por equipo y por árbitro (con su minuto); F, tiros y eficacia (goles por tiro al arco), a favor y en contra; H, faltas cometidas y recibidas. Queda fuera G (posesión vs resultado).
  - Organización: páginas nuevas, Tendencias (la actual), Equipos y Jugadores.
  - Filtros compartidos: temporada y jornadas, equipo (liga completa o uno), condición local/visita y mínimo de minutos (para los rankings de jugadores).
  - Jugadores: selector entre totales y por 90 minutos. Tarjetas de jugador: amarillas por 90' y % de partidos con tarjeta.
  - Líneas: córners del partido 8,5/9,5/10,5; córners por equipo 3,5/4,5/5,5; tarjetas del partido 3,5/4,5/5,5 (amarillas + rojas); tarjetas por equipo 1,5/2,5.
  - Orden: primero la página Equipos (córners y tarjetas), con bocetos antes de programar; después Jugadores.

- **S20** (handoff, literal): "Implement the design artboard design/equipos/03-tablero-comparativo.html [...] Use the artboard as the visual spec: map its parts to the project's existing components and styles, and do not copy the artboard HTML verbatim." El usuario eligió el boceto 03 "Tablero comparativo" para la página Equipos.
- **S21** Página Equipos (E10):
  - **Navegación:** la app pasa a tener dos páginas, "Tendencias" (la actual, sin cambios de comportamiento) y "Equipos", con `st.navigation`. Las dos usan los filtros temporada, jornadas y equipo; Equipos agrega condición Todos/Local/Visita.
  - **Datos:** `estadisticas_equipo_partido` (córners, tiros, tiros al arco, faltas, posesión), `eventos_partido` (tarjetas = amarilla + segunda_amarilla + roja, y goles para la eficacia), `partidos` (sin ADJ) y `fbref_calendario` (jornada y árbitro). Cruce por temporada, local y visita.
  - **Filtros, que recalculan todo:** temporada; rango de jornadas; equipo a resaltar; condición, que restringe las filas de cada equipo a sus partidos de local o de visita. Para el árbitro y los minutos, condición no aplica: solo la temporada y las jornadas.
  - **Indicadores de liga** (5, con delta frente al histórico de las temporadas anteriores con datos, desde 2024; sin histórico no se muestra delta): córners por partido; % de partidos sobre la línea de córners elegida; tarjetas por partido; % sobre la línea de tarjetas elegida; goles por tiro al arco.
  - **Tablero:** una fila por equipo, con escudo y PJ.
    - Córners: a favor por partido, en contra por partido, % partido > línea (8,5/9,5/10,5, por defecto 9,5) y % propio > 4,5.
    - Tarjetas: propias por partido, del rival por partido, % partido > línea (3,5/4,5/5,5, por defecto 4,5) y % propio > 1,5.
    - Tiros: al arco a favor y en contra por partido, y goles por tiro al arco (goles ÷ tiros al arco).
    - Faltas: cometidas y recibidas por partido.
    - Cada celda se colorea por su percentil en la columna, en un solo tono azul y siempre con el número visible. ▲ y ▼ marcan los 3 valores más altos y los 3 más bajos de cada columna.
    - Se puede ordenar por cualquier columna. El equipo resaltado se distingue sin depender solo del color. La última fila es "Promedio de los 16 equipos".
    - Dos controles segmentados cambian las líneas de córners y de tarjetas del partido.
  - **Árbitros:** ranking por tarjetas por partido, con % sobre la línea de tarjetas elegida y n partidos; los que tienen menos de 8 partidos se marcan como muestra baja. Referencia punteada con el promedio histórico.
  - **"¿En qué minuto salen las tarjetas?":** % de tarjetas por tramo (los mismos de S17), de la temporada, con el histórico como marcador punteado.
  - **Pie:** fuente y definiciones. Mismos estados que S12 (carga, error de Supabase, selección vacía) y la misma paleta y estilo que Tendencias.
  - Los cálculos son funciones puras en `app/estadisticas.py` (o en un módulo nuevo sin Streamlit) y se prueban con pytest.

- **S22** (segundo handoff del mismo artboard, `design/equipos/03-tablero-comparativo.html`): acercar el tablero al boceto.
  - Encabezados agrupados en dos niveles: Córners, Tarjetas, Tiros y Faltas arriba, y las columnas debajo.
  - A 1440 px, con la barra lateral abierta, se ven las cuatro familias de columnas sin scroll horizontal. Bajo 900 px el scroll queda dentro de la tabla, con un aviso visible.
  - Se mantienen el escudo, el color por percentil, las ▲/▼, el equipo resaltado (negrita y ◆) y la fila de promedio al final.
  - Como el boceto se ordena por columnas, se agrega un selector "Ordenar por" (cualquier columna, ascendente o descendente). La fila de promedio queda siempre al final.

- **S23** (handoff, literal): "Implement the design artboard design/equipos/02-ficha-equipo.html [...] Use the artboard as the visual spec: map its parts to the project's existing components and styles, and do not copy the artboard HTML verbatim."
  - **Integración** (decisión del orquestador, combinando lo que ya se había propuesto): en la página Equipos, cuando "Equipo a resaltar" tiene un equipo, aparece la sección "Ficha de <equipo>" entre los indicadores de liga y el tablero comparativo. Sin equipo elegido, una línea invita a elegir uno. El tablero (S21/S22) no cambia.
  - **Encabezado:** escudo grande, nombre, PJ, temporada y posesión media.
  - **4 indicadores del equipo frente a la liga**, sobre la misma selección de temporada, jornadas y condición: córners a favor por partido, tarjetas propias por partido, tiros al arco por partido y faltas por partido. Cada uno muestra el valor de la liga (promedio de los equipos), la diferencia absoluta y porcentual con flecha y texto, y el puesto "N.º de 16 (de más a menos)".
  - **4 secciones**, en 2 columnas a 1440 px y en 1 en pantallas angostas:
    - Córners: % de los partidos del equipo sobre 8,5/9,5/10,5 córners del partido y sobre 3,5/4,5/5,5 córners propios.
    - Tarjetas: % sobre 3,5/4,5/5,5 del partido y sobre 1,5/2,5 propias.
    - Tiros y eficacia: tiros y tiros al arco a favor y en contra por partido, y goles por tiro al arco.
    - Faltas: cometidas y recibidas por partido.
    - En cada fila, barra horizontal del equipo, la liga de la temporada como marcador punteado y el histórico (temporadas anteriores con datos, desde 2024) como marcador punteado fino. Valor, liga y diferencia van en texto; cada sección tiene una frase resumen y un expander "Ver los datos como tabla".
  - **Cálculos:** funciones puras en `app/equipos_stats.py`; la liga es el promedio de las filas de equipo de la selección.

- **S24** (handoff, literal): "Implement the design artboard design/equipos/01-por-mercado.html [...] Use the artboard as the visual spec: map its parts to the project's existing components and styles, and do not copy the artboard HTML verbatim."
  - **Integración** (decisión del orquestador): debajo de los indicadores y de la ficha, la página Equipos pasa a tener dos pestañas, "Tablero comparativo" (el tablero actual de S21/S22 con árbitros y minutos, sin cambios) y "Por mercado" (el boceto 01). Los filtros de arriba (temporada, jornadas, equipo, condición) aplican a las dos.
  - **"Por mercado"** tiene subpestañas "Córners", "Tarjetas", "Tiros y eficacia" y "Faltas".
    - **Córners:** control "Mercado" (Partido / Por equipo) y "Línea" (8,5/9,5/10,5 para Partido; 3,5/4,5/5,5 para Por equipo, por defecto 9,5 y 4,5).
      - Métrica grande: % sobre la línea, con delta frente al histórico, más córners por partido con su delta.
      - "Córners por jornada": córners totales por partido de cada jornada, en barras, con el histórico como línea punteada.
      - "Ranking por equipo": córners a favor por partido en barra y en contra como marcador, con escudos, el promedio de la liga punteado y a la derecha favor, contra y % sobre la línea elegida.
      - El equipo elegido se resalta.
    - **Tarjetas:** línea del partido 3,5/4,5/5,5.
      - Métrica % sobre la línea con delta.
      - Ranking por equipo: tarjetas propias en barra y del rival como marcador, con escudos y % propio sobre 1,5/2,5 a la derecha.
      - Ranking de árbitros y "¿En qué minuto salen las tarjetas?", reutilizando los gráficos que ya existen.
    - **Tiros y eficacia:** dispersión con tiros al arco por partido en el eje x y goles por tiro al arco en el eje y, un punto por equipo con su escudo y las líneas del promedio de la liga. Selector A favor / En contra. Tabla en un expander.
    - **Faltas:** gráfico de mancuerna con cometidas y recibidas por partido de cada equipo, ordenado por cometidas, con el promedio de la liga, más una frase sobre la relación entre faltas y tarjetas (correlación de Pearson entre faltas cometidas por partido y tarjetas propias por partido de los equipos de la selección).
  - **Cálculos:** funciones puras en `app/equipos_stats.py`, con pruebas; los gráficos van en `app/graficos.py`. Mismos estados (S12) y paleta.

- **S25** (usuario, literal): "haz esto ¿Completamos la página Jugadores con lo que falta y los 4 errores?". Es lo que falta de S19 en la página Jugadores del PR #1, según la revisión de L29:
  - **Filtros:** se agregan condición Todos/Local/Visita (de la columna `condicion` de `jugadores_partido`) y "Mínimo de minutos" (número, por defecto 270, que se aplica a los rankings). Se mantienen temporada, jornadas y equipos.
  - **Selector "Totales / Por 90'"**, que aplica a todos los rankings. Por 90' = valor ÷ minutos × 90, solo con minutos > 0.
  - **Rankings** (pestañas): Goles, Asistencias, Goles + asistencias, Tiros, Tiros al arco y Tarjetas.
    - En Tarjetas: amarillas por 90' y % de partidos con tarjeta (partidos con al menos una amarilla, segunda amarilla o roja ÷ partidos jugados). Se conserva la distribución por tramo de minutos que ya existe.
    - Cada ranking muestra jugador, equipo con escudo, PJ y minutos. Los empates en el puesto 10 se mantienen, como ya hace la página.
  - **Ficha del jugador:** selector de jugador (los del filtro, como «Jugador · Equipo»). Muestra una tabla partido a partido (fecha, rival con escudo, local o visita, minutos, titular, goles, asistencias, tiros, tiros al arco y tarjetas) y una línea resumen (PJ, titularidades, minutos, goles por 90' y % de partidos con tarjeta).
  - **Dependencia goleadora:** con un equipo elegido, el % de los goles del equipo que hace cada jugador (goles del jugador ÷ goles del equipo en la selección, sin contar goles en contra), en barras ordenadas, junto con el total de goles del equipo. Sin equipo elegido, una línea invita a elegir uno.
  - **Escudos** en los gráficos y en las tablas de jugadores, como en Equipos.
  - **Correcciones de la revisión:**
    1. Si los filtros dejan la selección vacía, se muestra "No hay datos de jugadores con estos filtros" y se sugiere ampliarlos; el mensaje "Todavía no hay planillas…" queda solo para cuando no hay datos cargados.
    2. `cargar_eventos` solo silencia el caso de tabla inexistente; cualquier otro error muestra el error de S12.
    3. El selector de equipos ofrece solo los equipos que tienen partidos válidos (sin ADJ) en la temporada.
    4. En temporadas sin jornadas aparece el aviso "Jornadas disponibles desde 2024".
  - **Cálculos:** funciones puras en `app/jugadores_stats.py`, con pruebas.

- **S26** (usuario, cuestionario, literal): "sigamos con detalle equipo" → "Ampliar la ficha que ya existe" (opción: "Sumarle a la ficha actual de Equipos los mercados de goles y la forma, sin crear una página nueva"). Decisiones del orquestador:
  - **Dónde:** dentro de la sección "Ficha de <equipo>" de la página Equipos (S23). No cambian el encabezado, los 4 indicadores ni las 4 secciones de S23, ni el tablero y "Por mercado" (S21, S22 y S24). Respeta los mismos filtros (liga, temporada, jornadas y condición).
  - **Nueva sección "Goles"**, con el mismo formato que las de S23: barra del equipo, liga punteada, histórico punteado fino, valor, liga y diferencia en texto, una frase resumen y el expander "Ver los datos como tabla".
    - % de los partidos del equipo con más de 1,5 / 2,5 / 3,5 goles del partido.
    - % ambos marcan, % valla invicta (el equipo no recibe goles) y % en que el equipo marca (más de 0,5 propios).
    - % de partidos con más de 1,5 goles propios.
    - Goles a favor y en contra por partido.
    - Los goles salen del marcador, sin partidos ADJ. La liga es el promedio de los equipos de la selección, como en S23.
  - **Nueva sección "Forma reciente"**, con un selector "Últimos 5 / Últimos 10" (por defecto 5). Es una tabla de los últimos partidos del equipo dentro de la selección, del más reciente al más antiguo, con:
    - fecha, rival con escudo, L/V, marcador y resultado (G/E/P);
    - goles del partido, ✓/✗ de más de 2,5 y ✓/✗ de ambos marcan;
    - córners del partido y tarjetas del partido (vacío si no hay dato).
    - Debajo, la frase "En los últimos <k>: <G>G <E>E <P>P · más de 2,5 en <x> · ambos marcan en <y>".
  - **Ubicación:** fila 3 de la ficha, en 2 columnas a 1440 px (Goles | Forma reciente) y en 1 en pantallas angostas.
  - **Cálculos:** funciones puras en `app/equipos_stats.py` sobre las filas de `preparar_equipos`, con pruebas pytest. Hay que agregar el total de goles donde haga falta.
  - **Estados:** con menos partidos que la ventana se muestran los que haya. Sin equipo elegido, nada cambia. Mismos estados de S12.

- **S27** E7, bocetos de la previa de un partido (decisión del orquestador a partir de S3, S4, S5 y L4, con la opción aceptada en L36). Van en `design/previa-partido/`, con tres direcciones de 1440 px que difieran en estructura y con datos reales en `design/previa-partido/datos-reales.json`.
  - **Partido de ejemplo:** uno por jugar de la próxima jornada de Chile que tenga pronóstico en `pronosticos_ml`.
  - **Contenido de la previa (todas las direcciones):**
    - **Encabezado:** escudos, equipos, fecha, hora, estadio, jornada y árbitro si está asignado. Selector de partido de la próxima jornada.
    - **Pronóstico del modelo** (`pronosticos_ml`): probabilidades de los mercados de goles (más/menos 1,5/2,5/3,5, ambos marcan, goles por equipo), tarjetas y córners. Los 5 mercados que superan a las referencias en la validación (M3: córners por equipo) se marcan como confiables; el resto se muestra como orientativo.
    - **Forma:** últimos 5 partidos de cada equipo (G/E/P, marcador, más de 2,5, ambos marcan), más la forma del local como local y la de la visita como visita.
    - **Goles en la temporada:** a favor y en contra por partido, % más de 2,5, ambos marcan y valla invicta, comparados con la liga, más minutos de gol por tramo (los de S17).
    - **Córners y tarjetas** por equipo, a favor y en contra por partido.
    - **Cara a cara** desde 2020: resultados y promedio de goles.
    - **Árbitro:** tarjetas por partido, % sobre 4,5 y n partidos; muestra baja si tiene menos de 8.
    - Estados: sin pronóstico, sin árbitro asignado y equipo recién ascendido con pocos datos.
  - **Direcciones:** `01-tablero-mercados` (mercados primero: tarjetas por mercado con la probabilidad del modelo frente a la frecuencia real de cada equipo); `02-cara-a-cara` (comparación espejo, local a la izquierda y visita a la derecha, fila por estadística); `03-informe-guiado` (secciones como preguntas de apuesta con una conclusión arriba de cada gráfico).
  - Paleta y estilo de la app (S11). Sin URLs externas: los escudos van embebidos desde el JSON.

- **S28** (usuario, eligió en el cuestionario): "03 · Informe guiado". Se implementa `design/previa-partido/03-informe-guiado.html` como página nueva de la app. El boceto es la especificación visual: sus partes se llevan a los componentes y estilos que ya usa la app, sin copiar su HTML. Decisiones del orquestador:
  - **Navegación:** página "Previa del partido" (`app/pagina_previa.py`, url `previa`), segunda en el menú, después de Tendencias. Usa la liga elegida en la barra lateral.
  - **Selector:** partidos por jugar de la próxima jornada de la liga (filas de `fbref_calendario` sin marcador y con fecha desde hoy). Por defecto, el primero por fecha y hora. Si no hay partidos por jugar, se avisa "No hay partidos por jugar en esta liga".
  - **Contenido:** el de S27 para el partido elegido y la temporada en curso, calculado con funciones puras en `app/previa_stats.py` (sin Streamlit) y probado con pytest. Se reutiliza lo que ya existe en `app/estadisticas.py` y `app/equipos_stats.py`.
    - Encabezado: escudos, fecha, hora, estadio, jornada y árbitro, o "Por confirmar".
    - Índice de preguntas y bloque "En 30 segundos".
    - Las 8 preguntas del boceto, cada una con su conclusión de una línea arriba del gráfico y su tabla en un expander.
  - **Pronóstico:** se lee de `pronosticos_ml` para ese partido; "menos de" es 1 − prob. Los mercados confiables salen de `validacion_ml` (los que superan a las dos referencias). Las conclusiones de mercados orientativos no se presentan como señal fuerte.
  - **Árbitro:** si está asignado, sus tarjetas por partido, el % sobre 4,5 y n (con "muestra baja" bajo 8). Si no, "Por confirmar" más la referencia de la liga. El ejemplo ilustrativo del boceto no va en la app.
  - **Estados (S12):**
    - Cargando y error de Supabase, como en el resto de la app.
    - Sin pronóstico: las conclusiones salen solo de frecuencias, con un aviso. Es el caso de las ligas sin modelo.
    - Equipo con pocos datos: menos de 5 partidos en la temporada o sin la temporada anterior; se avisa.
  - El boceto usa interruptores de estado solo de demostración; esos no van en la app.

- **S29** (usuario, literal): "me gustaria que agregues una vista de los partidos de la siguiente fecha, para tener una vista panorámica con la hora que se juega en chile (asi como tenía uno de los otros bocetos). Respecto a 1: agrega el cambio, vemos el boceto nuevo y si se aprueba publicamos." Decisiones del orquestador:
  - Primero se itera el boceto `design/previa-partido/03-informe-guiado.html`; la implementación espera a que el usuario apruebe el boceto nuevo.
  - **Vista panorámica de la fecha** arriba de la previa, antes del partido elegido: todos los partidos de la próxima jornada en tarjetas agrupadas por día, con escudos, equipos, hora de Chile (America/Santiago, rotulada "hora de Chile"), estadio y árbitro o "por confirmar". Cada tarjeta lleva un dato rápido del modelo, el % de más de 2,5 goles, o "sin pronóstico".
  - Al elegir una tarjeta se abre su previa debajo; reemplaza al selector actual. El partido elegido queda marcado sin depender solo del color.
  - A 1440 px, una grilla de 4 columnas; en pantallas angostas, 1 o 2 columnas.
  - En la app, la hora de las ligas extranjeras se convierte a hora de Chile (mismo criterio que `hora_chile` del proyecto).

- **S30** (usuario, literal): "como tarea futura, quiero que mejoremos los botones de actualizar, por si muchos usuarios lo aprietan al mismo tiempo la aplicación no colapse"; retomada en L47 ("vamos por F2, luego E14"). Hoy `actualizar.puede_correr` lee la última fila de `actualizaciones` y después `actualizar_todo` inserta la suya. Ese lee y después escribe no es atómico: dos clics casi simultáneos, o un clic y una rutina programada, pueden lanzar dos corridas a la vez que escriben las mismas tablas. Decisiones del orquestador:
  - **Reserva atómica en la base** (migración `supabase/migraciones/005_reserva_actualizacion.sql`): función `reservar_actualizacion(p_origen text, p_espera_min int, p_en_curso_max int) returns table(id bigint, motivo text)`. Toma `pg_advisory_xact_lock` y después:
    - marca como `error` («sin cerrar») las corridas `en_curso` más viejas que `p_en_curso_max` minutos;
    - si queda una `en_curso`, o la última `ok` empezó hace menos de `p_espera_min` minutos (la espera no aplica a las rutinas), no inserta nada y devuelve `id` nulo con el motivo;
    - si no, inserta la fila `en_curso` y devuelve su `id`.
    - Más un índice único parcial que impide dos filas `en_curso` a la vez.
    - Es `security definer` y solo la puede ejecutar `service_role` (`revoke` a `public`, `anon` y `authenticated`), así que el público no la puede llamar.
  - **`actualizar_todo`** reserva con esa función (`db_supabase.rpc`). Si no consigue la reserva, no actualiza nada y devuelve el motivo. Si la función no existe (base sin la migración 005), sigue como hoy.
  - **En la app:**
    - En cada servidor de Streamlit, un candado compartido entre sesiones (`st.cache_resource` + `threading.Lock`, sin esperar) responde enseguida a un segundo clic con "Ya hay una actualización en curso; los datos se refrescan solos al terminar", sin consultar la base.
    - El botón queda deshabilitado mientras corre la actualización iniciada por esa sesión.
    - El mensaje de la reserva rechazada sale de la base, con la hora de inicio en hora de Chile.
  - Pruebas: reserva concedida y rechazada (en curso, espera y corrida vieja liberada), dos llamadas casi simultáneas con un solo ganador (con hilos y la base falsa), ningún dato escrito cuando se rechaza, y el comportamiento anterior cuando falta la función.

## Tasks

| ID | Specs | Ruta | Estado | Commit |
|---|---|---|---|---|
| E1 | S5-S8 | bocetos (implementador, uno por artboard) → el orquestador revisa y abre el canvas → el usuario elige | hecho: eligió 03 | a176496 |
| E2a | S10, S4 | `app/estadisticas.py`: explorador RED → implementador → explorador GREEN | hecho (152 passed) | ver git log |
| E2b | S9, S11-S13 | `app/app.py` + gráficos Plotly + tema + requirements: implementador → explorador prueba con AppTest y documenta | hecho (163 passed) | ver git log |
| E3 | S2 | publicación en Streamlit Cloud | hecho: https://modelo-xg-chile.streamlit.app (L30) | — |
| E4 | S16 | `extraer_eventos_fbref.py` + tablas nuevas: explorador RED → implementador → explorador GREEN + docs; el usuario crea las tablas y corre `--simular` y la carga | hecho: cargado en Supabase por MCP (L16) | ver git log |
| E2c | S14, S15, S17 | rediseño de Tendencias (temporada actual, mapa de calor, forma, localía por equipo, escudos) | hecho (271 passed) | ver git log |
| E5 | S3, S5 | Tendencias v2 | reemplazada por E10 y E11 | — |
| E10 | S18-S24 | página Equipos (boceto 03): explorador RED → implementador → explorador GREEN + docs | hecho con S22-S24 (371 passed) | b4ab02e, 18ae62a + ver git log |
| E11 | S18, S19, S25 | página Jugadores (PR #1 + lo que falta): explorador RED → implementador → explorador GREEN + docs | hecho (402 passed) | e298a37 (PR #1) + ver git log |
| E6 | S5, S26 | ficha de equipo: goles y forma reciente en la ficha de S23 (worker: RED → GREEN + docs; revisión visual del orquestador) | hecho (831 passed) | 5f231bf |
| E7 | S5, S27, S28 | previa de un partido: datos reales (worker) → 3 bocetos (writers en paralelo) → el usuario elige → implementación (worker: RED → GREEN + docs) → revisión del usuario | hecho (892 passed) | 8bd7ac4 (bocetos); rama feat/bocetos-previa |
| E8 | S5 | confiabilidad del modelo | hecho con M6 de modelo-ml (página «Confiabilidad del modelo») | ver modelo-ml.md |
| E9 | S3 | investigar una fuente de cuotas | pendiente | — |
| E14 | S30 | botón «Actualizar datos» resistente a muchos usuarios a la vez: worker RED → GREEN + docs; migración 005 con el OK del usuario; verificación independiente (Risk: items 2 y 4) | código verificado (931 passed); falta aplicar la migración 005 | f74e2ba + L49 |

## Log

- **L1** (usuario): el texto de S1.
- **L2** (usuario, cuestionario): gráficos "Plotly (recomendado)"; dónde corre: "Streamlit Community Cloud"; usuarios: "Yo y otras personas". Sobre la app vieja estudio_goles: "no se donde está, partamos de 0 mejor, el trabajo hecho posiblemente es de mala calidad".
- **L3** (usuario, cuestionario): mercados "Más/menos goles (over/under), Ambos equipos marcan, Mercados de jugador y tarjetas"; vistas: las cuatro; cuotas: "Quiero conseguirlas de una fuente"; forma: el texto de S4.
- **L4** (usuario, cuestionario): líneas de goles "Más/menos 1.5 y 2.5 del partido, Más/menos 3.5 del partido, Goles de cada equipo (team totals)", más "tarjertas amarillas, faltas en primer o segundo tiempo"; jugador: "Anotador, Remates y remates al arco, Tarjeta del jugador"; tarjetas: "Equipos + árbitro (recomendado)"; contexto: "Localía y cancha, Alineación y bajas", más "como le esta yendo al equipo en las ultimas fechas y mapa de calor de en que minuto o rango de minutos por partido marca más".
- **L5** Verificación de solo lectura de 3 páginas guardadas en `/Users/mario/soccerdata/data/FBref` (713 partidos, autorizada por el usuario): traen eventos con minuto (goles, tarjetas, cambios), y por equipo faltas, córners, posesión, tiros al arco, atajadas, centros, intercepciones y fueras de juego. Las faltas vienen como total del partido, no por tiempo; no hay tablas "misc".
- **L6** (usuario, cuestionario): verificación "Sí, verificá"; primera versión "Tendencias de la liga"; bocetos "Sí, bocetos primero". Tendencias: "propongo todos, pero lo más importante dejemos de momento los goles y la estadistica"; datos nuevos "Sí, después"; córners "Sí"; filtros "Temporada, Rango de fechas / jornadas, Equipo, Ventana de forma".
- **L7** (usuario): "vamos con los bocetos". Rama `feat/bocetos-tendencias`.
- **L8** E1: bocetos en `design/tendencias-liga/` (manifiesto `design.json`, `feature` = este documento): `01-panel-analitico.html` (panel denso con barra lateral), `02-informe-guiado.html` (una pregunta por sección) y `03-por-mercado.html` (pestañas por mercado y selector de línea). Datos reales en `datos-reales.json`. El orquestador los revisó con capturas de Chrome a 1440 px; el implementador corrigió los solapes y revisó a 640 px. Falta que el usuario elija.
- **L9** (handoff del canvas): el usuario eligió `design/tendencias-liga/03-por-mercado.html` ("Por mercado"); `01-panel-analitico` y `02-informe-guiado` quedan como alternativas. Se implementa como E2 en la rama `feat/tendencias-v1`. El orquestador fija las decisiones de S10–S13: histórico = temporadas anteriores; jornadas desde `fbref_calendario` (2024–2026); ventanas 5/10 y exponencial con vida media de 3 jornadas; se excluyen los partidos ADJ. Se instalaron streamlit 1.67 y plotly 7.2 en `.venv`.
- **L10** E2a: `app/estadisticas.py` (201 líneas) con 44 pruebas; la suite completa da 152 passed. El explorador encontró que `datos-reales.json` (el que usan los bocetos) incluye los 2 partidos ADJ de 2026. Con la exclusión de S10, 2026 tiene 204 partidos: más de 2.5 en 53,9 % y ambos marcan en 53,9 % (el boceto muestra 54,4 % y 53,4 %). Los bocetos son la referencia visual, no la de los números. El 100 % de los partidos de 2026 queda con jornada asignada.
- **L11** E2b: la app corre en una vista previa local (`streamlit run` con un `db_supabase` falso que lee los CSV del repo, la misma foto cargada en Supabase), en http://127.0.0.1:8501. El orquestador la comparó con el boceto 03 en capturas de las tres pestañas a 1440 px: sin excepciones y con 8 gráficos. Se corrigieron el pie (decía CSV), la bajada de la métrica (histórico y n), los controles segmentados, el total % del ranking y el eje de jornadas. 11 pruebas AppTest y de gráficos; la suite da 163 passed. Se agregaron `app/LEEME.md` y la entrada en CHANGELOG. Handoff del canvas marcado como "implemented".
- **L12** (usuario, tras ver la vista previa): "creo que es más importante destacar la temporada/ año en curso que la comparación con los años anteriores, ya que, para las apuestas impacta de manera importante la forma actual del equipo y los goles, si es impoirtante ver lo hístorico como linea punteada en los graficos como está actualmente, pero gráficos enteros para comparar lo actual vs años anteriores no esta bueno, mejor ahi un mapa de calor de en que rango de minutos se marca más goles a nivel liga y que se pueda filtrar por equipo // además de eso, agrega en las visualizaciones los escudos de los equipos, descargados que dejé en carpeta modelo xg". Evidencia: en la carpeta solo están `bajar_imagenes.py` y `cache_imagenes/` (42 respuestas JSON de ESPN y TheSportsDB). No hay `escudos/` ni ninguna imagen, así que el script no llegó a guardar los PNG. El mapa de calor depende de E4 (minutos de gol extraídos de las páginas FBref guardadas). Rama `feat/temporada-actual-y-minutos`.
- **L13** (usuario, cuestionario): mapa de calor "Tramos × jornadas"; reemplazos "Forma del equipo elegido, Localía por equipo (temporada actual)"; escudos "En el repo de GitHub"; extracción "Sí: también tarjetas, faltas y córners (recomendado)". El usuario tiene que correr `python3 bajar_imagenes.py --todos --solo-escudos`.
- **L14** E4: `extraer_eventos_fbref.py` y las tablas nuevas, con 30 pruebas; la suite da 193 passed. Simulación sobre el caché real: 706 páginas y 704 partidos consistentes. Los 2 inconsistentes (`857a3ef2` y `9f82cbdd`) son partidos ADJ, con el resultado marcado con `*` en FBref: se excluyen. Eventos: gol 1650, penal 240, gol en contra 44, amarilla 3648, segunda amarilla 119, roja 202. No aparecieron equipos desconocidos. Cruce con `resultados_chile.csv`: 683 de 684 coinciden. La diferencia es `4ccf0cc0` (2024-03-11, U. Católica–Everton): FBref dice 2–4 y el CSV dice 1–4, así que es un desacuerdo entre fuentes, no un error del parser. Hay 20 partidos de 2026 en el caché posteriores al 01-11-2026. SQL para el usuario en `supabase/migraciones/001_eventos_y_estadisticas.sql`.
- **L15** E2c: rediseño implementado. Se quitaron los gráficos por temporada; se agregaron el mapa de calor (tramos × jornadas, con filtro por equipo y a favor/en contra), la forma del equipo y la localía por equipo; el histórico queda solo como línea punteada. El orquestador corrió `bajar_imagenes.py --todos --solo-escudos`: 16 escudos de 2026. "Everton CD" (ESPN) no tenía equivalencia, así que se agregó `Everton CD,Everton` a la semilla (54 filas; en la base se actualiza con el próximo `cargar_supabase.py` o `homologar_supabase.py --aplicar`). Cobreloa, Deportes Copiapó, Deportes Iquique y Unión Española (descendidos) no tienen escudo en las fuentes y se muestran solo con el nombre. Revisión visual a 1440 px en las dos pestañas: se corrigieron los escudos del ranking (pasaron al margen) y las etiquetas de la distribución. `cache_imagenes/` y `jugadores/` quedan en .gitignore; `bajar_imagenes.py` (del usuario) se versiona porque las pruebas de escudos comparan contra su regla de nombres.
- **L16** (usuario): "ahor asi tienes acceso a supabase, haz lo que haya que hacer directamente ahí". Se hizo por MCP: (1) se aplicó la migración `001_eventos_y_estadisticas` (tablas nuevas con RLS de lectura pública; el advisor de seguridad no marca problemas); (2) se agregó el alias `Everton CD → Everton` en `equivalencia_equipos` (54 filas); (3) se cargaron los CSV de `extraer_eventos_fbref.py --simular --csv` (mismo caché, sin descargar nada) en 5 lotes de INSERT: `eventos_partido` con 5903 filas (2024: 2063, 2025: 2032, 2026: 1808) y `estadisticas_equipo_partido` con 1408. Verificación en la base: 704 partidos con eventos, todos presentes en `partidos`, ninguno de 2024–2026 sin eventos (fuera de los ADJ); 703 de 704 coinciden con el marcador. La única diferencia es U. Católica–Everton del 11-03-2024: la base dice 1–4 y los eventos de FBref dan 2–4. Queda para que decida el usuario. La base ya estaba actualizada por el usuario hasta el 28-11-2026: 1765 partidos y 21671 filas de jugadores.
- **L17** (usuario, sobre U. Católica–Everton 2024): "Corregir a 2–4 directamente". UPDATE en `partidos` (goles_local 2, total_goles 6). Ahora 704 de 704 partidos cuadran con los eventos. El CSV local `resultados_chile.csv` conserva 1–4; la fuente de verdad es la base.
- **L18** (usuario): descartó el aviso de tablas vacías ("no lo hagamos"). Sesión de preguntas para los gráficos nuevos, con decisiones en S18 y S19.
- **L19** (usuario): "si" a los bocetos de Equipos (E10). Rama `feat/bocetos-equipos`. Datos reales para los bocetos en `design/equipos/datos-reales.json`, calculados desde Supabase hasta el 28-11-2026, sin ADJ. Tarjetas = amarilla + segunda amarilla + roja, desde `eventos_partido`. Árbitros con 5 o más partidos en 2026. Liga 2026: 9,94 córners y 5,24 tarjetas por partido (histórico 2024–25: 9,69 y 5,83). Escudos a 40 px en `design/equipos/escudos-40px.json`.
- **L20** E10, bocetos en `design/equipos/`: `01-por-mercado.html`, `02-ficha-equipo.html` y `03-tablero-comparativo.html`, cada uno escrito por un implementador. El orquestador los revisó con capturas a 1440 px y no encontró solapes. En los bocetos, los filtros de jornadas y local/visita son demostrativos (el JSON tiene totales de temporada); en la app van a recalcular. Falta que el usuario elija.
- **L21** (handoff del canvas): el usuario eligió `design/equipos/03-tablero-comparativo.html`; `01-por-mercado` y `02-ficha-equipo` quedan como alternativas. Se implementa en la rama `feat/pagina-equipos`. Las decisiones de S21 son del orquestador.
- **L22** E10: la página Equipos está implementada (`app/pagina_equipos.py`, `app/equipos_stats.py`, navegación en `app/app.py`; Tendencias pasó a `app/pagina_tendencias.py` sin cambios de comportamiento). La suite da 311 passed. El orquestador la revisó contra Supabase real a 1440 px: sin errores y Tendencias intacta. Se corrigieron las flechas de los deltas negativos (signo menos Unicode), el "None" en el escudo del promedio (PNG transparente), las etiquetas cortas con ayuda en el encabezado y las etiquetas de los gráficos de árbitros y minutos. Pendiente conocido: a 1440 px los grupos Tiros y Faltas del tablero quedan con scroll horizontal dentro de la tabla.
- **L23** (handoff del canvas, repetido): "Implement the design artboard design/equipos/03-tablero-comparativo.html". La página ya estaba implementada (L22). El orquestador interpreta el pedido como acercarla al boceto y reabre E10 con S22. Rama `feat/tablero-agrupado`.
- **L24** S22 hecho. El tablero se renderiza como tabla HTML (`st.html`) con encabezados agrupados, el selector "Ordenar por"/"Sentido" y la tabla plana en el expander. El orquestador midió la tabla en Supabase real a 1440 px con la barra lateral: ancho 946 de 946 px, sin scroll, con las cuatro familias visibles. Ajustó el ancho mínimo (900 px), la columna Equipo (150 px, nombres en dos líneas) y puso "Sentido" en su columna. La suite da 319 passed.
- **L25** (handoff del canvas): `design/equipos/02-ficha-equipo.html`. El tablero 03 ya está implementado; el orquestador integra la ficha en la misma página (S23). Rama `feat/ficha-equipo`.
- **L26** S23 hecho. La ficha de equipo se integró en la página Equipos (`ficha_kpis`, `ficha_lineas`, `ficha_valores`, `graficos.ficha_barras`). El orquestador corrigió una prueba con un conteo errado (10 → 11 filas). Revisión visual con Supabase real eligiendo U. de Chile: sin errores y 7 gráficos; muestra córners 6,21 (2.º de 16), tarjetas 2,21 (14.º) y tiros al arco 5,32 (3.º). La suite da 337 passed.
- **L27** El push de S23 a `main` fue rechazado: GitHub tenía el PR #1 (`feat/jugadores-posiciones`, commit e298a37, autor Mario Velez), con las páginas Jugadores y Posiciones y el filtro "6 primeros" en Equipos, hecho fuera de esta sesión. Se integró con merge, sin reescribir historia. Hubo un único conflicto en `app/graficos.py` (funciones nuevas al final del archivo en las dos ramas) y se conservaron ambas. La suite da 349 passed. Revisión en pantalla con Supabase real: las 4 páginas (Tendencias, Equipos, Jugadores, Posiciones) cargan sin errores. E11 llegó implementada por el PR; queda pendiente revisarla contra S19.
- **L28** (handoff del canvas): `design/equipos/01-por-mercado.html`. Los otros dos bocetos de Equipos ya están implementados; el orquestador integra este como pestaña "Por mercado" (S24). Rama `feat/equipos-por-mercado`.
- **L29** S24 hecho: pestañas "Tablero comparativo" y "Por mercado" en Equipos. El orquestador corrigió tres pruebas (el conteo de métricas, que ahora se acota a la liga y a la ficha, y la comparación de una Series con approx). Revisión visual con Supabase real de Córners, Tiros y eficacia y Faltas: sin errores. La suite da 371 passed. En paralelo, el explorador revisó la página Jugadores del PR #1 contra S19 y la encontró parcial: tiene rankings de goles, asistencias y tarjetas en totales y por tramo; le faltan el selector totales/por 90', la condición, el mínimo de minutos, la ficha del jugador, la dependencia goleadora, amarillas por 90' y % con tarjeta, y escudos; además, 4 bugs (selección vacía mal informada, `cargar_eventos` traga errores, equipos ADJ en el selector y sin aviso de jornadas).
- **L30** (usuario): aprobó completar la página Jugadores y pasó el link de la app publicada, https://modelo-xg-chile.streamlit.app. El orquestador revisó las 4 páginas en la nube: sin errores, con datos hasta el 28-11-2026. Pedido urgente del usuario: "podemos cargar la jornada 29? me parece que falta, esta tarea es urgente". En la base faltan los 6 partidos del 29-11 (los 2 del 28-11 ya estaban).
- **L31** Jornada 29, carga urgente. FBref no había publicado los 6 partidos del 29-11 (calendario bajado a las 00:01 del 30-11 sin marcador). Se cargaron desde la API pública de ESPN (scoreboard y summary de `chi.1`), con nombres homologados con el catálogo y verificación de que los goles de los eventos cuadran con cada marcador (6 de 6). Inserciones por MCP, sin tocar filas existentes: 6 partidos en `partidos`, 57 eventos y 12 filas de estadísticas con `match_id` "espn_<id>", y `marcador` en `fbref_calendario` para la jornada 29. Cruce global: 710 de 710 partidos cuadran. Faltan las planillas de jugadores (`jugadores_partido`) de esos 6 partidos: se completan cuando FBref publique, corriendo `bajar_soccerdata.py 2026 --jugadores` y `extraer_eventos_fbref.py`. El extractor reemplaza la temporada 2026, así que las filas "espn_" se sustituyen por las de FBref sin duplicarse.
- **L32** S25 hecho, con 31 pruebas nuevas. El orquestador actualizó la prueba del PR #1 que esperaba los nombres de pestaña anteriores. La suite da 402 passed. Revisión en pantalla con Supabase real: Jugadores sin errores y 8 gráficos; Tendencias, Equipos y Posiciones sin excepciones. El implementador también hizo que el mapa de calor de Tendencias muestre el error de S12 si fallan los eventos, porque `cargar_eventos` ya no los silencia.
- **L33** (usuario): "sigamos con detalle equipo"; en el cuestionario eligió "Ampliar la ficha que ya existe". El orquestador fija el detalle en S26. Rama `feat/ficha-goles-forma`, desde `main` (f593d41, con ESPN como fuente de Chile).
- **L34** S26 hecho por el worker, test-first (RED: 16 y 7 fallas; GREEN), con 24 pruebas nuevas; la suite da 831 passed. Decisiones del worker: la liga es el promedio de los equipos también en las líneas de goles del partido; tarjetas vacías no se dan con datos reales (`preparar_equipos` las deja en 0); la frase resumen de Goles es propia; el selector de forma se llama "Partidos". La captura sin interacción de Chrome no sirve para elegir un equipo, así que la revisión visual queda para el usuario en http://localhost:8502.
- **L35** (usuario): "fusiono con main y la subo a GitHub; -> haz esto". Fusionado en `main` y subido; 831 passed.
- **L36** (usuario): marcar E3 y E8 como hechas ("Sí, marcarlas como hechas"); siguiente: "E7: previa de un partido" (opción: "Página nueva para un partido por jugar: forma de ambos, cara a cara, árbitro y pronóstico del modelo. Primero bocetos."), y "continua".
- **L37** E7, bocetos en `design/previa-partido/` (manifiesto `design.json`, `feature` = este documento), con datos reales en `datos-reales.json` y `escudos-48px.json` (worker, solo lectura de Supabase). Partido de ejemplo: Cobresal–Colo-Colo, jornada 30 (06-12-2026), elegido por tener 13 partidos de cara a cara e historia 2026 completa de ambos. Ningún partido de la jornada 30 tiene árbitro asignado, así que los bocetos muestran el estado «por confirmar» y un ejemplo ilustrativo rotulado. Artboards, cada uno de un worker en paralelo: `01-tablero-mercados.html`, `02-cara-a-cara.html` y `03-informe-guiado.html`. Los tres revisados por sus autores en Chrome sin interfaz a 1440 y 640 px, sin desbordes ni errores de JS. Falta que el usuario elija.
- **L38** (usuario): eligió `design/previa-partido/03-informe-guiado.html` («Informe guiado»); `01-tablero-mercados` y `02-cara-a-cara` quedan como alternativas. Decisiones de la implementación en S28.
- **L39** S28 implementado por el worker, test-first (RED: 25 fallas y 22 errores; GREEN), con 45 pruebas nuevas; la suite da 878 passed. Contrastado contra Supabase real (solo lectura) con `datos-reales.json`: coincide, salvo los promedios por equipo de la liga (1,43 frente a 1,42 goles y 4,98 frente a 4,99 córners), porque el worker usa el total por partido dividido por 2. Decisiones del worker: el índice de preguntas va en la barra lateral, el mapa de minutos parte con el local atacando y una «jornada» sin número son los 7 días desde el primer partido.
- **L40** (usuario): el texto de S29. Sobre `.agents/`, `.claude/` y `graphify-out/obsidian/`: "eso no lo borres dejalo asi, es importante que puedas acceder a estas herramientas". El orquestador comprobó que graphify funciona (`graphify query` sobre `graphify-out/graph.json`).
- **L41** S29, boceto 03 iterado: «Partidos de la jornada 30», con 8 tarjetas agrupadas por día (hora de Chile, escudos, estadio, árbitro «por confirmar» y % de más de 2,5 goles del modelo). Las tarjetas reemplazan al selector. El JSON del boceto solo trae la cifra del partido de ejemplo; las otras 7 tarjetas muestran «—», con una nota que dice que en la app cada tarjeta lleva la suya. Revisado en Chrome sin interfaz a 1440, 900 y 640 px: sin desbordes ni errores de JS, y la selección funciona con mouse y con teclado. Falta la aprobación del usuario.
- **L42** (usuario): "quedó bien, apliquemos el cambio y subamos a gitub" (aprueba el boceto 03 con S29). Tarea futura: S30 / E14.
- **L43** S29 implementado por el worker, test-first (RED: 15 y 2 fallas; GREEN), con 15 pruebas nuevas, 1 reemplazada y 3 ajustadas porque ya no existe el selector; la suite da 892 passed. Hora de Chile: `fbref_calendario` guarda la hora local de cada liga (`ZONAS_LIGA` copia las zonas de `bajar_espn.LIGAS`, con una prueba de paridad) y se convierte a America/Santiago. El encabezado de la previa también pasa a hora de Chile. No hubo revisión en el navegador: el usuario pidió publicar con el boceto aprobado.
- **L47** (usuario): "vamos por F2, luego E14 y al final definimos que vamos a hacer con m4 / e9". F2 se cerró en `odd/tasks/fuente-espn.md` (L46). E14 se diseña en S30.
- **L48** E14 implementado por el worker, test-first (RED: 22 fallas; GREEN), con 26 pruebas nuevas y 1 reemplazada; la suite da 920 passed. El worker probó la migración 005 en un Postgres 17 local temporal: es idempotente, el índice único funciona, anon y authenticated no tienen permiso, service_role sí, y de dos transacciones simultáneas una espera el candado y queda rechazada. Decisiones: una reserva rechazada devuelve `[{"rechazada": motivo}]` y la línea de comandos sale con 0; la hora del motivo la formatea el SQL en hora de Chile; sin la función, la app vuelve a `puede_correr`.
- **L49** E14: verificación independiente con un bloqueo (B1): cualquier error de la reserva (permiso, red o índice único) hacía correr la actualización sin reserva. Corregido: solo se corre sin reserva si la función no existe (`PGRST202`, `42883` o «Could not find the function»). Con cualquier otro error no se actualiza y se devuelve «No se pudo reservar la actualización: …», y la línea de comandos sale con 1. También `search_path = public, pg_temp` (aviso A4). 11 pruebas nuevas (RED → GREEN); la suite da 931 passed. Resto de S30 verificado: 30 llamadas simultáneas en un Postgres local dan 1 concedida y 29 rechazadas, anon y authenticated no tienen permiso, la migración es idempotente, y en la base real no hay filas `en_curso` que la limpieza vaya a tocar.
