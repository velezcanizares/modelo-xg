# Bocetos x10 del sitio estático

Seis bocetos HTML autocontenidos (CSS inline, escudos como data URI, sin frameworks, sin JavaScript salvo el orden de la tabla del 04) con datos reales
al 3 dic 2026. Son para aprobar el diseño: no tocan `sitio/` ni la base de datos.

## Cómo se regeneran

```bash
export SUPABASE_URL=https://hytahhpvixllmciwzybc.supabase.co SUPABASE_KEY=<clave publishable>
PYTHONPATH=. python design/sitio-x10/volcar_datos.py     # lee Supabase (solo lectura) -> datos-reales.json y escudos-56px.json
python design/sitio-x10/armar_bocetos.py                 # datos-reales.json -> 01..06 (sin red)
NODE_PATH=$(npm root -g) node design/sitio-x10/capturas.js <carpeta>   # capturas 390 y 1280, mide scrollWidth, renderiza 02-imagen-compartir.png
```

`volcar_datos.py` reutiliza `sitio.datos`, `sitio.paginas` y las funciones de `app/` (`previa_stats`, `equipos_stats`, `modelo_app`, `posiciones`), más
`calibracion_ml` leída directo. `medir.js` da la altura de cada bloque a 390 px.

## Sistema visual (común)

- Colores: los mismos tokens de `design/previa-partido/design.json` y `sitio/estatico/estilo.css` (azul `#1d5fa8`, verde confiable, ámbar orientativo), con modo oscuro.
- Series local/visita: azul `#1d5fa8` y naranja quemado `#c2410c` (validadas con el validador de paleta: separación para daltonismo protan ΔE 22, normal ΔE 30; en oscuro `#5aa0e6`/`#e5733a`).
  El ámbar queda reservado para «Orientativo» y el verde para «Confiable», nunca para series.
- Escala tipográfica: 12 / 13 / 14 / 16 / 20 / 24 / 36 px. Cifras tabulares. Formato chileno (coma decimal, `64 %` con espacio duro).
- «Confiable» (verde, ✓) y «Orientativo» (ámbar, ≈) siempre con texto o `aria-label`, nunca solo color.
- Todos llevan aviso de juego responsable (`app/juego_responsable.TEXTO`), «Datos: FBref y ESPN», hora de actualización y links al laboratorio.
- Los links entre bocetos son relativos, para navegar la maqueta completa.

## Alturas medidas (Playwright, ancho 390 px, página completa) y sin scroll horizontal

| Boceto | 390 px | 1280 px | `scrollWidth` a 390 |
|---|---|---|---|
| 01 previa (grupos cerrados salvo córners) | **2.421 px** (hoy 10.858 px) | 2.287 px | 390 |
| 02 imagen para compartir | 1200×630 PNG | | |
| 03 inicio y navegación | 3.303 px | 1.747 px | 390 |
| 04 rankings | 2.689 px | 2.513 px | 390 |
| 05 posiciones y fecha | 3.199 px | 2.047 px | 390 |
| 06 historial | 5.336 px | 3.317 px | 390 |

La previa pasa de ~13 pantallas a ~3 (2.421 px incluye cabecera, aviso y pie). Abrir los grupos de tarjetas y goles suma unos 600 px.
Con todo abierto queda en torno a 3.000 px frente a los 10.858 actuales.

---

## 01 · `01-previa.html` (Cobresal vs Colo-Colo, 6 dic, 18:00)

**Qué muestra.** Hero con escudos, fecha y hora de Chile, estadio y árbitro; mini-nav pegajosa (Córners · Tarjetas · Goles · Forma); «La previa en 30 segundos»
como tres tarjetas (la de córners grande y con borde verde, tarjetas y goles medianas con borde ámbar); una sección por tema con un solo gráfico SVG;
los 24 mercados en tres `<details>` (córners abierto, con los 5 confiables primero y separador «Orientativos»); forma de los dos equipos y cara a cara.

| Elemento | Fuente |
|---|---|
| Probabilidades, cuota justa (1/p), confiable | `pronosticos_ml` + `validacion_ml` vía `previa_stats.informe` / `modelo_app.tabla_mercados` |
| Barra «Liga» de la tarjeta | frecuencia de la temporada de la liga (`previa_stats.frecuencias`) |
| Córners esperados y goles esperados (λ) | `pronosticos_ml.lambda_local/visita` |
| Gráfico de córners (últimos 10 partidos, a favor y en contra, línea 4,5) | `estadisticas_equipo_partido` vía `equipos_stats.preparar_equipos` |
| Barras de tarjetas y goles esperados vs promedio de temporada | λ del modelo, `corners_tarjetas`, `goles` de `previa_stats.informe` |
| Árbitro | `fbref_calendario` (hoy «por confirmar» en los 8 partidos) |
| Forma y cara a cara | `partidos` |

**Cambios frente a hoy.** El número que importa va arriba y distinto del resto; 24 barras iguales pasan a tablas compactas en grupos; un gráfico por sección;
altura 10.858 → 2.421 px; el árbitro aparece como estado explícito en vez de un hueco.

**Hallazgo importante.** El ejemplo del encargo («Colo-Colo 69 %») sale de la frecuencia de la temporada (`resumen`), no del modelo. El modelo da **63,6 %** para
Colo-Colo +4,5 córners. El boceto muestra el 64 % del modelo en grande y el 69 % de la temporada en la línea de apoyo. Hoy la previa publicada usa la frecuencia en
ese texto; conviene corregirlo en la versión de producción.

## 02 · `02-imagen-compartir.html` y `.png`

Tarjeta 1200×630 para Open Graph/Twitter y posts en X: escudos, nombres, fecha, estadio, los tres números clave con insignia, nombre del sitio y «+18 · Estimaciones,
no recomendaciones». Datos del 01. Se renderiza con Playwright (`capturas.js`). En producción: una imagen por previa generada con el mismo HTML y `og:image` en cada página
(el 01 ya lo referencia).

## 03 · `03-inicio-y-navegacion.html`

Cabecera global pegajosa (Fecha · Equipos · Árbitros · Rankings · Posiciones · Historial; en móvil se desplaza en horizontal), «Lo más destacado de la fecha» (más córners esperados,
señal confiable más alta, árbitro más estricto de la temporada), 8 partidos de la fecha 30 agrupados por día con el número de córners de cada equipo, accesos a rankings/posiciones/historial, los 16 equipos y link al laboratorio.
Fuentes: `pronosticos_ml`, `validacion_ml`, `equipos_stats.arbitros` (mínimo 8 partidos), `partidos`.
**Cambia:** hoy el inicio es una lista de partidos sin números ni hubs. Aquí cada tarjeta ya da la señal de córners.

## 04 · `04-rankings.html`

`/rankings/corners/` «Equipos con más córners · Primera División 2026»: respuesta directa en la primera línea (¿qué equipo saca más córners?), gráfico de mancuernas a favor/en contra de los 16 equipos,
tabla ordenable (a favor, en contra, local, visita, % de partidos con más de 4,5 y % total +9,5; en móvil se ocultan local, visita y total). El orden usa unas líneas de JS; sin JS queda ordenada por «A favor».
Más dos bosquejos (recuadro punteado) para `/rankings/tarjetas/` y `/rankings/arbitros/`, este con aviso de «muestra baja» (< 8 partidos).
Fuente: `equipos_stats.tablero` y `equipos_stats.arbitros`. **Cambia:** páginas nuevas; hoy esta información solo está en Streamlit.

## 05 · `05-posiciones-y-fecha.html`

`/posiciones/`: PJ G E P GF GC DG Pts y últimos 5 (en móvil, puntos de colores bajo el nombre; GF/GC se ocultan). `/fecha/30/`: los 8 partidos con córners (confiable) y tarjetas/goles (orientativos), enlaces a la previa y a las fechas vecinas.
Fuente: `app/posiciones.tabla` sobre `partidos`; fecha: igual que el 03. **Cambia:** páginas nuevas.

## 06 · `06-historial.html`

`/historial/` «¿Qué tan bueno es el modelo?»: explicación en lenguaje simple y la regla de «Confiable»; «Si dijimos 70 %, falla 3 de cada 10»; tabla de los 24 mercados (veredicto, ventaja y su intervalo frente a la liga y a liga + condición, partidos, periodo)
desde `validacion_ml`; tres curvas de calibración (córners local +4,5, córners visita +4,5, goles +2,5) desde `calibracion_ml`, con la diagonal; y el diseño de «Dijimos / pasó» con mensaje de estado vacío (`pronosticos_archivo` tiene 0 filas) y dos filas de **ejemplo** claramente marcadas, con equipos ficticios.
Tono honesto: muestra el tramo donde falla (dijo 61 %, pasó 43 %) y que el mercado de goles +2,5 no distingue partidos. **Cambia:** hoy la confiabilidad es un párrafo en el inicio.

---

## Preguntas abiertas

1. **Árbitros.** Los 8 partidos de la fecha 30 salen «por confirmar» en `fbref_calendario`. ¿Prefieres ocultar la línea hasta que haya designación o mantener el estado explícito, como en el boceto?
2. **Número del titular.** ¿Usamos siempre la línea de 4,5 para elegir el equipo estrella de córners (criterio del boceto), o la probabilidad más alta de los 5 confiables (que sería otra línea según el partido)? En el 03 se usa la más alta.
3. **Frecuencia vs modelo** (ver hallazgo del 01): ¿aceptas corregir el texto actual para que el titular sea siempre la probabilidad del modelo?
4. **Posiciones.** `partidos` excluye los adjudicados en mesa y los PJ difieren (27 a 29): la tabla no es la oficial. ¿La publicamos así con la nota, o usamos `app/posiciones` con los ADJ?
5. **Alcance de rankings y de equipos.** ¿Hacemos también `/rankings/tarjetas/` y `/rankings/arbitros/` completos, y una página `/equipos/` índice (ahora solo hay chips en el inicio)?
6. **Imagen para compartir.** ¿Una por previa (generada en el workflow con Playwright o Pillow) o una sola genérica por fecha para empezar?
7. **Navegación móvil.** Seis enlaces no caben en 390 px: la barra se desplaza (Árbitros queda cortado como pista). ¿Prefieres menú hamburguesa o dos filas?
8. **Historial en producción.** Las calibraciones usan el modelo elegido por mercado. ¿Mostramos también la curva del modelo de referencia (liga) en cada gráfico para que se vea la diferencia?
9. **Tono.** ¿El mensaje «falla 3 de cada 10» te parece bien para el historial o prefieres algo menos directo?
