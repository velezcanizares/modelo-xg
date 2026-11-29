# App de estadísticas: Tendencias de la liga

App Streamlit de `app/` que lee la base de Supabase del proyecto y dibuja las tendencias de goles y localía de la Primera División de Chile. Es la pantalla **Tendencias de la liga v1**, hecha sobre el boceto 03 «Por mercado» (`design/tendencias-liga/03-por-mercado.html`).

## Qué muestra

- **Encabezado**: "Datos hasta el <fecha del último partido> · <n> partidos" de la temporada elegida.
- **Filtros**: temporada (2020–2026, por defecto la última), jornadas desde–hasta, equipo a resaltar y ventana de forma (Últimos 5, Últimos 10 o Ponderada por recencia).
- **Pestaña «Más/menos goles»**: selector de línea (más de 1,5, 2,5 o 3,5), métrica grande con su delta frente al histórico, evolución por temporada, goles por jornada con la forma y ranking por equipo.
- **Pestaña «Ambos marcan»**: métrica, evolución y ranking, con la valla invicta como marcador secundario.
- **Pestaña «Localía»**: % local, empate y visita frente al histórico; barras apiladas por temporada y goles de local frente a visita.
- **Debajo de las pestañas**: distribución de goles por partido (0 a 6+), de la temporada frente al histórico.
- Las tablas de cada gráfico están en «Ver tabla de datos». Los números usan coma decimal.

## Cómo correrla localmente

Desde la raíz del repo:

1. Instalar las dependencias livianas de la app:

   ```bash
   pip install -r app/requirements.txt
   ```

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

Las cuentas viven en `app/estadisticas.py`, sin Streamlit, y tienen pruebas en `tests/test_estadisticas.py`.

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
- **Sin tarjetas, árbitros, minutos de gol ni córners**: van en Tendencias v2 (E5), cuando se carguen esos datos.
- **Los bocetos no son la referencia de los números**: `design/tendencias-liga/datos-reales.json` incluía los partidos ADJ de 2026; con la exclusión de arriba, 2026 da más de 2,5 en 53,9 % y ambos marcan en 53,9 %.
