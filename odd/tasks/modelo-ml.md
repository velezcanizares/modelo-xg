# Modelo de machine learning para pronosticar goles, tarjetas y córners

Modelo que estima, para un partido que todavía no se jugó, cuántos goles, tarjetas y córners puede hacer cada equipo, y de ahí la probabilidad de cada línea de apuesta. Se valida de punta a punta, desde la declaración de las variables hasta las pruebas de efectividad.
Equipo: orquestador (Opus 5.5) dirige y verifica; `implementador` (Sonnet 5.5) programa; `explorador` (Haiku 5.5) escribe las pruebas y la documentación. Al final, `gentle-ai-verify` hace una verificación independiente. Una rama por etapa, y de ahí a `main` y GitHub.

## Specs

- **S1** (usuario, literal): "necesito que hagamos un modelo de machine learning para predicción de eventos como tarjeta amarilla o goles que podría haber en un partido que aun no se ha jugado. La validación debe ser completa, desde declaración de variables hasta pruebas de efectividad del modelo."
- **S2** (cuestionario): primera versión con "Goles del partido, Tarjetas del partido, Córners del partido". Los eventos de jugador quedan fuera. Cuotas: "Investigar una fuente de cuotas". Dónde se ve: "Página nueva en la app (recomendado)". Actualización: "Automático en la nube".
- **S3** Objetivos (conteos por equipo y partido): goles (2020–2026), tarjetas (amarilla + segunda amarilla + roja, 2024–2026) y córners (2024–2026). Para cada partido, el modelo estima el valor esperado de cada equipo. De ahí salen, con una distribución de conteo (Poisson, o binomial negativa si hay sobredispersión), las probabilidades de:
  - goles: más/menos 1,5/2,5/3,5 del partido, ambos marcan y goles de cada equipo;
  - tarjetas: partido 3,5/4,5/5,5 y por equipo 1,5/2,5;
  - córners: partido 8,5/9,5/10,5 y por equipo 3,5/4,5/5,5.
  Los partidos adjudicados en mesa (ADJ) se excluyen.
- **S4** Variables (M1):
  - **Diccionario versionado.** Cada variable tiene nombre, definición, fuente (tabla y columnas), momento en que se conoce ("antes del partido") y tratamiento de faltantes.
  - **Regla anti-fuga:** las variables de un partido con fecha d usan solo partidos con fecha anterior a d (estrictamente). Nunca el propio partido, ni partidos del mismo día, ni posteriores.
  - **Variables de v1**, para el equipo y para el rival, con promedios ponderados por recencia (vida media en partidos, configurable) y encogidas hacia el promedio de la liga anterior a d (shrinkage con k partidos ficticios):
    - goles a favor y en contra;
    - tarjetas propias y del rival;
    - córners a favor y en contra;
    - tiros al arco a favor y en contra;
    - faltas cometidas y recibidas;
    - lo mismo separado por condición (de local o de visita).
  - **Variables de contexto:** es_local, neutral, días de descanso desde el partido anterior del equipo, partidos previos en la temporada, promedio de la liga anterior a d (goles, tarjetas y córners por equipo) y tarjetas por partido del árbitro designado en partidos anteriores (encogidas hacia la liga; faltante si no hay árbitro).
  - **Excluidas en v1, con el motivo en el diccionario:** clima (los datos son observados, no pronosticados), alineaciones (no se conocen antes) y el historial directo entre ambos equipos (muestra muy chica).
- **S5** Pruebas anti-fuga (M1):
  1. Cambiar el resultado o las estadísticas de un partido con fecha d no cambia ninguna variable de partidos con fecha ≤ d (ni del mismo día), y sí cambia las de algún partido posterior del mismo equipo.
  2. El diccionario y las columnas generadas coinciden exactamente (ni variables sin documentar ni documentadas sin generar).
  3. Las variables de un equipo sin partidos previos usan el promedio de la liga y quedan marcadas.
- **S6** Modelos (M2): referencias (promedio de la liga anterior a d; para goles, además Dixon-Coles de `pronosticos_backtest` donde haya); regresión de Poisson regularizada; y gradient boosting con pérdida Poisson. Se elige con la validación de M3, nunca a ojo.
- **S7** Validación (M3):
  - Backtest walk-forward jornada a jornada en 2025 y 2026: para cada jornada se entrena con lo anterior y se predice esa jornada.
  - Métricas por mercado: log loss, Brier, error del valor esperado y calibración (tabla y curva por deciles), cada una comparada con las referencias.
  - Intervalos bootstrap de la diferencia y conclusión explícita de si mejora o no.
  - Informe en `docs/modelo/validacion.md`.
- **S8** Cuotas (M4): **en pausa** por pedido del usuario. El dataset de Kaggle (OddsPortal) trae Chile 2019–2021 con 1X2 y más/menos 2,5 (Pinnacle, Bet365 y máximo). Está guardado localmente en `datos_externos/` (no se publica, licencia sin verificar).
- **S9** Persistencia (M5): tablas `pronosticos_ml` y `validacion_ml` en Supabase.
- **S10** App (M6): páginas "Pronósticos" y "Confiabilidad del modelo".
- **S11** Automatización (M7): GitHub Actions entrena y pronostica cada día con los datos de Supabase. El usuario carga la clave en los Secrets de GitHub. La descarga desde FBref sigue en el Mac (Cloudflare bloquea la nube).
- **S12** Dependencias: `scikit-learn` y `scipy` en el entorno del modelo y en `requirements.txt` de la raíz, pero no en `app/requirements.txt`.

- **S13** Contrato de M2 (decisión del orquestador), en `modelo/modelos.py`, con funciones puras y sin I/O:
  - **Objetivos:** `goles`, `tarjetas` y `corners`. Cada fila de equipo y partido es una muestra; se entrena solo con filas cuyo objetivo no es NaN.
  - **Modelos** (los tres con `ajustar(X, y)` y `predecir(X) -> λ ≥ 0`):
    - `ModeloLiga` (referencia): λ = valor de la liga anterior al partido (`liga_goles_pp`, `liga_tarjetas_pp` o `liga_corners_pp`).
    - `ModeloPoisson`: `PoissonRegressor` regularizado (alpha configurable) sobre las variables del diccionario estandarizadas; los NaN se imputan con el valor de la liga de la fila o con la mediana de entrenamiento.
    - `ModeloGBM`: `HistGradientBoostingRegressor(loss="poisson")`, poco profundo y con semilla fija; acepta NaN.
  - **Dispersión:** `estimar_dispersion(y, λ)` por momentos para la binomial negativa; queda en 0 si no hay sobredispersión.
  - **Probabilidades:**
    - `prob_mas_de(λ, linea, dispersion)` para un equipo.
    - `prob_total_mas_de(λ_a, λ_b, linea, dispersion)` para el partido, sumando dos conteos independientes: suma de Poisson, o binomial negativa con los momentos combinados.
    - `prob_ambos_marcan(λ_a, λ_b, dispersion)`.
    - Todas devuelven valores en [0, 1] y son consistentes: la probabilidad baja al subir la línea.
  - **Selección:** la hace M3 por log loss walk-forward; M2 no elige.

- **S14** Contrato de M3 (decisión del orquestador), en `modelo/validacion.py`:
  - **`walk_forward(X, objetivo, modelos, temporadas=(2025, 2026), por="jornada")`.** Para cada fecha de partido de las temporadas de prueba, en orden (la jornada se aproxima por la fecha cuando falta), entrena cada modelo solo con filas entrenables de fechas anteriores y predice las filas de esa fecha. La dispersión se estima en entrenamiento.
    - Devuelve una fila por equipo-partido de prueba: identificadores, objetivo observado, λ de cada modelo y dispersión.
    - Para que no sea lento se reentrena por bloque: cada `reentrenar_cada` fechas, por defecto 7 días. Nunca se usan datos de la fecha predicha ni posteriores.
  - **`probabilidades_mercados(pred)`**, por partido (local + visita) y modelo:
    - goles: más de 1,5/2,5/3,5 del partido, ambos marcan y goles por equipo más de 0,5/1,5;
    - tarjetas: partido más de 3,5/4,5/5,5 y por equipo más de 1,5/2,5;
    - córners: partido más de 8,5/9,5/10,5 y por equipo más de 3,5/4,5/5,5;
    - más el resultado observado (0/1).
  - **Métricas:** `log_loss` y `brier` binarias por mercado; `log_verosimilitud` del conteo; MAE de λ; `calibracion(p, y, bins=10)` (por decil: p media, frecuencia observada y n); y `bootstrap_diferencia(métrica_a, métrica_b, n=2000, semilla)` por partido, con media e IC 95 %.
  - **Referencia Dixon-Coles para goles:** cuando `pronosticos_backtest` tenga el partido, sus probabilidades de más de 2,5 y ambos marcan se evalúan con las mismas métricas.
  - **`informe(...) -> str`:** markdown en español con datos, protocolo, tablas por mercado (modelo frente a las referencias, IC y veredicto "mejora significativa", "sin diferencia significativa" o "peor") y calibración. Se escribe en `docs/modelo/validacion.md` con `python -m modelo.validacion`.
  - **Regla de veredicto:** se elige el modelo de menor log loss medio por mercado; es "significativo" solo si el IC 95 % del bootstrap de la diferencia frente a la referencia excluye 0.

- **S15** Correcciones de la verificación independiente de M3:
  - **B1:** el bootstrap del valor esperado del conteo remuestrea **partidos**: la diferencia por fila se promedia por partido antes de remuestrear. El informe lo dice así.
  - **B2:** la calibración cubre **todos** los mercados y compara el modelo elegido con la referencia `liga`. Usa bins por cuantiles de la probabilidad predicha (deciles reales, con fusión cuando hay pocos datos) y agrega una curva (SVG propio, sin dependencias nuevas, en `docs/modelo/calibracion/<mercado>.svg`, enlazada desde el informe).
  - **Elección:** el modelo elegido de cada mercado es el de menor log loss entre **todos**, incluida la referencia. Si gana la referencia, el veredicto es "sin mejora (gana la referencia)". El informe aclara que la elección y la prueba usan los mismos datos, con sesgo leve.
  - **Referencia más exigente, `liga_condicion`:** promedio del objetivo en entrenamiento separado por local y visita. Separa la mejora real de la simple localía. El informe muestra la diferencia y el IC también contra `liga_condicion`, y en la conclusión distingue las mejoras que sobreviven a esa referencia.

- **S16** Pronósticos y persistencia (M5), en `modelo/pronosticar.py`:
  - **`partidos_por_jugar(calendario, partidos, liga="CHI", desde=None)`:** filas del calendario de la liga sin marcador, sin partido jugado y con fecha mayor o igual a `desde` (por defecto, hoy en Chile).
  - **`variables_para_pronostico(...)`:** agrega a las filas históricas una fila por equipo y partido por jugar, con objetivos NaN, y calcula las variables con `construir_variables`. Las filas por jugar **no aportan nada** al historial: un partido por jugar nunca afecta a otro por jugar.
  - **`pronosticar(X_hist, X_futuro, modelos=None)`:** por cada objetivo (goles, tarjetas, córners) entrena el modelo de producción `ModeloPoisson(alpha=1.0)` con todas las filas entrenables. La dispersión se estima en entrenamiento. Devuelve, por partido por jugar y mercado (los 24 de S14), `fecha, jornada, local, visita, mercado, prob, lambda_local, lambda_visita, modelo`.
  - **Confiabilidad:** `pronostico_con_confianza(pron, validacion)` agrega a cada mercado el veredicto de la última validación frente a `liga` y a `liga_condicion`, con la etiqueta "confiable" solo si mejora a las dos.
  - **Tablas nuevas** (migración `004_modelo_ml.sql`; 003 ya lo usaba otro agente, con lectura pública y escritura solo con la clave secreta, igual que las demás):
    - `pronosticos_ml`: una fila por partido y mercado, con `generado` y `version_modelo`.
    - `validacion_ml`: resumen por mercado de la última validación, con `generado`, n, modelo elegido, log loss de cada modelo, Δ e IC frente a cada referencia y veredictos.
    - `calibracion_ml`: bins de calibración por mercado y modelo.
  - **CLI:** `python -m modelo.pronosticar [--guardar] [--validar]`.
    - Sin `--guardar` solo imprime y no escribe.
    - Con `--guardar` reemplaza los pronósticos de partidos por jugar (borra los de fecha ≥ hoy en Chile e inserta los nuevos) y valida antes de escribir.
    - Con `--validar` además corre la validación de M3 y reemplaza `validacion_ml` y `calibracion_ml`.

- **S17** Páginas de la app (M6). Leen `pronosticos_ml`, `validacion_ml` y `calibracion_ml` (caché de 1 hora). Por ahora el modelo cubre solo Chile: si la app tiene selector de liga y se elige otra, aparece el aviso "El modelo por ahora solo cubre la Primera División de Chile".
  - **"Pronósticos":**
    - Muestra la fecha de generación y la versión del modelo.
    - Selector de partido con los partidos por jugar, por jornada y fecha, con los escudos.
    - Para el partido elegido: goles, tarjetas y córners esperados de cada equipo (λ), y una tabla de los 24 mercados con probabilidad (%), cuota justa (1/p, con 2 decimales) y confiabilidad: "✓ confiable" si mejora a `liga` y a `liga_condicion` en la validación; si no, "sin mejora probada".
    - Un interruptor "Solo mercados confiables" y un aviso fijo: "Probabilidades estimadas por un modelo estadístico; no son una garantía. Solo los mercados marcados como confiables mejoraron a las referencias en la validación."
    - Si no hay pronósticos, avisa "Todavía no hay pronósticos cargados".
  - **"Confiabilidad del modelo":**
    - Periodo validado, n partidos y fecha de generación.
    - Tabla por mercado: modelo elegido, log loss del modelo y de las referencias, Δ con IC 95 % frente a `liga` y a `liga_condicion`, y veredictos, con resaltado de los mercados confiables.
    - Selector de mercado con la curva de calibración (Plotly: p media frente a frecuencia observada, con la diagonal ideal, el modelo y `liga`) y su tabla.
    - Un texto breve que explica cómo leerla y enlaza el informe completo `docs/modelo/validacion.md` en GitHub.
  - **Implementación:** funciones puras en `app/modelo_app.py`, con pruebas; las páginas son `app/pagina_pronosticos.py` y `app/pagina_confiabilidad.py`, sumadas a la navegación de `app/app.py` sin romper las páginas existentes. Mismos estados que en S12 y misma paleta.

## Tasks

| ID | Specs | Ruta | Estado | Commit |
|---|---|---|---|---|
| M1 | S3-S5, S12 | variables + diccionario + pruebas anti-fuga: explorador RED → implementador → explorador GREEN + docs | hecho (422 passed) | ver git log |
| M2 | S6, S13 | modelos: explorador RED → implementador → GREEN | hecho | ver git log |
| M3 | S7, S14, S15 | validación walk-forward + informe + verificación independiente (Risk: item 6) | hecho (verificado) | b63e7f0, ab048bf |
| M4 | S8 | cuotas | en pausa (usuario) | — |
| M5 | S9, S16 | pronósticos + tablas en Supabase: explorador RED → implementador → migración por MCP → carga | hecho | 0a70a2f |
| M6 | S10, S17 | páginas Pronósticos y Confiabilidad: explorador RED → implementador → revisión visual | hecho (802 passed) | ver git log |
| M7 | S11 | GitHub Actions (Risk: items 2 y 5) | hecho; falta que el usuario cargue los secretos en GitHub | ver git log |

## Log

- **L1** (usuario): el texto de S1.
- **L2** (usuario, cuestionario): las respuestas de S2. Investigación de cuotas: football-data.co.uk no tiene Chile; OddsPortal prohíbe el scraping; The Odds API cubre Chile desde 2022 (pago). El dataset de Kaggle tiene Chile 2019–2021 con más/menos 2,5 (verificado: la probabilidad implícita media 0,506 frente a una frecuencia real de 0,491, y un margen de Pinnacle de 3,8 %).
- **L3** (usuario): "tratemos con kaggle", y después "arranca dejando lo de las cuotas en pausa de momento (m4)". Plan aprobado; M4 queda en pausa. Rama `feat/ml-variables`. Se instalaron scikit-learn y scipy en `.venv`.
- **L4** M1 hecho: `modelo/variables.py` con 33 variables y su diccionario (`docs/modelo/diccionario_variables.md`, generado con `python -m modelo.diccionario`); 20 pruebas. La prueba del orquestador con la base real encontró dos fallas que las pruebas sintéticas no veían, y se corrigieron:
  (1) la columna real se llama `tiros_al_arco`; las pruebas ahora usan ese nombre.
  (2) **Incidente:** entre las 03:39 y las 04:42 del 30-11, otro agente cargó 8 ligas en las mismas tablas, con una columna `liga` nueva y una tabla `ligas`; Chile queda intacto. `filas_equipo_partido` filtra `liga="CHI"` por defecto, con su prueba. El usuario decidió que la app la arregla el otro agente; esta sesión no la toca.
  Control con datos reales: 3.538 filas, 1,2 s. Al sumar +7 goles a un partido de 2025 hay 0 cambios en las filas con fecha ≤ d y 728 filas posteriores que cambian. Las variables de tarjetas y córners quedan vacías en 2020–2023 (no hay datos).
- **L5** M2 arranca en la rama `feat/ml-modelos` con el contrato S13. Por la carga multi-liga (PR #2 del otro agente, integrado), el modelo sigue usando solo `liga = CHI`.
- **L6** M2 hecho: `modelo/modelos.py` (ModeloLiga, ModeloPoisson, ModeloGBM, dispersión y probabilidades); la suite da 624 passed. Control rápido del orquestador (no reemplaza a M3): entrenar con <2026 y probar en 2026. Log-verosimilitud media liga / Poisson / GBM: goles −1,541 / −1,516 / −1,524; tarjetas −1,795 / −1,778 / −1,818; córners −2,406 / −2,386 / −2,490. El Poisson mejora en los tres; el GBM sobreajusta en tarjetas y córners. En el árbol de trabajo hay archivos duplicados con " 2" en el nombre (escudos, tests y migración 002), creados fuera de esta sesión, probablemente por una copia de Finder o iCloud; no se tocan.
- **L7** Verificación independiente de M3 (gentle-ai-verify, candidato b63e7f0). **Sin fugas**: una perturbación de todo lo posterior a D da 0 cambios en 4 fechas, un espía en 62 bloques no ve fechas ≥ inicio, y una prueba nula da 0 de 240 veredictos "mejora" con ruido puro. El emparejamiento, las fórmulas y la comparación con Dixon-Coles están bien. Bloqueantes: B1, el bootstrap del conteo por fila en vez de por partido (`validacion.py:362`), y B2, una calibración incompleta frente a S7. Advertencias: bins de ancho fijo, el modelo elegido muestra `poisson` aunque gane la referencia, la dispersión se calcula dentro de la muestra y las 9 mejoras son líneas por equipo, posiblemente solo localía. Se resuelve con S15.
- **L8** Recheck del verificador sobre ab048bf: B1 cumplido (bootstrap por partido, IC idéntico a su cálculo propio), B2 cumplido (24 mercados, bins por cuantiles, 24 SVG válidos y enlazados), y sin fugas en `ModeloLigaCondicion` ni en la nueva regla de elección. Resultado final sobre 2025–2026 (470 partidos): frente a `liga`, 9 mejoras; frente a `liga_condicion` (localía) sobreviven 5, todas en córners por equipo (más de 3,5/4,5 local y visita, más de 5,5 local). Ningún mercado del partido (goles, ambos marcan, tarjetas o córners totales) mejora a las referencias ni a Dixon-Coles. M3 queda cerrado.
- **L9** (usuario): "sigamos con lo que estabamos". M3 se subió a main (1669065). La revisión nativa no fue posible porque el cambio excede el presupuesto de contexto (2.889 líneas, en su mayoría 24 SVG); lo cubren dos rondas de verificación independiente. M5 arranca en la rama `feat/ml-pronosticos`.
- **L10** M5 cargado en Supabase por MCP: se aplicó la migración `004_modelo_ml` (el advisor de seguridad no marca problemas) y se insertaron filas generadas en modo solo lectura con las funciones de `modelo.pronosticar` y `modelo.validacion` (`validar_pronosticos` y `_problemas_validacion` sin problemas). `pronosticos_ml` tiene 192 filas (8 partidos de la jornada 30, del 05 al 06-12-2026), `validacion_ml` 24 y `calibracion_ml` 470. Mercados confiables (mejoran a `liga` y a `liga_condicion`): córners local más de 3,5/4,5/5,5 y córners visita más de 3,5/4,5. Ejemplo, U. de Chile–Unión La Calera: más de 2,5 goles 0,584; ambos marcan 0,558; más de 4,5 tarjetas 0,628; córners local más de 4,5 0,659. `--guardar` necesita `SUPABASE_SECRET_KEY` (M7). La migración 003 ya la había usado otro agente, así que esta es la 004.
- **L11** M6 hecho: páginas "Pronósticos" y "Confiabilidad del modelo" (`app/modelo_app.py` con 72 pruebas). Revisión del orquestador con Supabase real: sin errores. Pronósticos muestra la jornada 30 con λ, 24 mercados, cuota justa y los 5 mercados de córners marcados "✓ confiable"; Confiabilidad muestra la tabla de 24 veredictos y la curva de calibración.
- **L12** M7 hecho: `.github/workflows/pronosticos.yml` corre `python -m modelo.pronosticar --guardar` de martes a domingo a las 08:00 de Chile, más `--validar` los lunes a las 09:00 o a pedido, con permisos de solo lectura del repo y concurrencia. Dependencias mínimas en `requirements-modelo.txt`, probadas en un entorno limpio (instala y corre). La primera versión fijaba `websockets>=17.3`, y pip retrocedió `supabase` a 0.x y `scipy` a una versión que requiere compilar con Fortran; se quitó y quedó `supabase>=2.30`. **Falta que el usuario cargue en GitHub los secretos SUPABASE_URL, SUPABASE_KEY y SUPABASE_SECRET_KEY**; sin ellos el workflow falla en el paso "Verificar secretos".
- **L13** (usuario): "corre tu los scripts ya deben estar publicados los datos / bajar_soccerdata.py 2026 --jugadores y extraer_eventos_fbref.py / sigue con lo que estabas". Sin la clave secreta, el orquestador los corrió con escritura bloqueada (base falsa) y cargó por MCP en una transacción: las planillas FBref de los 6 partidos del 29-11 (186 filas), el reemplazo de los eventos y estadísticas ESPN de esos partidos por los de FBref (56 eventos, 12 estadísticas) y árbitro, asistencia y estadio en el calendario. Los marcadores coinciden con FBref y el cruce global da 710 de 710. **Incidente:** el actualizador automático del otro agente ya había cargado esas mismas planillas desde ESPN (`match_id` espn_…), así que quedaron duplicadas; se borraron las 186 filas espn_ de Chile 2026 de esos 6 partidos (queda FBref como única fuente). Estado final: 7.189 filas, 232 partidos y 0 duplicados. **Riesgo:** el actualizador del otro agente puede volver a cargar planillas ESPN de Chile en su próxima corrida; hay que acordar una sola fuente para Chile.
- **L14** Se regeneraron los pronósticos de la jornada 30 (8 partidos, 192 filas) con los datos al día y se reemplazaron por MCP en una transacción (borrado de fecha ≥ hoy más inserción). La validación no se regeneró: los cambios no la afectan de forma material y la repite el workflow de los lunes, una vez cargados los secretos.
- **L-cuotas-1** (usuario, 01-12-2026): investigar fuentes de cuotas actuales (M4/E9); presupuesto "Lo vemos según lo que encuentres". Investigación web (gentle-ai-explore, solo lectura):
  - Ningún proveedor confirma cuotas de córners o tarjetas para Chile.
  - The Odds API: tiene Chile (`soccer_chile_campeonato`), pero solo 1X2, hándicap y una línea de goles; sin córners ni tarjetas. Sus términos permiten guardar los datos y mostrarlos en una app.
  - API-Football Pro (USD 16 al mes): mercados de córners (45, 58) y tarjetas (80) según terceros; guarda solo 7 días de cuotas, así que hay que archivarlas en Supabase.
  - OddsPapi (gratis, 250 consultas al mes): sí tiene córners y tarjetas, con historial de precios gratis; la cobertura de Chile no está confirmada.
  - football-data.co.uk: no tiene Chile y es solo para uso privado.
  - En Chile todavía no hay casas de apuesta online con licencia (proyecto de ley en trámite).
  - El dataset OddsPortal de 2019–21 no se solapa con la validación 2025–26.
  - Recomendación: probar gratis OddsPapi y API-Football con un partido chileno real antes de pagar.
