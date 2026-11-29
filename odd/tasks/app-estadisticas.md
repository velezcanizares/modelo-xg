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

## Tasks

| ID | Specs | Ruta | Estado | Commit |
|---|---|---|---|---|
| E1 | S5-S8 | bocetos (implementador, uno por artboard) → el orquestador revisa y abre el canvas → el usuario elige | en curso | — |
| E2 | S2, S4-S6, S8 | Tendencias v1 (goles y localía) | pendiente | — |
| E3 | S2 | publicación en Streamlit Cloud | pendiente | — |
| E4 | S3 | extraer eventos con minuto, faltas, córners y posesión de las páginas FBref guardadas → tablas nuevas en Supabase | pendiente | — |
| E5 | S3, S5 | Tendencias v2: tarjetas y árbitros, minutos de gol, córners | pendiente | — |
| E6 | S5 | ficha de equipo | pendiente | — |
| E7 | S5 | previa de un partido | pendiente | — |
| E8 | S5 | confiabilidad del modelo | pendiente | — |
| E9 | S3 | investigar una fuente de cuotas | pendiente | — |

## Log

- **L1** (usuario): el texto de S1.
- **L2** (usuario, cuestionario): gráficos "Plotly (recomendado)"; dónde corre: "Streamlit Community Cloud"; usuarios: "Yo y otras personas". Sobre la app vieja estudio_goles: "no se donde está, partamos de 0 mejor, el trabajo hecho posiblemente es de mala calidad".
- **L3** (usuario, cuestionario): mercados "Más/menos goles (over/under), Ambos equipos marcan, Mercados de jugador y tarjetas"; vistas: las cuatro; cuotas: "Quiero conseguirlas de una fuente"; forma: el texto de S4.
- **L4** (usuario, cuestionario): líneas de goles "Más/menos 1.5 y 2.5 del partido, Más/menos 3.5 del partido, Goles de cada equipo (team totals)", más "tarjertas amarillas, faltas en primer o segundo tiempo"; jugador: "Anotador, Remates y remates al arco, Tarjeta del jugador"; tarjetas: "Equipos + árbitro (recomendado)"; contexto: "Localía y cancha, Alineación y bajas", más "como le esta yendo al equipo en las ultimas fechas y mapa de calor de en que minuto o rango de minutos por partido marca más".
- **L5** Verificación de solo lectura de 3 páginas guardadas en `/Users/mario/soccerdata/data/FBref` (713 partidos, autorizada por el usuario): traen eventos con minuto (goles, tarjetas, cambios), y por equipo faltas, córners, posesión, tiros al arco, atajadas, centros, intercepciones y fueras de juego. Las faltas vienen como total del partido, no por tiempo; no hay tablas "misc".
- **L6** (usuario, cuestionario): verificación "Sí, verificá"; primera versión "Tendencias de la liga"; bocetos "Sí, bocetos primero". Tendencias: "propongo todos, pero lo más importante dejemos de momento los goles y la estadistica"; datos nuevos "Sí, después"; córners "Sí"; filtros "Temporada, Rango de fechas / jornadas, Equipo, Ventana de forma".
- **L7** (usuario): "vamos con los bocetos". Rama `feat/bocetos-tendencias`.
- **L8** E1: bocetos en `design/tendencias-liga/` (manifiesto `design.json`, `feature` = este documento): `01-panel-analitico.html` (panel denso con barra lateral), `02-informe-guiado.html` (una pregunta por sección) y `03-por-mercado.html` (pestañas por mercado y selector de línea). Datos reales en `datos-reales.json`. El orquestador los revisó con capturas de Chrome a 1440 px; el implementador corrigió los solapes y revisó a 640 px. Falta que el usuario elija.
