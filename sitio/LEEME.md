# Sitio estático indexable (`sitio/`)

Google no indexa Streamlit. Este paquete genera cada día páginas HTML livianas que sí se buscan antes de cada fecha
("Cobresal vs Colo-Colo pronóstico", "córners Colo-Colo", "árbitro José Cabero tarjetas") y las publica en GitHub Pages.
La app de Streamlit sigue siendo el laboratorio interactivo y se enlaza desde todas las páginas.

Solo la Primera División de Chile (`CHI`). Reutiliza los cálculos puros de `app/` (`previa_stats`, `equipos_stats`,
`modelo_app`); no usa Streamlit ni escribe en Supabase (lee con la clave publishable).

## Uso

```bash
pip install -r requirements-sitio.txt
export SUPABASE_URL=... SUPABASE_KEY=...        # clave publishable (solo lectura)
python -m sitio.generar --salida _site [--base-url https://velezcanizares.github.io/modelo-xg]
python -m sitio.generar --salida _site --datos-falsos   # datos sintéticos, sin red (pruebas y vista previa)
```

Vista previa local: `python -m http.server -d _site 8000` y abrir <http://localhost:8000/>. Los links son relativos, así que
funcionan igual en esa carpeta que bajo `/modelo-xg/` en GitHub Pages (no abrir los archivos con `file://`).
Con `--datos-falsos` las páginas llevan `noindex` y un aviso visible: no se deben publicar.

## Qué genera

| URL | Contenido |
|---|---|
| `/` | Próxima fecha (tarjetas por día en hora de Chile), fechas recién jugadas, qué es el modelo y qué tan bueno es (mercados «mejor que el promedio» según `validacion_ml`), links a equipos y árbitros |
| `/previa/<local>-vs-<visita>-<aaaa-mm-dd>/` | «La previa en 30 segundos», córners por equipo y total, tarjetas y árbitro, goles, ambos marcan, minutos de gol, forma, cara a cara, los 24 mercados con cuota justa (1/p), la cuota de referencia de OddsPapi (Pinnacle o bet365, con su probabilidad sin margen, solo si hay filas en `cuotas_ml`) y el botón «Ver la previa interactiva». Cada mercado va como «Confiable» u «Orientativo» |
| `/equipo/<slug>/` | Resumen del equipo en la temporada: forma, goles, córners/tarjetas/tiros frente a la liga, próximo partido con lo que dice el modelo |
| `/equipo/<slug>/corners/` y `/tarjetas/` | A favor y en contra por partido, de local y de visita, % sobre las líneas típicas, últimos partidos |
| `/arbitro/<slug>/` | Tarjetas por partido, % sobre 4,5, comparación con la liga, últimos partidos, aviso de muestra baja (menos de `MUESTRA_MINIMA_ARBITRO` = 8) |
| `/fecha/<n>/` | Los partidos de la fecha por día: córners 4,5 («mejor que el promedio»), tarjetas +4,5 y goles +2,5 (orientativos); links a la fecha anterior y siguiente solo si tienen página |
| `/rankings/`, `/rankings/corners/`, `/rankings/tarjetas/`, `/rankings/arbitros/` | Rankings con respuesta directa en la primera línea. Árbitros con menos de 8 partidos van como muestra baja; las tablas se pueden ordenar con `tabla.js` (opcional) |
| `/posiciones/` | Tabla de la temporada con partidos adjudicados (ADJ) vía `app/posiciones.py` y últimos 5 partidos con texto accesible |
| `/equipos/`, `/arbitros/` | Índices de equipos y árbitros |
| `/historial/` | «¿Qué tan bueno es el modelo?»: mercados «mejor que el promedio», veredicto por mercado, calibración (diagonal + referencia de la liga), «Dijimos / pasó» desde `pronosticos_archivo` (con lo que decía la casa si hay `cuotas_archivo`) y «Modelo vs. casa de apuestas» (Brier del modelo y de la casa por familia de mercados, con aviso de muestra chica bajo 30 partidos; solo si hay cuotas archivadas); sin partidos archivados jugados muestra un estado vacío |
| `/previa/<slug>/compartir.png` | Imagen 1200×630 para compartir (Open Graph y Twitter `summary_large_image`) |
| `/404.html`, `/sitemap.xml`, `/robots.txt`, `/estilo.css`, `/escudos/` | Soporte. Solo se copian los escudos usados, reducidos a 64×64 |

Ejemplos: `/previa/cobresal-vs-colo-colo-2026-12-06/`, `/equipo/union-la-calera/corners/`, `/arbitro/jose-cabero/`.

Slugs: minúsculas, sin tildes, lo que no es letra o número pasa a `-` y se quitan los apóstrofes («Unión La Calera» →
`union-la-calera`, «O'Higgins» → `ohiggins`). Si dos nombres distintos dan el mismo slug, el generador falla en vez de pisar una página.

### Previas de partidos ya jugados

Cada ejecución reemplaza todo el sitio, así que además de la próxima fecha se generan las previas de las **dos últimas jornadas ya
jugadas** para que los links no mueran el día del partido. Muestran el resultado real junto a lo que dijo el modelo, tomado de
`pronosticos_archivo` (si la tabla no existe o no tiene filas, la página sale solo con el resultado y las estadísticas previas al
partido). Si hay cuotas en `cuotas_archivo`, la tabla de mercados muestra la última cuota guardada antes del partido. Un historial público completo de todas las previas es una función futura.

### Imagen para compartir

`sitio/compartir.py` dibuja con Pillow (sin navegador) un PNG por previa: escudos, fecha y los tres números clave con su insignia. Usa
Liberation Sans reducida (`sitio/fuentes/`, licencia OFL en `LICENCIA.txt`). Si Pillow o la fuente fallan, el build **no** cae: avisa por
`stderr`, omite el PNG y las metas `og:image`/`twitter:image` de esa previa.

### Regla del número grande de córners

`sitio/reglas.py::corners_titular`: línea 4,5 «mejor que el promedio» del equipo (local o visita) de mayor probabilidad del modelo; si ninguno la tiene,
el mercado de córners «mejor que el promedio» de mayor probabilidad; si no hay ninguno, el 4,5 de mayor probabilidad como «Orientativo». Siempre es la
probabilidad del modelo; la frecuencia de la temporada solo aparece como texto de apoyo rotulado («En 2026, X superó 4,5 córners en 69 % de sus partidos»).

## SEO y livianeza

Cada página: `<html lang="es-CL">`, `<title>` único, meta description, canonical (con `--base-url`), Open Graph y Twitter card, JSON-LD
(`SportsEvent`, `SportsTeam`, `Person`, `WebSite` y `BreadcrumbList`), migas e links internos entre previas, equipos y árbitro.
Un solo CSS y un JavaScript mínimo opcional (`tabla.js`, solo en rankings, para ordenar; sin él las tablas se leen igual), barras en CSS, escudos PNG con `width`/`height`/`alt`. Todos los datos se escapan (Jinja2 con autoescape).
Cada página lleva el aviso de juego responsable (`app/juego_responsable.TEXTO`), «Datos: FBref y ESPN», la hora de actualización en
Chile y los links a X, LinkedIn y GitHub (`app/redes.py`).

## Publicar en GitHub Pages

El workflow `.github/workflows/sitio.yml` corre al terminar bien «Pronósticos del modelo», a mano (`workflow_dispatch`) y al subir cambios
a `sitio/` en `main`. Configuración, una sola vez:

1. **Settings → Pages → Build and deployment → Source: GitHub Actions.**
2. Los secretos `SUPABASE_URL` y `SUPABASE_KEY` (clave publishable) ya existen por el workflow de pronósticos.
3. Variables opcionales (**Settings → Secrets and variables → Actions → Variables**): `SITIO_BASE_URL` (si la URL pública no es la de
   github.io), `URL_APP` (app de Streamlit; por defecto `https://modelo-xg-chile.streamlit.app`) y `GOATCOUNTER_CODIGO` y `GOOGLE_SITE_VERIFICATION`.

## Analítica (GoatCounter, sin cookies)

1. Crea una cuenta gratis en <https://www.goatcounter.com> y elige un código (queda `https://<codigo>.goatcounter.com`).
2. Crea la variable `GOATCOUNTER_CODIGO` con ese código.

Solo si la variable existe se agrega `<script data-goatcounter="https://<codigo>.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>`.
Sin ella no hay ningún script. No hay otros rastreadores ni cookies. El único otro script es `tabla.js` en los rankings.

## Verificación de Google Search Console

Crea la variable `GOOGLE_SITE_VERIFICATION` con el código de la meta HTML que entrega Search Console. Solo si existe se agrega
`<meta name="google-site-verification" content="…">`.

## Pruebas

`python -m pytest -q tests/test_sitio.py` (sin red: usa `--datos-falsos`).
