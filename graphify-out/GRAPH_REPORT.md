# Graph Report - .  (2026-12-01)

## Corpus Check
- 319 files · ~317,841 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 2022 nodes · 3783 edges · 156 communities (105 shown, 51 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 253 edges (avg confidence: 0.83)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Supabase Homologation Tests
- Forecast Model Tests
- App Update Tests
- Statistics Tests
- Team Statistics Module
- Model Variables & Dictionary
- Main App & Navigation
- Player Statistics Module
- Trends App Tests
- Statistics Display
- Charts & Visualizations
- Team Comparison Tests
- Player Tests
- Teams Page UI
- Club Badge System
- Team Stats Tests
- Model Pages Tests
- Image Downloader
- Forecast Model UI
- Model Calibration
- Model Validation
- Model App Tests
- Forecast Engine
- Players Page UI
- Calibration Charts
- Homologation Write Tests
- Data Updater
- Supabase Database Layer
- Model Validation Core
- Teams Catalog Tests
- FBref Event Extractor Tests
- GitHub Actions & PI Agents
- Valid Markets Filter
- Probability Models
- Walk-Forward Validation
- European Club Badges
- SoccerData Downloader
- ESPN Downloader Tests
- ESPN Source Tests
- ESPN Downloader
- FBref Event Extractor
- ESPN Cutoff Tests
- FBref Player Downloader
- Data Update Tests
- ESPN Chile Tests
- Club Badge Tests
- GBM Model
- ESPN Data Processing
- Supabase Data Loader
- Chile Base Builder
- GBM Model Tests
- Teams Catalog
- Model Training Pipeline
- Supabase Homologation
- ESPN Match Parser
- Cards Calibration Charts
- Model Probability Functions
- Team Stats Aggregation Tests
- FBref DB Tests
- Liga Baseline Model
- Module 60
- Module 61
- Module 62
- Module 63
- Module 64
- Module 65
- Module 66
- Module 67
- Module 68
- Module 69
- Module 70
- Module 71
- Module 72
- Module 73
- Module 74
- Module 75
- Module 76
- Module 77
- Module 78
- Module 79
- Module 80
- Module 81
- Module 82
- Module 83
- Module 84
- Module 85
- Module 86
- Module 87
- Module 88
- Module 89
- Module 90
- Module 91
- Module 92
- Module 93
- Module 94
- Module 95
- Module 96
- Module 97
- Module 98
- Module 99
- Module 100
- Module 101
- Module 102
- Module 103
- Module 104
- Module 105
- Module 106
- Module 107
- Module 108
- Module 109
- Module 110
- Module 111
- Module 112
- Module 113
- Module 114
- Module 115
- Module 116
- Module 117
- Module 118
- Module 119
- Module 120
- Module 121
- Module 122
- Module 123
- Module 124
- Module 125
- Module 126
- Module 127
- Module 128
- Module 129
- Module 130
- Module 131
- Module 132
- Module 133
- Module 134
- Module 135
- Module 136
- Module 137
- Module 138
- Module 139
- Module 140
- Module 141
- Module 142
- Module 143
- Module 144
- Module 145
- Module 146
- Module 147
- Module 148
- Module 149
- Module 150
- Module 151
- Module 152
- Module 153
- Module 154
- Module 155

## God Nodes (most connected - your core abstractions)
1. `informe()` - 32 edges
2. `filas_equipo_partido()` - 25 edges
3. `_app()` - 25 edges
4. `_app()` - 23 edges
5. `resumen_mercados()` - 22 edges
6. `construir_variables()` - 21 edges
7. `_app()` - 21 edges
8. `_equivalencias()` - 21 edges
9. `_base()` - 20 edges
10. `_BaseFalsa` - 20 edges

## Surprising Connections (you probably didn't know these)
- `escribir_chile()` --indirect_call--> `db()`  [INFERRED]
  bajar_espn.py → tests/test_extraer_eventos_fbref.py
- `_Cliente` --uses--> `ModeloPoisson`  [INFERRED]
  tests/test_modelo_pronosticar.py → modelo/modelos.py
- `_Consulta` --uses--> `ModeloPoisson`  [INFERRED]
  tests/test_modelo_pronosticar.py → modelo/modelos.py
- `_Espia` --uses--> `ModeloPoisson`  [INFERRED]
  tests/test_modelo_pronosticar.py → modelo/modelos.py
- `_Registro` --uses--> `ModeloPoisson`  [INFERRED]
  tests/test_modelo_pronosticar.py → modelo/modelos.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **PI Agent Team (Explorador + Implementador)** — _pi_agents_explorador_explorador, _pi_agents_implementador_implementador [EXTRACTED 1.00]
- **ODD Feature Task Set** — odd_tasks_app_estadisticas_appestadisticas, odd_tasks_fuente_espn_fuenteespn, odd_tasks_homologacion_equipos_homologacionequipos, odd_tasks_modelo_ml_modeloml [INFERRED 0.95]
- **Tendencias Liga Design Bocetos (Alternatives)** — design_tendencias_liga_01_panel_analitico_panelanalitico, design_tendencias_liga_02_informe_guiado_informeguiado, design_tendencias_liga_03_por_mercado_pormercadotendencias [EXTRACTED 1.00]
- **Equipos Design Bocetos (Alternatives)** — design_equipos_01_por_mercado_pormercadoequipos, design_equipos_02_ficha_equipo_fichaequipo, design_equipos_03_tablero_comparativo_tablerocomparativo [EXTRACTED 1.00]
- **FBref Match HTML Test Fixtures** — tests_fixtures_fbref_match_f0a1c001_matchf0a1c001, tests_fixtures_fbref_match_f0a1c002_matchf0a1c002, tests_fixtures_fbref_match_f0a1c003_matchf0a1c003 [INFERRED 0.95]
- **ML Model Documentation Set** — docs_modelo_diccionario_variables_diccionariovariables, docs_modelo_validacion_validacionmodelo [EXTRACTED 1.00]
- **Python Dependency Files** — requirements_requirements, requirements_modelo_requirementsmodelo, app_requirements_apprequirements [INFERRED 0.85]

## Communities (156 total, 51 thin omitted)

### Community 0 - "Supabase Homologation Tests"
Cohesion: 0.05
Nodes (70): _Cliente, _Consulta, _datos_iniciales(), db_real(), Ent, _equivalencias(), _esperadas_lineas(), _FechaFija (+62 more)

### Community 1 - "Forecast Model Tests"
Cohesion: 0.06
Nodes (58): _cal(), _Cliente, _col(), _Consulta, _datos_historicos(), _dispersion_esperada(), _ejecutar(), _escenario() (+50 more)

### Community 2 - "App Update Tests"
Cohesion: 0.07
Nodes (55): _app(), E13: botón «Actualizar datos» de la barra lateral (app/app.py), sin red., test_con_clave_corre_desde_la_app(), test_muestra_ultima_actualizacion_en_hora_de_chile(), test_respeta_la_espera_entre_corridas(), test_sin_clave_secreta_no_escribe(), _app(), _columna_pj() (+47 more)

### Community 3 - "Statistics Tests"
Cohesion: 0.05
Nodes (35): cal(), ewm_ref(), jornadas_df(), partido(), E2a / S10 y S4 de odd/tasks/app-estadisticas.md: cálculos puros de app/estadisti, Referencia explícita de ewm(halflife, adjust=True) hacia atrás., S4: cambiar una jornada posterior no altera la forma de las anteriores., Valores de 2026 sin ADJ. datos-reales.json (over25 54.4, btts 53.4) se calculó (+27 more)

### Community 4 - "Team Statistics Module"
Cohesion: 0.07
Nodes (55): arbitros(), _cociente(), _columnas_eficacia(), correlacion_faltas_tarjetas(), _dif(), eficacia(), eficacia_liga(), eventos_de() (+47 more)

### Community 5 - "Model Variables & Dictionary"
Cohesion: 0.09
Nodes (49): a_markdown(), Genera el diccionario de variables legible (``docs/modelo/diccionario_variables., Diccionario de variables y exclusiones en Markdown (español)., construir_variables(), _ewm_encogido(), filas_equipo_partido(), DataFrame, Variables del modelo (M1, specs S3-S5): una fila por equipo y partido, solo con (+41 more)

### Community 6 - "Main App & Navigation"
Cohesion: 0.07
Nodes (52): _cambio_de_liga(), _hora_chile(), Punto de entrada de la app (E10, S21): navegación entre Tendencias, Equipos, Jug, Al cambiar de liga se reinician los filtros de las páginas (temporadas, jornadas, Última actualización y botón que trae de ESPN los partidos nuevos de todas las l, seccion_actualizar(), cargar(), cargar_calendario() (+44 more)

### Community 7 - "Player Statistics Module"
Cohesion: 0.06
Nodes (46): _canonico(), dependencia_goleadora(), equipos_disponibles(), ficha_jugador(), filtrar_condicion(), minutos_tarjetas_jugador(), _partidos_con_tarjeta(), preparar_jugadores() (+38 more)

### Community 8 - "Trends App Tests"
Cohesion: 0.10
Nodes (49): _app(), _contiene(), _datos(), _esperado_pct(), _eventos(), fake_db(), _heatmap(), _mapa_esperado() (+41 more)

### Community 9 - "Statistics Display"
Cohesion: 0.07
Nodes (45): delta(), distribucion_goles(), filtrar(), fmt_num(), forma_equipo(), goles_eventos(), goles_por_partido(), historico() (+37 more)

### Community 10 - "Charts & Visualizations"
Cohesion: 0.10
Nodes (45): arbitros_barras(), _base(), calibracion_curva(), _con_escudos(), dependencia_barras(), distribucion_goles(), eficacia_dispersion(), evolucion_temporada() (+37 more)

### Community 11 - "Team Comparison Tests"
Cohesion: 0.06
Nodes (26): _cal(), df_forma(), df_localia(), _e(), _esperado(), _ev(), eventos_2026(), _iso() (+18 more)

### Community 12 - "Player Tests"
Cohesion: 0.08
Nodes (31): _contiene(), _control(), _e(), eventos(), fake_db(), _fila(), _j(), _jugadores_de() (+23 more)

### Community 13 - "Teams Page UI"
Cohesion: 0.12
Nodes (42): cargar_filas(), _celda(), columnas_tablero(), delta_ficha(), encabezado(), ficha_equipo(), filtros(), indicadores() (+34 more)

### Community 14 - "Club Badge System"
Cohesion: 0.11
Nodes (37): _clave(), data_uri(), nombre_archivo(), Path, Escudos de los equipos (S15): ``<repo>/escudos/<equipo>.png``. Módulo puro, sin, U. de Chile' -> 'u_de_chile.png'., Ruta del escudo, o ``None`` si el archivo no existe., Escudo como data URI PNG, o ``None`` si no hay archivo. (+29 more)

### Community 16 - "Model Pages Tests"
Cohesion: 0.14
Nodes (36): _app(), _calibracion(), _contiene(), _dataframes(), _df_de(), fake_db(), _pronosticos(), RED de las páginas del modelo (M6, spec S17): ``app/pagina_pronosticos.py`` y `` (+28 more)

### Community 17 - "Image Downloader"
Cohesion: 0.12
Nodes (25): archivo(), buscar_foto(), clave(), elegir_equipos(), escribir_indice(), espn_convocados(), espn_equipos(), espn_logo() (+17 more)

### Community 18 - "Forecast Model UI"
Cohesion: 0.09
Nodes (29): _coma(), _delta(), es_confiable(), etiqueta_mercado(), _fmt(), hora_chile(), objetivo_de(), partidos_disponibles() (+21 more)

### Community 19 - "Model Calibration"
Cohesion: 0.09
Nodes (32): ModeloLigaCondicion, Referencia más exigente: promedio de entrenamiento del objetivo por condición., bootstrap_diferencia_por_partido(), calibracion_cuantiles(), curva_svg(), _obs(), Series, 0/1 observado; NaN cuando falta el conteo. (+24 more)

### Community 20 - "Model Validation"
Cohesion: 0.11
Nodes (32): bootstrap_diferencia(), calibracion(), Tabla por deciles de p: ``p_media``, ``frecuencia`` observada y ``n`` (suma = le, Bootstrap por observación de la diferencia media ``a - b`` (con a = referencia)., mejora significativa" si el IC excluye 0 por arriba, "peor" por abajo; si no, si, veredicto(), _ic(), _mercados() (+24 more)

### Community 21 - "Model App Tests"
Cohesion: 0.13
Nodes (25): ma(), _pron_partido(), RED de ``app/modelo_app.py`` (M6, spec S17; apoya S16 y S10).  Funciones puras,, El módulo bajo prueba; si no existe, cada prueba falla con ImportError (RED)., test_confiable_exige_mejorar_a_liga_y_a_liga_condicion(), test_cuota_justa_es_uno_sobre_p_redondeada_a_dos(), test_cuota_justa_none_cuando_la_probabilidad_es_cero(), test_mercado_sin_validacion_no_es_confiable() (+17 more)

### Community 22 - "Forecast Engine"
Cohesion: 0.12
Nodes (28): _filas_bd(), _filas_futuras(), hoy_chile(), _imprimir(), main(), partidos_por_jugar(), _problemas_validacion(), pronosticar() (+20 more)

### Community 23 - "Players Page UI"
Cohesion: 0.14
Nodes (23): con_escudo(), dependencia(), _error(), ficha(), filtros(), _fmt(), main(), Página Jugadores (E11, S19, S25): rankings, tarjetas, ficha del jugador y depend (+15 more)

### Community 24 - "Calibration Charts"
Cohesion: 0.18
Nodes (27): Calibration Charts Directory (docs/modelo/calibracion), Market Family: Corners (total and away lines), Market Family: Home Goals lines, Calibration Chart: ambos_marcan (Both Teams Score), Calibration Chart: corners_local_mas_3.5 (Home Corners > 3.5), Calibration Chart: corners_local_mas_4.5 (Home Corners > 4.5), Calibration Chart: corners_local_mas_5.5 (Home Corners > 5.5), Calibration Chart: corners_mas_10.5 (Total Corners > 10.5) (+19 more)

### Community 25 - "Homologation Write Tests"
Cohesion: 0.12
Nodes (23): bajar(), base_tmp(), _calendario_fbref(), cargar(), _escrituras(), _limpiar_modulos_propios(), S5 de odd/tasks/homologacion-equipos.md (T2): homologar al escribir, sin red ni, Copia mínima de la carpeta Modelo XG con fixtures; apunta cargar_supabase a ella (+15 more)

### Community 26 - "Data Updater"
Cohesion: 0.13
Nodes (25): actualizar_chile(), actualizar_liga(), actualizar_todo(), _clave_nombre(), _desde(), escribir_liga(), _id_espn(), nombre_conocido() (+17 more)

### Community 27 - "Supabase Database Layer"
Cohesion: 0.14
Nodes (25): actualizar(), borrar(), _clave_secreta(), cliente(), cliente_escritura(), configurado(), _credenciales(), insertar() (+17 more)

### Community 28 - "Model Validation Core"
Cohesion: 0.12
Nodes (24): brier(), _f(), _ic(), informe(), log_loss(), log_verosimilitud(), _lv_por_fila(), main() (+16 more)

### Community 29 - "Teams Catalog Tests"
Cohesion: 0.10
Nodes (8): leer_semilla(), S3 y S4 de odd/tasks/homologacion-equipos.md (T1)., test_cargar_csv_devuelve_dict_de_la_semilla(), test_semilla_contiene_todas_las_claves_de_armar(), test_semilla_contiene_todas_las_claves_de_completar(), test_semilla_incluye_deportes_concepcion(), test_semilla_solo_mapea_a_canonicos(), test_semilla_tiene_autoreferencia_para_cada_canonico()

### Community 30 - "FBref Event Extractor Tests"
Cohesion: 0.13
Nodes (17): _html(), _partido(), S16 de odd/tasks/app-estadisticas.md (E4): extracción de eventos y estadísticas, Antes del 15 de marzo de 2021 la temporada cuenta como 2020 (armar_base_chile.te, _stat(), test_construir_tablas_cuenta_filas_esperadas(), test_construir_tablas_equipo_sin_equivalencia_aborta_con_mensaje_exacto(), test_construir_tablas_homologa_temporada_y_excluye_inconsistentes() (+9 more)

### Community 31 - "GitHub Actions & PI Agents"
Cohesion: 0.15
Nodes (24): Pronósticos GitHub Actions Workflow, Explorador Agent (Haiku 5.5), Implementador Agent (Sonnet 5.5), App Statistics README, App Python Dependencies, Project Changelog, Equipos Design Boceto 01 Por Mercado, Equipos Design Boceto 02 Ficha Equipo (+16 more)

### Community 32 - "Valid Markets Filter"
Cohesion: 0.18
Nodes (23): _mercados_de(), _mercados_validos(), _modelos_de(), probabilidades_mercados(), DataFrame, Una fila por partido (local + visita) con ``obs_<mercado>`` y ``p_<modelo>_<merc, Devuelve ``(preds, mercados, pred_plano)`` desde un frame o un dict objetivo ->, Máscara de partidos con observado y todas las probabilidades, y el observado vál (+15 more)

### Community 33 - "Probability Models"
Cohesion: 0.15
Nodes (20): prob_mas_de(), prob_total_mas_de(), P(X > linea) para un equipo: Poisson(λ) o binomial negativa (n = 1/a, p = n/(n+λ, P(X_a + X_b > linea) con conteos independientes.      Sin dispersión, Poisson(λa, _nb_sf(), Pruebas RED de ``modelo/modelos.py`` (M2, spec S6 y contrato S13).  Contrato que, Referencia: P(X > linea) con media lam y varianza lam + dispersion*lam**2., test_prob_mas_de_binomial_negativa_media_y_varianza_de_la_spec() (+12 more)

### Community 34 - "Walk-Forward Validation"
Cohesion: 0.12
Nodes (16): Predice cada equipo-partido de ``temporadas`` entrenando solo con fechas anterio, walk_forward(), _correr_espia(), EspiaFecha, MediaEntrenamiento, _partidos_sinteticos(), Modelo que predice la media de los objetivos de entrenamiento (sensible a cualqu, Cambiar objetivos desde la fecha D en adelante no cambia predicciones de fechas (+8 more)

### Community 35 - "European Club Badges"
Cohesion: 0.10
Nodes (20): Lazio Badge, Le Havre AC Badge, Le Mans Badge, Lecce Badge, Leeds United Badge, Leganés Badge, Leicester City Badge, Lens Badge (+12 more)

### Community 36 - "SoccerData Downloader"
Cohesion: 0.14
Nodes (14): aplanar(), calendario_formato_fbref(), FBrefChile, guardar_partidos(), jugadores(), main(), DataFrame, Baja de FBref, con la biblioteca soccerdata, los datos de la liga chilena. SOLO (+6 more)

### Community 37 - "ESPN Downloader Tests"
Cohesion: 0.14
Nodes (10): arg_final(), _cargar(), eng(), _p(), E12: lectura de partidos de ESPN (bajar_espn.py) sin red, con respuestas reales, S5: Chile ya no está bloqueado; el recorte deja solo fecha >= FECHA_CORTE_CHI (p, test_chile_solo_se_escribe_desde_el_corte(), test_jornadas_por_torneo() (+2 more)

### Community 38 - "ESPN Source Tests"
Cohesion: 0.16
Nodes (18): _cal(), _df(), _ev(), _jug(), _partido(), RED de F1 de odd/tasks/fuente-espn.md (S3-S6): ESPN como fuente de Chile desde F, Estado inicial de la base: FBref (hex) para A, E y P25; ESPN para D., S3: FECHA_CORTE_CHI = 2026-11-29 en un solo lugar; actualizar y bajar_espn usan (+10 more)

### Community 39 - "ESPN Downloader"
Cohesion: 0.16
Nodes (17): bajar_escudos(), _cacheado(), calendario_fechas(), eventos_temporada(), fecha_evento(), _fecha_local(), fecha_sonda(), _get() (+9 more)

### Community 40 - "FBref Event Extractor"
Cohesion: 0.19
Nodes (17): construir_tablas(), _df(), _entero(), es_consistente(), _eventos(), leer_partido(), main(), parse_minuto() (+9 more)

### Community 41 - "ESPN Cutoff Tests"
Cohesion: 0.18
Nodes (9): _antes_del_corte(), _BaseFalsa, _filas(), _norm(), Base en memoria con la interfaz de supabase/db_supabase.py. Aplica cada escritur, S3/S5: partidos, calendario, eventos y estadísticas de Chile con fecha < corte q, test_actualizar_chile_no_toca_filas_anteriores_al_corte(), db_falsa() (+1 more)

### Community 42 - "FBref Player Downloader"
Cohesion: 0.22
Nodes (8): Bajador, leer_calendario(), leer_partido(), main(), Baja de FBref los minutos, goles y asistencias de cada jugador en cada partido d, FBref esconde varias tablas dentro de comentarios HTML: se destapan antes de lee, sopa(), texto()

### Community 43 - "Data Update Tests"
Cohesion: 0.14
Nodes (6): BaseFalsa, eng(), _fix(), E13: actualización incremental (actualizar.py) sin red: planes puros y orquestac, test_actualizar_todo_registra_y_sigue_si_una_liga_falla(), test_puede_correr()

### Community 44 - "ESPN Chile Tests"
Cohesion: 0.18
Nodes (16): _chi_escrito(), _evento_chi(), _eventos_chi_nombres_espn(), _mock_espn(), Módulo ``db_supabase`` falso para sys.modules (lo importan bajar_espn y actualiz, S5: la carga histórica de una temporada anterior al corte no escribe ninguna fil, Partido post-corte con los nombres de ESPN («Universidad de Chile», «Everton CD», Escrituras que tocan Chile (todas, salvo lecturas): cualquier cosa que no sea so (+8 more)

### Community 45 - "Club Badge Tests"
Cohesion: 0.15
Nodes (6): bajar(), _cargar(), _equipos_canonicos(), escudos(), E2c / S15 de odd/tasks/app-estadisticas.md: app/escudos.py.  RED: el módulo aún, test_nombre_archivo_coincide_con_bajar_imagenes_para_todo_el_catalogo()

### Community 46 - "GBM Model"
Cohesion: 0.25
Nodes (8): _matriz(), ModeloPoisson, DataFrame, ndarray, Regresión de Poisson con regularización L2 sobre variables estandarizadas., Columnas del diccionario como matriz float (las que falten quedan en NaN)., _y_valido(), test_modelo_poisson_ajustar_devuelve_self()

### Community 47 - "ESPN Data Processing"
Cohesion: 0.20
Nodes (14): alinear_columnas(), borrar_desde_corte(), catalogo(), escribir(), escribir_chile(), logos(), main(), DataFrame (+6 more)

### Community 48 - "Supabase Data Loader"
Cohesion: 0.32
Nodes (12): calendario_fbref(), homologar_jugadores(), leer_jugadores(), main(), DataFrame, Path, Carga inicial (o recarga completa) de todos los CSV del proyecto a Supabase.  Se, Calendario con columnas de FBref (Wk, Date, Home, Score...) -> filas de fbref_ca (+4 more)

### Community 49 - "Chile Base Builder"
Cohesion: 0.26
Nodes (10): main(), Arma la base de resultados de la Primera División de Chile desde 2020.  Fuente:, temporada(), leer(), leer_fbref(), main(), normalizar_partidos(), Agrega a la base chilena los partidos de un CSV exportado de FootyStats o FBref. (+2 more)

### Community 50 - "GBM Model Tests"
Cohesion: 0.20
Nodes (12): ModeloGBM, Gradient boosting con pérdida Poisson, poco profundo y con semilla fija., _con_nans(), _frame_sintetico(), Frame con todas las variables de DICCIONARIO. y ~ Poisson(exp(0.3 + 0.5*gf_ewm)), test_modelo_acepta_los_tres_objetivos(), test_modelo_ajustar_descarta_filas_con_objetivo_nan(), test_modelo_aprende_la_senal_de_gf_ewm() (+4 more)

### Community 51 - "Teams Catalog"
Cohesion: 0.24
Nodes (10): cargar_equivalencias(), _clave(), EquipoSinEquivalencia, homologar(), normalizar(), Exception, Único lugar que normaliza nombres de equipos contra el catálogo `equivalencia_eq, {nombre_fuente: nombre canónico}; origen "base" (Supabase) o "csv" (semilla). (+2 more)

### Community 52 - "Model Training Pipeline"
Cohesion: 0.22
Nodes (7): filas_entrenables(), Filas con ``X[objetivo]`` no NaN y ``sin_historial == 0`` (no modifica la entrad, _validar_objetivo(), DataFrame, test_filas_entrenables_filtra_objetivo_nan_y_sin_historial(), test_filas_entrenables_no_modifica_la_entrada(), test_filas_entrenables_usa_la_columna_del_objetivo()

### Community 53 - "Supabase Homologation"
Cohesion: 0.33
Nodes (10): colisiones(), _columnas(), _filtro_liga(), _leer_tablas(), main(), _no_existe(), planificar(), Migración: deja todos los nombres de equipo de Supabase en su nombre canónico. (+2 more)

### Community 54 - "ESPN Match Parser"
Cohesion: 0.22
Nodes (10): codigo_temporada(), leer_partido(), minutos_jugador(), parse_minuto(), 45'+3'" -> (45, 3); "105'" -> (90, 15) (alargue como 90+n); "" -> (None, 0)., Torneo (Apertura/Clausura en Argentina) y fase, desde el código de temporada de, Año, o año*10 + torneo cuando la liga juega dos torneos (Argentina: 20251 = 2025, Todas las filas de un partido. Sin resumen (partido por jugar) solo trae la del (+2 more)

### Community 55 - "Cards Calibration Charts"
Cohesion: 0.49
Nodes (10): Yellow cards betting markets calibration, Calibration chart: home team yellow cards > 2.5, Calibration chart: total yellow cards > 3.5, Calibration chart: total yellow cards > 4.5 (liga model only, no Poisson comparison), Calibration chart: total yellow cards > 5.5, Calibration chart: away team yellow cards > 1.5, Calibration chart: away team yellow cards > 2.5 (liga_condicion chosen), Liga baseline model for yellow cards (comparison/grey line in calibration charts) (+2 more)

### Community 56 - "Model Probability Functions"
Cohesion: 0.22
Nodes (9): prob_ambos_marcan(), Modelos de conteo y probabilidades de mercado (M2, specs S6 y S13).  Funciones p, P(X > linea) para media ``lam`` y dispersión ``dispersion`` (vectorizado)., (1 - P(0 | λa))·(1 - P(0 | λb)); P(0|λ) = e^-λ (Poisson) o p^n (bin. negativa)., _salida(), _sf(), test_prob_ambos_marcan_binomial_negativa_es_producto_de_p_cero(), test_prob_ambos_marcan_en_rango_y_cero_si_un_lambda_es_cero() (+1 more)

### Community 57 - "Team Stats Aggregation Tests"
Cohesion: 0.33
Nodes (9): _fila_t(), _tablero(), test_promedio_equipos_media_simple(), test_tablero_columnas_y_orden_por_corners_a_favor(), test_tablero_condicion_local_usa_solo_partidos_de_local(), test_tablero_condicion_visita_usa_solo_partidos_de_visita(), test_tablero_fila_alfa_a_mano(), test_tablero_fila_beta_a_mano() (+1 more)

### Community 58 - "FBref DB Tests"
Cohesion: 0.25
Nodes (4): main(), db(), _DbFalsa, Módulo db_supabase falso: registra cada escritura; el catálogo sale de la semill

### Community 59 - "Liga Baseline Model"
Cohesion: 0.29
Nodes (6): ModeloLiga, Referencia: λ = promedio de la liga anterior al partido para el objetivo., _frame_liga(), test_modelo_liga_ajustar_es_no_op_y_devuelve_self(), test_modelo_liga_objetivo_desconocido_da_value_error(), test_modelo_liga_predice_la_columna_de_liga_del_objetivo()

### Community 60 - "Module 60"
Cohesion: 0.36
Nodes (8): _calendario(), _ev(), _eventos(), filas(), _partidos(), _st(), _stats(), test_no_muta_insumos()

### Community 61 - "Module 61"
Cohesion: 0.25
Nodes (8): _rank(), test_eficacia_a_favor(), test_eficacia_en_contra(), test_faltas_equipos(), test_ranking_mercado_corners_partido(), test_ranking_mercado_corners_partido_linea_10_5(), test_ranking_mercado_corners_propios(), test_ranking_mercado_tarjetas()

### Community 62 - "Module 62"
Cohesion: 0.25
Nodes (7): _FBrefFalso, Reemplazo de FBrefChile: si se llega a pedir algo a FBref, la prueba falla., S5: sin modo de consulta, termina con código 1, mensaje exacto y cero escrituras, S5: el modo de consulta (--probar) sigue leyendo el calendario y no escribe., _registrar_escrituras_bajar_soccerdata(), test_bajar_soccerdata_probar_sigue_funcionando_sin_escribir(), test_bajar_soccerdata_sin_probar_sale_con_1_y_no_escribe()

### Community 63 - "Module 63"
Cohesion: 1.00
Nodes (7): Racing Santander, Rayo Vallecano, Real Betis, Real Madrid, Real Oviedo, Real Sociedad, Real Valladolid

### Community 64 - "Module 64"
Cohesion: 0.29
Nodes (5): eq(), fake_db(), Fixtures compartidas. Sin red ni Supabase: la base se inyecta como módulo falso., Módulo db_supabase falso; registra las llamadas a leer()., Módulo equipos.py (se importa aquí para que su ausencia falle en cada prueba).

### Community 65 - "Module 65"
Cohesion: 0.29
Nodes (7): _fila(), test_cruce_por_clave_y_no_por_fecha(), test_fila_local_de_alfa_en_m1(), test_fila_visita_de_beta_en_m1(), test_goles_salen_del_marcador_no_de_eventos(), test_jornada_y_arbitro_desde_calendario(), test_tarjetas_cero_cuando_no_hay_eventos()

### Community 66 - "Module 66"
Cohesion: 0.29
Nodes (7): _hist(), _linea(), test_ficha_lineas_historico_de_la_liga(), test_ficha_lineas_valores_de_beta_sin_historico(), test_ficha_valores_beta_sin_historico(), test_ficha_valores_con_historico(), _valor()

### Community 67 - "Module 67"
Cohesion: 0.29
Nodes (7): S4: en cada tabla de detalle, todas las filas de un partido tienen el mismo tipo, S4: en cada tabla de detalle de Chile 2026, cada partido tiene un único tipo de, S3 excepción / S5: jugadores_partido de Chile 2026 viene entero de ESPN (también, test_actualizar_chile_una_sola_fuente_por_partido(), test_bajar_espn_chile_2026_planillas_son_de_espn_en_toda_la_temporada(), _tipo(), _una_sola_fuente()

### Community 68 - "Module 68"
Cohesion: 0.33
Nodes (6): alinear_jugadores(), _homologar_partido(), plan_chile(), Pone los nombres del catálogo en todas las filas del partido; None si algún equi, Pone en eventos y planillas del partido los nombres de jugador que ya usa la bas, Partidos de Chile con fecha >= corte que faltan (completos) y planillas que falt

### Community 69 - "Module 69"
Cohesion: 0.33
Nodes (6): construir_tablas(), es_consistente(), jornadas(), Los goles de los eventos de cada equipo coinciden con el marcador., Jornada aproximada por partido (id -> n) en la fase regular de cada torneo (ver, DataFrames por tabla, sin los partidos inconsistentes (que se devuelven aparte).

### Community 70 - "Module 70"
Cohesion: 0.33
Nodes (6): homologar_partido(), homologar_partidos(), procesar(), Pone los nombres del catálogo en todas las filas del partido; None si algún equi, Chile: nombres canónicos del catálogo en todas las filas (local, visita, equipo), resumenes()

### Community 71 - "Module 71"
Cohesion: 0.40
Nodes (6): Chapecoense Badge, Sport Club Corinthians Paulista Badge, Coritiba FC Badge, Criciúma EC Badge, Cruzeiro EC Badge, Cuiabá EC Badge

### Community 72 - "Module 72"
Cohesion: 0.40
Nodes (6): Cobresal Badge, Colo-Colo Badge, Coquimbo Unido Badge, Deportes Concepción Badge, Deportes La Serena Badge, Deportes Limache Badge

### Community 73 - "Module 73"
Cohesion: 0.33
Nodes (6): estimar_dispersion(), Dispersión por momentos: max(0, Σ((y-λ)² - y) / Σ λ²).      Sale de Var(y) = λ +, test_estimar_dispersion_nb_recupera_alpha_con_20_por_ciento(), test_estimar_dispersion_nunca_negativa_con_datos_constantes(), test_estimar_dispersion_nunca_negativa_con_subdispersion(), test_estimar_dispersion_poisson_da_cerca_de_cero()

### Community 74 - "Module 74"
Cohesion: 0.33
Nodes (6): _tab_orden(), test_ordenar_tablero_ascendente_con_nulos_al_final(), test_ordenar_tablero_columna_desconocida(), test_ordenar_tablero_descendente_con_nulos_al_final_y_empate_por_equipo(), test_ordenar_tablero_no_muta_la_entrada(), test_ordenar_tablero_por_defecto_es_descendente()

### Community 75 - "Module 75"
Cohesion: 0.40
Nodes (6): _claves_post(), _ids_post(), S3/S4: Y (2026-11-29, borde) y N (2026-12-05) se suben con match_id espn_; D ya, S3/S5: partidos, calendario, eventos y estadísticas: lo anterior al corte queda, test_actualizar_chile_sube_solo_espn_desde_el_corte(), test_bajar_espn_chile_2026_partidos_y_detalle_solo_desde_el_corte()

### Community 76 - "Module 76"
Cohesion: 0.33
Nodes (6): _db_extraer(), db_supabase falso para extraer_eventos_fbref: registra escrituras; el catálogo s, S5: sin --simular, código 1, mensaje exacto y cero escrituras (con o sin credenc, S5: --simular sigue leyendo, validando y mostrando conteos; no escribe., test_extraer_fbref_simular_sigue_funcionando_sin_escribir(), test_extraer_fbref_sin_simular_sale_con_1_y_no_escribe()

### Community 77 - "Module 77"
Cohesion: 0.60
Nodes (5): Montpellier Hérault Sport Club Badge, FC Nantes Badge, OGC Nice Badge, Paris FC Badge, Paris Saint-Germain Badge

### Community 78 - "Module 78"
Cohesion: 1.00
Nodes (5): River Plate, Rosario Central, San Lorenzo, San Martin de San Juan, Sarmiento Junin

### Community 79 - "Module 79"
Cohesion: 1.00
Nodes (5): SC Paderborn 07 Badge, Schalke 04 Badge, St. Pauli Badge, SV Elversberg Badge, TSG Hoffenheim Badge

### Community 80 - "Module 80"
Cohesion: 1.00
Nodes (5): Stade de Reims Badge, Stade Rennais Badge, Strasbourg Badge, Toulouse Badge, Troyes Badge

### Community 81 - "Module 81"
Cohesion: 0.40
Nodes (5): _kpi(), test_ficha_kpis_gama_tarjetas_bajo_la_liga(), test_ficha_kpis_liga_cero_da_dif_pct_nulo(), test_ficha_kpis_orden_y_valores_de_alfa(), test_ficha_kpis_respeta_la_condicion()

### Community 82 - "Module 82"
Cohesion: 0.40
Nodes (5): _ev(), Eventos como tuplas comparables, sin depender del orden de la página., En FBref el evento viene en el lado (a/b) del equipo que suma; el logo muestra a, test_leer_partido_eventos_sin_sustituciones_y_con_minuto_extra(), test_leer_partido_gol_en_contra_lo_suma_el_equipo_beneficiado()

### Community 83 - "Module 83"
Cohesion: 0.40
Nodes (5): corrida_actualizar(), corrida_bajar_chile(), _eventos_chi(), actualizar_todo solo para CHI, con la base de _tablas_base() y los eventos de _e, bajar_espn.main CHI 2026 (carga histórica) contra la misma base.

### Community 84 - "Module 84"
Cohesion: 1.00
Nodes (4): Club Atlético Banfield, Barracas Central, Club Atlético Belgrano de Córdoba, Club Atlético Boca Juniors

### Community 85 - "Module 85"
Cohesion: 1.00
Nodes (4): Bayer 04 Leverkusen, FC Bayern München, Borussia Dortmund, Borussia Mönchengladbach

### Community 86 - "Module 86"
Cohesion: 0.83
Nodes (4): Deportivo Riestra Badge, Estudiantes de La Plata Badge, Estudiantes de Rio Cuarto Badge, Gimnasia La Plata Badge

### Community 87 - "Module 87"
Cohesion: 1.00
Nodes (4): Empoli Badge, Fiorentina Badge, Frosinone Badge, Genoa Badge

### Community 88 - "Module 88"
Cohesion: 0.83
Nodes (4): Club Atlético Huracán Badge, Club Atlético Independiente Badge, Instituto Atlético Central Córdoba Badge, Club Atlético Lanús Badge

### Community 89 - "Module 89"
Cohesion: 0.83
Nodes (4): AC Monza Badge, SSC Napoli Badge, Parma FC Badge, Pisa Sporting Club Badge

### Community 90 - "Module 90"
Cohesion: 1.00
Nodes (4): Red Bull Bragantino, Remo, Santos, Sao Paulo

### Community 91 - "Module 91"
Cohesion: 0.50
Nodes (4): VfB Stuttgart Badge, VfL Bochum Badge, VfL Wolfsburg Badge, Werder Bremen Badge

### Community 92 - "Module 92"
Cohesion: 1.00
Nodes (3): Esporte Clube Bahia, Botafogo de Futebol e Regatas, Ceará Sporting Club

### Community 93 - "Module 93"
Cohesion: 1.00
Nodes (3): Brentford FC, Brighton & Hove Albion FC, Burnley FC

### Community 94 - "Module 94"
Cohesion: 1.00
Nodes (3): Central Córdoba (Santiago del Estero) Badge, Defensa y Justicia Badge, Deportivo Badge

### Community 95 - "Module 95"
Cohesion: 1.00
Nodes (3): Chelsea FC Badge, Coventry City Badge, Crystal Palace FC Badge

### Community 96 - "Module 96"
Cohesion: 1.00
Nodes (3): Eintracht Frankfurt Badge, FC Augsburg Badge, FC Cologne Badge

### Community 97 - "Module 97"
Cohesion: 1.00
Nodes (3): Elche Badge, Espanyol Badge, Getafe Badge

### Community 98 - "Module 98"
Cohesion: 0.67
Nodes (3): Everton Badge, Everton FC Badge, Fulham Badge

### Community 99 - "Module 99"
Cohesion: 1.00
Nodes (3): Flamengo Badge, Fluminense Badge, Fortaleza Badge

### Community 100 - "Module 100"
Cohesion: 1.00
Nodes (3): Gimnasia y Esgrima Mendoza Badge, Godoy Cruz Antonio Tomba Badge, Independiente Rivadavia Badge

### Community 101 - "Module 101"
Cohesion: 1.00
Nodes (3): Grêmio FBPA Badge, Sport Club Internacional Badge, Esporte Clube Juventude Badge

### Community 102 - "Module 102"
Cohesion: 1.00
Nodes (3): Hellas Verona FC Badge, FC Internazionale Milano Badge, Juventus FC Badge

### Community 103 - "Module 103"
Cohesion: 1.00
Nodes (3): Newell's Old Boys Badge, Club Atlético Platense Badge, Racing Club Badge

### Community 104 - "Module 104"
Cohesion: 1.00
Nodes (3): Ñublense Badge, O'Higgins FC Badge, Club Deportivo Palestino Badge

### Community 105 - "Module 105"
Cohesion: 1.00
Nodes (3): Southampton Badge, Sunderland Badge, Tottenham Hotspur Badge

## Knowledge Gaps
- **73 isolated node(s):** `App Python Dependencies`, `FBref Test Fixture match_f0a1c001`, `FBref Test Fixture match_f0a1c002`, `FBref Test Fixture match_f0a1c003`, `1. FC Heidenheim 1846 Badge` (+68 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **51 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `_montar()` connect `Supabase Homologation Tests` to `ESPN Cutoff Tests`?**
  _High betweenness centrality (0.040) - this node is a cross-community bridge._
- **Why does `test_chile_solo_se_escribe_desde_el_corte()` connect `ESPN Downloader Tests` to `Statistics Tests`?**
  _High betweenness centrality (0.033) - this node is a cross-community bridge._
- **Why does `partido()` connect `Statistics Tests` to `ESPN Downloader Tests`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **What connects `App Python Dependencies`, `FBref Test Fixture match_f0a1c001`, `FBref Test Fixture match_f0a1c002` to the rest of the system?**
  _73 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Supabase Homologation Tests` be split into smaller, more focused modules?**
  _Cohesion score 0.05465765501028504 - nodes in this community are weakly interconnected._
- **Should `Forecast Model Tests` be split into smaller, more focused modules?**
  _Cohesion score 0.06265984654731457 - nodes in this community are weakly interconnected._
- **Should `App Update Tests` be split into smaller, more focused modules?**
  _Cohesion score 0.06554019457245264 - nodes in this community are weakly interconnected._