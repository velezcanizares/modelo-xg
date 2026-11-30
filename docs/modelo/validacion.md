# Validación walk-forward del modelo de goles, tarjetas y córners

## Datos

- Fechas de prueba: 2025-02-15 a 2026-11-29 (470 partidos).
- Modelos: `liga`, `liga_condicion`, `poisson`, `gbm`; referencias: `liga`, `liga_condicion`.
- goles: 940 filas equipo-partido con dato, 470 partidos con dato en los dos equipos.
- tarjetas: 940 filas equipo-partido con dato, 470 partidos con dato en los dos equipos.
- corners: 938 filas equipo-partido con dato, 469 partidos con dato en los dos equipos.
- Dixon-Coles (`pronosticos_backtest`): cubre 429 partidos de prueba (solo goles; se compara en los mismos partidos).
- Temporadas de prueba: 2025–2026; liga CHI; variables v1 (`modelo.variables`).

## Protocolo

- Walk-forward estricto: cada bloque de fechas se predice con un modelo entrenado solo con filas entrenables (objetivo no vacío, con historial) de fechas estrictamente anteriores al inicio del bloque. Nunca se usa la fecha predicha, el mismo día ni fechas posteriores.
- Ventana de entrenamiento: todo lo anterior (ventana creciente, desde el inicio de los datos). Reentrenamiento por bloques de 7 días corridos (aproxima una jornada); cada bloque usa una copia nueva del modelo.
- La dispersión de la binomial negativa se estima por momentos con las predicciones del propio entrenamiento (dentro de muestra) en cada bloque; con dispersión 0 se usa Poisson.
- Mismos partidos para todos los modelos de un mercado (se descartan los que tienen algún dato faltante).
- Referencias: `liga` (promedio de la liga anterior) y `liga_condicion` (promedio de entrenamiento separado por local y visita; separa la mejora real de la simple localía).
- Métricas: log loss y Brier por mercado. Bootstrap de la diferencia de log loss (referencia − modelo) con 2000 remuestreos y semilla fija; IC 95 % por percentiles. Positivo = el modelo es mejor.
- Valor esperado del conteo: la diferencia de log-verosimilitud por fila se promedia por partido y se remuestrean **partidos** (las dos filas de un partido no son independientes).
- Modelo elegido por mercado: el de menor log loss medio entre TODOS, referencias incluidas. Si gana una referencia, el veredicto es «sin mejora (gana la referencia)». Si no, es «mejora significativa» solo si el IC 95 % excluye 0 por arriba, «peor» si lo excluye por abajo y «sin diferencia significativa» si contiene 0.
- Sesgo: la elección del modelo y su prueba usan los mismos datos de prueba, así que la mejora medida está levemente inflada (sesgo de selección).

## Resultados por mercado

### Goles

Conteo por equipo (log-verosimilitud media y MAE de λ; Δ = modelo − referencia, IC por bootstrap de partidos):

| Modelo | n filas / partidos | Log-verosimilitud | MAE λ | Δ vs `liga` [IC 95 %] | Veredicto vs `liga` | Δ vs `liga_condicion` [IC 95 %] | Veredicto vs `liga_condicion` |
|---|---|---|---|---|---|---|---|
| `liga` | 940 / 470 | -1.5038 | 0.9580 | — | — | -0.0170 [-0.0254, -0.0086] | peor |
| `liga_condicion` | 940 / 470 | -1.4868 | 0.9342 | +0.0170 [+0.0086, +0.0254] | mejora significativa | — | — |
| `poisson` | 940 / 470 | -1.4716 | 0.9126 | +0.0322 [+0.0174, +0.0464] | mejora significativa | +0.0152 [+0.0030, +0.0276] | mejora significativa |
| `gbm` | 940 / 470 | -1.4873 | 0.9262 | +0.0165 [-0.0037, +0.0374] | sin diferencia significativa | -0.0005 [-0.0181, +0.0170] | sin diferencia significativa |

Mercados binarios (LL = log loss; Δ = referencia − modelo elegido):

| Mercado | n | LL `liga` | LL `liga_condicion` | LL `poisson` | LL `gbm` | Brier `liga` | Brier `liga_condicion` | Brier `poisson` | Brier `gbm` | Modelo elegido | Δ LL vs `liga` [IC 95 %] | Veredicto vs `liga` | Δ LL vs `liga_condicion` [IC 95 %] | Veredicto vs `liga_condicion` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `goles_mas_1.5` | 470 | 0.5923 | 0.5923 | 0.5939 | 0.5977 | 0.2013 | 0.2012 | 0.2016 | 0.2032 | `liga_condicion` | — | sin mejora (gana la referencia) | — | sin mejora (gana la referencia) |
| `goles_mas_2.5` | 470 | 0.6946 | 0.6945 | 0.6947 | 0.7023 | 0.2507 | 0.2507 | 0.2507 | 0.2541 | `liga_condicion` | — | sin mejora (gana la referencia) | — | sin mejora (gana la referencia) |
| `goles_mas_3.5` | 470 | 0.6067 | 0.6066 | 0.6057 | 0.6217 | 0.2079 | 0.2079 | 0.2077 | 0.2131 | `poisson` | +0.0010 [-0.0073, +0.0089] | sin diferencia significativa | +0.0009 [-0.0073, +0.0089] | sin diferencia significativa |
| `goles_local_mas_0.5` | 470 | 0.5237 | 0.5162 | 0.5081 | 0.5134 | 0.1696 | 0.1668 | 0.1642 | 0.1658 | `poisson` | +0.0156 [+0.0037, +0.0271] | mejora significativa | +0.0081 [-0.0040, +0.0204] | sin diferencia significativa |
| `goles_visita_mas_0.5` | 470 | 0.6196 | 0.6164 | 0.6216 | 0.6336 | 0.2139 | 0.2126 | 0.2150 | 0.2208 | `liga_condicion` | — | sin mejora (gana la referencia) | — | sin mejora (gana la referencia) |
| `goles_local_mas_1.5` | 470 | 0.7110 | 0.6960 | 0.6830 | 0.6939 | 0.2586 | 0.2514 | 0.2448 | 0.2499 | `poisson` | +0.0280 [+0.0101, +0.0450] | mejora significativa | +0.0130 [-0.0025, +0.0284] | sin diferencia significativa |
| `goles_visita_mas_1.5` | 470 | 0.6295 | 0.6206 | 0.6124 | 0.6254 | 0.2187 | 0.2146 | 0.2111 | 0.2163 | `poisson` | +0.0171 [+0.0009, +0.0332] | mejora significativa | +0.0082 [-0.0057, +0.0222] | sin diferencia significativa |
| `ambos_marcan` | 470 | 0.6912 | 0.6911 | 0.6947 | 0.6996 | 0.2490 | 0.2490 | 0.2508 | 0.2531 | `liga_condicion` | — | sin mejora (gana la referencia) | — | sin mejora (gana la referencia) |

Frente a Dixon-Coles (solo los partidos que cubre; Δ = DC − modelo elegido):

| Mercado | n | LL DC | LL `liga` | LL `liga_condicion` | LL `poisson` | LL `gbm` | Brier DC | Brier `liga` | Brier `liga_condicion` | Brier `poisson` | Brier `gbm` | Modelo elegido | Δ LL vs DC [IC 95 %] | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `goles_mas_2.5` | 429 | 0.6939 | 0.6946 | 0.6945 | 0.6965 | 0.7030 | 0.2501 | 0.2507 | 0.2507 | 0.2516 | 0.2544 | `liga_condicion` | -0.0007 [-0.0179, +0.0159] | sin diferencia significativa |
| `ambos_marcan` | 429 | 0.7069 | 0.6920 | 0.6918 | 0.6962 | 0.7014 | 0.2566 | 0.2494 | 0.2493 | 0.2515 | 0.2540 | `liga_condicion` | +0.0151 [-0.0006, +0.0320] | sin diferencia significativa |

### Tarjetas

Conteo por equipo (log-verosimilitud media y MAE de λ; Δ = modelo − referencia, IC por bootstrap de partidos):

| Modelo | n filas / partidos | Log-verosimilitud | MAE λ | Δ vs `liga` [IC 95 %] | Veredicto vs `liga` | Δ vs `liga_condicion` [IC 95 %] | Veredicto vs `liga_condicion` |
|---|---|---|---|---|---|---|---|
| `liga` | 940 / 470 | -1.8129 | 1.1899 | — | — | -0.0032 [-0.0099, +0.0032] | sin diferencia significativa |
| `liga_condicion` | 940 / 470 | -1.8097 | 1.1919 | +0.0032 [-0.0032, +0.0099] | sin diferencia significativa | — | — |
| `poisson` | 940 / 470 | -1.8000 | 1.1805 | +0.0129 [+0.0003, +0.0260] | mejora significativa | +0.0097 [-0.0016, +0.0201] | sin diferencia significativa |
| `gbm` | 940 / 470 | -1.8193 | 1.2054 | -0.0064 [-0.0241, +0.0106] | sin diferencia significativa | -0.0096 [-0.0260, +0.0071] | sin diferencia significativa |

Mercados binarios (LL = log loss; Δ = referencia − modelo elegido):

| Mercado | n | LL `liga` | LL `liga_condicion` | LL `poisson` | LL `gbm` | Brier `liga` | Brier `liga_condicion` | Brier `poisson` | Brier `gbm` | Modelo elegido | Δ LL vs `liga` [IC 95 %] | Veredicto vs `liga` | Δ LL vs `liga_condicion` [IC 95 %] | Veredicto vs `liga_condicion` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `tarjetas_mas_3.5` | 470 | 0.4692 | 0.4694 | 0.4662 | 0.4833 | 0.1467 | 0.1468 | 0.1460 | 0.1514 | `poisson` | +0.0030 [-0.0089, +0.0152] | sin diferencia significativa | +0.0031 [-0.0089, +0.0154] | sin diferencia significativa |
| `tarjetas_mas_4.5` | 470 | 0.6322 | 0.6324 | 0.6337 | 0.6548 | 0.2202 | 0.2202 | 0.2207 | 0.2296 | `liga` | — | sin mejora (gana la referencia) | — | sin mejora (gana la referencia) |
| `tarjetas_mas_5.5` | 470 | 0.6938 | 0.6940 | 0.6868 | 0.7088 | 0.2503 | 0.2504 | 0.2467 | 0.2566 | `poisson` | +0.0070 [-0.0072, +0.0213] | sin diferencia significativa | +0.0072 [-0.0070, +0.0215] | sin diferencia significativa |
| `tarjetas_local_mas_1.5` | 470 | 0.5500 | 0.5503 | 0.5437 | 0.5573 | 0.1818 | 0.1820 | 0.1797 | 0.1848 | `poisson` | +0.0064 [-0.0101, +0.0229] | sin diferencia significativa | +0.0066 [-0.0050, +0.0181] | sin diferencia significativa |
| `tarjetas_visita_mas_1.5` | 470 | 0.4689 | 0.4635 | 0.4574 | 0.4659 | 0.1460 | 0.1442 | 0.1425 | 0.1459 | `poisson` | +0.0115 [+0.0016, +0.0211] | mejora significativa | +0.0062 [-0.0056, +0.0188] | sin diferencia significativa |
| `tarjetas_local_mas_2.5` | 470 | 0.6992 | 0.6936 | 0.6841 | 0.7066 | 0.2530 | 0.2502 | 0.2456 | 0.2562 | `poisson` | +0.0152 [-0.0031, +0.0333] | sin diferencia significativa | +0.0096 [-0.0037, +0.0222] | sin diferencia significativa |
| `tarjetas_visita_mas_2.5` | 470 | 0.6774 | 0.6712 | 0.6721 | 0.6741 | 0.2421 | 0.2391 | 0.2397 | 0.2405 | `liga_condicion` | — | sin mejora (gana la referencia) | — | sin mejora (gana la referencia) |

### Corners

Conteo por equipo (log-verosimilitud media y MAE de λ; Δ = modelo − referencia, IC por bootstrap de partidos):

| Modelo | n filas / partidos | Log-verosimilitud | MAE λ | Δ vs `liga` [IC 95 %] | Veredicto vs `liga` | Δ vs `liga_condicion` [IC 95 %] | Veredicto vs `liga_condicion` |
|---|---|---|---|---|---|---|---|
| `liga` | 938 / 469 | -2.4005 | 2.2491 | — | — | -0.0153 [-0.0317, +0.0013] | sin diferencia significativa |
| `liga_condicion` | 938 / 469 | -2.3852 | 2.2276 | +0.0153 [-0.0013, +0.0317] | sin diferencia significativa | — | — |
| `poisson` | 938 / 469 | -2.3631 | 2.1432 | +0.0375 [+0.0159, +0.0595] | mejora significativa | +0.0221 [+0.0080, +0.0370] | mejora significativa |
| `gbm` | 938 / 469 | -2.4477 | 2.2232 | -0.0472 [-0.0890, -0.0069] | peor | -0.0625 [-0.0994, -0.0271] | peor |

Mercados binarios (LL = log loss; Δ = referencia − modelo elegido):

| Mercado | n | LL `liga` | LL `liga_condicion` | LL `poisson` | LL `gbm` | Brier `liga` | Brier `liga_condicion` | Brier `poisson` | Brier `gbm` | Modelo elegido | Δ LL vs `liga` [IC 95 %] | Veredicto vs `liga` | Δ LL vs `liga_condicion` [IC 95 %] | Veredicto vs `liga_condicion` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `corners_mas_8.5` | 469 | 0.6660 | 0.6651 | 0.6703 | 0.6942 | 0.2365 | 0.2361 | 0.2387 | 0.2488 | `liga_condicion` | — | sin mejora (gana la referencia) | — | sin mejora (gana la referencia) |
| `corners_mas_9.5` | 469 | 0.6952 | 0.6948 | 0.6979 | 0.7212 | 0.2510 | 0.2508 | 0.2523 | 0.2633 | `liga_condicion` | — | sin mejora (gana la referencia) | — | sin mejora (gana la referencia) |
| `corners_mas_10.5` | 469 | 0.6753 | 0.6752 | 0.6784 | 0.7043 | 0.2411 | 0.2411 | 0.2423 | 0.2538 | `liga_condicion` | — | sin mejora (gana la referencia) | — | sin mejora (gana la referencia) |
| `corners_local_mas_3.5` | 469 | 0.6051 | 0.5912 | 0.5736 | 0.6019 | 0.2069 | 0.2007 | 0.1940 | 0.2043 | `poisson` | +0.0316 [+0.0131, +0.0496] | mejora significativa | +0.0176 [+0.0026, +0.0331] | mejora significativa |
| `corners_visita_mas_3.5` | 469 | 0.6888 | 0.6817 | 0.6642 | 0.6875 | 0.2476 | 0.2443 | 0.2357 | 0.2467 | `poisson` | +0.0246 [+0.0005, +0.0474] | mejora significativa | +0.0174 [+0.0033, +0.0328] | mejora significativa |
| `corners_local_mas_4.5` | 469 | 0.6949 | 0.6890 | 0.6666 | 0.7050 | 0.2509 | 0.2479 | 0.2373 | 0.2538 | `poisson` | +0.0283 [+0.0070, +0.0478] | mejora significativa | +0.0224 [+0.0055, +0.0404] | mejora significativa |
| `corners_visita_mas_4.5` | 469 | 0.6913 | 0.6830 | 0.6670 | 0.7077 | 0.2491 | 0.2449 | 0.2374 | 0.2556 | `poisson` | +0.0243 [+0.0003, +0.0487] | mejora significativa | +0.0160 [+0.0010, +0.0313] | mejora significativa |
| `corners_local_mas_5.5` | 469 | 0.6934 | 0.6841 | 0.6534 | 0.6756 | 0.2498 | 0.2455 | 0.2306 | 0.2406 | `poisson` | +0.0400 [+0.0179, +0.0620] | mejora significativa | +0.0307 [+0.0126, +0.0475] | mejora significativa |
| `corners_visita_mas_5.5` | 469 | 0.6128 | 0.6029 | 0.5942 | 0.6301 | 0.2106 | 0.2062 | 0.2027 | 0.2149 | `poisson` | +0.0185 [-0.0075, +0.0421] | sin diferencia significativa | +0.0087 [-0.0068, +0.0245] | sin diferencia significativa |

## Calibración

Todos los mercados: modelo elegido frente a `liga`, con bins por cuantiles de la probabilidad predicha (10 bins; se fusionan si hay menos de 20 partidos por bin). Una buena calibración tiene `p media` ≈ `frecuencia`.

### goles_mas_1.5

![curva de calibración goles_mas_1.5](calibracion/goles_mas_1.5.svg)

| Bin | n | p media `liga_condicion (elegido)` | frecuencia `liga_condicion (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.7357 | 0.7447 | 0.7358 | 0.7021 |
| 2 | 47 | 0.7362 | 0.6596 | 0.7363 | 0.7021 |
| 3 | 47 | 0.7364 | 0.6809 | 0.7365 | 0.7447 |
| 4 | 47 | 0.7367 | 0.7872 | 0.7368 | 0.7234 |
| 5 | 47 | 0.7371 | 0.7447 | 0.7372 | 0.7234 |
| 6 | 47 | 0.7375 | 0.6383 | 0.7376 | 0.7021 |
| 7 | 47 | 0.7378 | 0.6170 | 0.7380 | 0.6170 |
| 8 | 47 | 0.7394 | 0.8298 | 0.7395 | 0.7872 |
| 9 | 47 | 0.7418 | 0.7872 | 0.7418 | 0.8511 |
| 10 | 47 | 0.7427 | 0.7234 | 0.7426 | 0.6596 |

### goles_mas_2.5

![curva de calibración goles_mas_2.5](calibracion/goles_mas_2.5.svg)

| Bin | n | p media `liga_condicion (elegido)` | frecuencia `liga_condicion (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.4855 | 0.5745 | 0.4857 | 0.5532 |
| 2 | 47 | 0.4862 | 0.5532 | 0.4864 | 0.5532 |
| 3 | 47 | 0.4865 | 0.3617 | 0.4866 | 0.5319 |
| 4 | 47 | 0.4869 | 0.6383 | 0.4870 | 0.4468 |
| 5 | 47 | 0.4874 | 0.5745 | 0.4876 | 0.5532 |
| 6 | 47 | 0.4879 | 0.3830 | 0.4881 | 0.5319 |
| 7 | 47 | 0.4884 | 0.4681 | 0.4886 | 0.4255 |
| 8 | 47 | 0.4904 | 0.5957 | 0.4906 | 0.5532 |
| 9 | 47 | 0.4937 | 0.5532 | 0.4937 | 0.6596 |
| 10 | 47 | 0.4948 | 0.5745 | 0.4948 | 0.4681 |

### goles_mas_3.5

![curva de calibración goles_mas_3.5](calibracion/goles_mas_3.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.2017 | 0.2340 | 0.2676 | 0.4043 |
| 2 | 47 | 0.2300 | 0.1915 | 0.2682 | 0.2979 |
| 3 | 47 | 0.2429 | 0.2553 | 0.2684 | 0.2766 |
| 4 | 47 | 0.2534 | 0.3404 | 0.2688 | 0.2340 |
| 5 | 47 | 0.2623 | 0.3404 | 0.2692 | 0.2340 |
| 6 | 47 | 0.2725 | 0.3404 | 0.2696 | 0.2979 |
| 7 | 47 | 0.2838 | 0.3404 | 0.2701 | 0.2340 |
| 8 | 47 | 0.2965 | 0.3404 | 0.2719 | 0.3191 |
| 9 | 47 | 0.3121 | 0.2128 | 0.2746 | 0.3617 |
| 10 | 47 | 0.3508 | 0.3404 | 0.2758 | 0.2766 |

### goles_local_mas_0.5

![curva de calibración goles_local_mas_0.5](calibracion/goles_local_mas_0.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.6452 | 0.7234 | 0.7297 | 0.7447 |
| 2 | 47 | 0.6938 | 0.6596 | 0.7301 | 0.7872 |
| 3 | 47 | 0.7131 | 0.7872 | 0.7302 | 0.7872 |
| 4 | 47 | 0.7340 | 0.8085 | 0.7304 | 0.8298 |
| 5 | 47 | 0.7495 | 0.7660 | 0.7307 | 0.8298 |
| 6 | 47 | 0.7638 | 0.8085 | 0.7310 | 0.7660 |
| 7 | 47 | 0.7805 | 0.7234 | 0.7313 | 0.7447 |
| 8 | 47 | 0.7987 | 0.8298 | 0.7324 | 0.8298 |
| 9 | 47 | 0.8217 | 0.9149 | 0.7339 | 0.7872 |
| 10 | 47 | 0.8549 | 0.8723 | 0.7345 | 0.7872 |

### goles_visita_mas_0.5

![curva de calibración goles_visita_mas_0.5](calibracion/goles_visita_mas_0.5.svg)

| Bin | n | p media `liga_condicion (elegido)` | frecuencia `liga_condicion (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.6867 | 0.6383 | 0.7297 | 0.7021 |
| 2 | 47 | 0.6871 | 0.7447 | 0.7301 | 0.6170 |
| 3 | 47 | 0.6881 | 0.7660 | 0.7302 | 0.7872 |
| 4 | 47 | 0.6884 | 0.7447 | 0.7304 | 0.7447 |
| 5 | 47 | 0.6885 | 0.7872 | 0.7307 | 0.7021 |
| 6 | 47 | 0.6887 | 0.5532 | 0.7310 | 0.6170 |
| 7 | 47 | 0.6891 | 0.7660 | 0.7313 | 0.5745 |
| 8 | 47 | 0.6898 | 0.6596 | 0.7324 | 0.6596 |
| 9 | 47 | 0.6908 | 0.5957 | 0.7339 | 0.8511 |
| 10 | 47 | 0.6927 | 0.6809 | 0.7345 | 0.6809 |

### goles_local_mas_1.5

![curva de calibración goles_local_mas_1.5](calibracion/goles_local_mas_1.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.2782 | 0.4043 | 0.3761 | 0.6170 |
| 2 | 47 | 0.3315 | 0.3191 | 0.3766 | 0.4894 |
| 3 | 47 | 0.3550 | 0.4255 | 0.3768 | 0.4255 |
| 4 | 47 | 0.3818 | 0.3404 | 0.3770 | 0.3830 |
| 5 | 47 | 0.4028 | 0.5106 | 0.3774 | 0.4894 |
| 6 | 47 | 0.4230 | 0.5532 | 0.3778 | 0.5106 |
| 7 | 47 | 0.4477 | 0.4043 | 0.3781 | 0.3404 |
| 8 | 47 | 0.4761 | 0.5319 | 0.3796 | 0.5319 |
| 9 | 47 | 0.5144 | 0.5957 | 0.3818 | 0.5106 |
| 10 | 47 | 0.5761 | 0.6596 | 0.3825 | 0.4468 |

### goles_visita_mas_1.5

![curva de calibración goles_visita_mas_1.5](calibracion/goles_visita_mas_1.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.2082 | 0.2340 | 0.3761 | 0.2553 |
| 2 | 47 | 0.2530 | 0.1915 | 0.3766 | 0.3617 |
| 3 | 47 | 0.2790 | 0.2979 | 0.3768 | 0.3617 |
| 4 | 47 | 0.2981 | 0.2766 | 0.3770 | 0.2340 |
| 5 | 47 | 0.3188 | 0.3404 | 0.3774 | 0.2766 |
| 6 | 47 | 0.3376 | 0.3404 | 0.3778 | 0.2553 |
| 7 | 47 | 0.3572 | 0.3404 | 0.3781 | 0.2766 |
| 8 | 47 | 0.3801 | 0.2766 | 0.3796 | 0.3830 |
| 9 | 47 | 0.4080 | 0.2979 | 0.3818 | 0.4681 |
| 10 | 47 | 0.4732 | 0.5106 | 0.3825 | 0.2340 |

### ambos_marcan

![curva de calibración ambos_marcan](calibracion/ambos_marcan.svg)

| Bin | n | p media `liga_condicion (elegido)` | frecuencia `liga_condicion (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.5268 | 0.4468 | 0.5325 | 0.4894 |
| 2 | 47 | 0.5272 | 0.5957 | 0.5330 | 0.4255 |
| 3 | 47 | 0.5275 | 0.5532 | 0.5332 | 0.5745 |
| 4 | 47 | 0.5278 | 0.4894 | 0.5335 | 0.5957 |
| 5 | 47 | 0.5282 | 0.4681 | 0.5340 | 0.6170 |
| 6 | 47 | 0.5286 | 0.4894 | 0.5343 | 0.4681 |
| 7 | 47 | 0.5291 | 0.4681 | 0.5347 | 0.3830 |
| 8 | 47 | 0.5302 | 0.5957 | 0.5363 | 0.5532 |
| 9 | 47 | 0.5325 | 0.6809 | 0.5386 | 0.6809 |
| 10 | 47 | 0.5332 | 0.5106 | 0.5394 | 0.5106 |

### tarjetas_mas_3.5

![curva de calibración tarjetas_mas_3.5](calibracion/tarjetas_mas_3.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.7064 | 0.8723 | 0.8157 | 0.7872 |
| 2 | 47 | 0.7469 | 0.6383 | 0.8192 | 0.8298 |
| 3 | 47 | 0.7683 | 0.7660 | 0.8208 | 0.8298 |
| 4 | 47 | 0.7809 | 0.7660 | 0.8232 | 0.7660 |
| 5 | 47 | 0.7926 | 0.8298 | 0.8270 | 0.8298 |
| 6 | 47 | 0.8062 | 0.8723 | 0.8294 | 0.8723 |
| 7 | 47 | 0.8185 | 0.8298 | 0.8305 | 0.8085 |
| 8 | 47 | 0.8316 | 0.8936 | 0.8313 | 0.8085 |
| 9 | 47 | 0.8462 | 0.8298 | 0.8328 | 0.8723 |
| 10 | 47 | 0.8749 | 0.9149 | 0.8345 | 0.8085 |

### tarjetas_mas_4.5

![curva de calibración tarjetas_mas_4.5](calibracion/tarjetas_mas_4.5.svg)

| Bin | n | p media `liga` | frecuencia `liga` |
|---|---|---|---|
| 1 | 47 | 0.6668 | 0.6170 |
| 2 | 47 | 0.6717 | 0.6383 |
| 3 | 47 | 0.6740 | 0.6809 |
| 4 | 47 | 0.6775 | 0.6383 |
| 5 | 47 | 0.6830 | 0.7447 |
| 6 | 47 | 0.6863 | 0.6170 |
| 7 | 47 | 0.6880 | 0.7447 |
| 8 | 47 | 0.6891 | 0.7234 |
| 9 | 47 | 0.6913 | 0.7447 |
| 10 | 47 | 0.6937 | 0.5745 |

### tarjetas_mas_5.5

![curva de calibración tarjetas_mas_5.5](calibracion/tarjetas_mas_5.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.3507 | 0.4681 | 0.4982 | 0.4255 |
| 2 | 47 | 0.3993 | 0.4043 | 0.5037 | 0.5106 |
| 3 | 47 | 0.4278 | 0.4255 | 0.5064 | 0.4894 |
| 4 | 47 | 0.4455 | 0.3830 | 0.5104 | 0.5106 |
| 5 | 47 | 0.4625 | 0.4894 | 0.5167 | 0.5106 |
| 6 | 47 | 0.4833 | 0.4468 | 0.5206 | 0.5106 |
| 7 | 47 | 0.5027 | 0.5106 | 0.5225 | 0.5319 |
| 8 | 47 | 0.5244 | 0.5957 | 0.5238 | 0.5319 |
| 9 | 47 | 0.5497 | 0.5532 | 0.5263 | 0.5106 |
| 10 | 47 | 0.6051 | 0.6809 | 0.5292 | 0.4255 |

### tarjetas_local_mas_1.5

![curva de calibración tarjetas_local_mas_1.5](calibracion/tarjetas_local_mas_1.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.6247 | 0.5957 | 0.7740 | 0.7234 |
| 2 | 47 | 0.6669 | 0.7872 | 0.7767 | 0.7660 |
| 3 | 47 | 0.6880 | 0.8723 | 0.7780 | 0.7021 |
| 4 | 47 | 0.7033 | 0.5532 | 0.7799 | 0.6809 |
| 5 | 47 | 0.7171 | 0.8085 | 0.7830 | 0.8085 |
| 6 | 47 | 0.7299 | 0.7021 | 0.7849 | 0.9149 |
| 7 | 47 | 0.7408 | 0.7447 | 0.7858 | 0.8298 |
| 8 | 47 | 0.7576 | 0.8511 | 0.7864 | 0.7660 |
| 9 | 47 | 0.7736 | 0.8085 | 0.7876 | 0.7660 |
| 10 | 47 | 0.8097 | 0.8936 | 0.7890 | 0.6596 |

### tarjetas_visita_mas_1.5

![curva de calibración tarjetas_visita_mas_1.5](calibracion/tarjetas_visita_mas_1.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.6996 | 0.7447 | 0.7740 | 0.7872 |
| 2 | 47 | 0.7366 | 0.8298 | 0.7767 | 0.8936 |
| 3 | 47 | 0.7564 | 0.7447 | 0.7780 | 0.8511 |
| 4 | 47 | 0.7709 | 0.5957 | 0.7799 | 0.7872 |
| 5 | 47 | 0.7861 | 0.9149 | 0.7830 | 0.8936 |
| 6 | 47 | 0.8012 | 0.9362 | 0.7849 | 0.7447 |
| 7 | 47 | 0.8137 | 0.8723 | 0.7858 | 0.7872 |
| 8 | 47 | 0.8251 | 0.8085 | 0.7864 | 0.8723 |
| 9 | 47 | 0.8414 | 0.8936 | 0.7876 | 0.8723 |
| 10 | 47 | 0.8743 | 0.9149 | 0.7890 | 0.7660 |

### tarjetas_local_mas_2.5

![curva de calibración tarjetas_local_mas_2.5](calibracion/tarjetas_local_mas_2.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.3555 | 0.2979 | 0.5376 | 0.4894 |
| 2 | 47 | 0.4014 | 0.5532 | 0.5415 | 0.4255 |
| 3 | 47 | 0.4261 | 0.5106 | 0.5434 | 0.4468 |
| 4 | 47 | 0.4446 | 0.4681 | 0.5461 | 0.3617 |
| 5 | 47 | 0.4617 | 0.4468 | 0.5505 | 0.4894 |
| 6 | 47 | 0.4781 | 0.3617 | 0.5533 | 0.6383 |
| 7 | 47 | 0.4923 | 0.4894 | 0.5546 | 0.6383 |
| 8 | 47 | 0.5149 | 0.5745 | 0.5555 | 0.4681 |
| 9 | 47 | 0.5372 | 0.5957 | 0.5573 | 0.5319 |
| 10 | 47 | 0.5920 | 0.6170 | 0.5593 | 0.4255 |

### tarjetas_visita_mas_2.5

![curva de calibración tarjetas_visita_mas_2.5](calibracion/tarjetas_visita_mas_2.5.svg)

| Bin | n | p media `liga_condicion (elegido)` | frecuencia `liga_condicion (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.5824 | 0.6170 | 0.5376 | 0.6170 |
| 2 | 47 | 0.5873 | 0.5319 | 0.5415 | 0.6170 |
| 3 | 47 | 0.5924 | 0.6383 | 0.5434 | 0.6809 |
| 4 | 47 | 0.5951 | 0.5957 | 0.5461 | 0.5745 |
| 5 | 47 | 0.5991 | 0.6596 | 0.5505 | 0.6596 |
| 6 | 47 | 0.6014 | 0.6809 | 0.5533 | 0.5106 |
| 7 | 47 | 0.6034 | 0.7234 | 0.5546 | 0.5532 |
| 8 | 47 | 0.6046 | 0.5745 | 0.5555 | 0.6383 |
| 9 | 47 | 0.6065 | 0.5745 | 0.5573 | 0.6596 |
| 10 | 47 | 0.6126 | 0.4681 | 0.5593 | 0.5532 |

### corners_mas_8.5

![curva de calibración corners_mas_8.5](calibracion/corners_mas_8.5.svg)

| Bin | n | p media `liga_condicion (elegido)` | frecuencia `liga_condicion (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.5795 | 0.6809 | 0.5751 | 0.7021 |
| 2 | 47 | 0.5830 | 0.7021 | 0.5778 | 0.5957 |
| 3 | 47 | 0.5843 | 0.6596 | 0.5793 | 0.7021 |
| 4 | 47 | 0.5856 | 0.5745 | 0.5800 | 0.7447 |
| 5 | 47 | 0.5862 | 0.7021 | 0.5806 | 0.6383 |
| 6 | 47 | 0.5871 | 0.4894 | 0.5813 | 0.4894 |
| 7 | 47 | 0.5881 | 0.5745 | 0.5824 | 0.5745 |
| 8 | 47 | 0.5888 | 0.5957 | 0.5837 | 0.5532 |
| 9 | 47 | 0.5911 | 0.7021 | 0.5856 | 0.5957 |
| 10 | 46 | 0.5941 | 0.5652 | 0.5888 | 0.6522 |

### corners_mas_9.5

![curva de calibración corners_mas_9.5](calibracion/corners_mas_9.5.svg)

| Bin | n | p media `liga_condicion (elegido)` | frecuencia `liga_condicion (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.4755 | 0.5532 | 0.4732 | 0.5532 |
| 2 | 47 | 0.4790 | 0.5957 | 0.4759 | 0.5319 |
| 3 | 47 | 0.4802 | 0.4681 | 0.4775 | 0.5532 |
| 4 | 47 | 0.4813 | 0.5319 | 0.4784 | 0.4894 |
| 5 | 47 | 0.4824 | 0.4255 | 0.4791 | 0.5532 |
| 6 | 47 | 0.4831 | 0.4894 | 0.4799 | 0.5319 |
| 7 | 47 | 0.4841 | 0.5106 | 0.4810 | 0.3830 |
| 8 | 47 | 0.4850 | 0.4894 | 0.4820 | 0.5106 |
| 9 | 47 | 0.4874 | 0.5745 | 0.4843 | 0.5319 |
| 10 | 46 | 0.4904 | 0.4565 | 0.4875 | 0.4565 |

### corners_mas_10.5

![curva de calibración corners_mas_10.5](calibracion/corners_mas_10.5.svg)

| Bin | n | p media `liga_condicion (elegido)` | frecuencia `liga_condicion (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.3779 | 0.4681 | 0.3776 | 0.4894 |
| 2 | 47 | 0.3809 | 0.4894 | 0.3801 | 0.4043 |
| 3 | 47 | 0.3821 | 0.3404 | 0.3817 | 0.2766 |
| 4 | 47 | 0.3830 | 0.4043 | 0.3827 | 0.4681 |
| 5 | 47 | 0.3843 | 0.2553 | 0.3835 | 0.3830 |
| 6 | 47 | 0.3848 | 0.4043 | 0.3843 | 0.4468 |
| 7 | 47 | 0.3859 | 0.4681 | 0.3854 | 0.4255 |
| 8 | 47 | 0.3871 | 0.3830 | 0.3866 | 0.3404 |
| 9 | 47 | 0.3892 | 0.4255 | 0.3889 | 0.4468 |
| 10 | 46 | 0.3922 | 0.3913 | 0.3917 | 0.3478 |

### corners_local_mas_3.5

![curva de calibración corners_local_mas_3.5](calibracion/corners_local_mas_3.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.5688 | 0.6170 | 0.6376 | 0.7447 |
| 2 | 47 | 0.6212 | 0.6596 | 0.6390 | 0.6596 |
| 3 | 47 | 0.6586 | 0.6596 | 0.6398 | 0.7660 |
| 4 | 47 | 0.6865 | 0.7234 | 0.6404 | 0.6809 |
| 5 | 47 | 0.7078 | 0.6383 | 0.6411 | 0.7234 |
| 6 | 47 | 0.7265 | 0.7021 | 0.6419 | 0.6596 |
| 7 | 47 | 0.7479 | 0.6809 | 0.6429 | 0.8085 |
| 8 | 47 | 0.7685 | 0.7660 | 0.6438 | 0.7660 |
| 9 | 47 | 0.7918 | 0.8511 | 0.6447 | 0.7447 |
| 10 | 46 | 0.8315 | 0.9348 | 0.6470 | 0.6739 |

### corners_visita_mas_3.5

![curva de calibración corners_visita_mas_3.5](calibracion/corners_visita_mas_3.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.4048 | 0.4255 | 0.6376 | 0.6596 |
| 2 | 47 | 0.4642 | 0.4681 | 0.6390 | 0.6170 |
| 3 | 47 | 0.4919 | 0.4681 | 0.6398 | 0.6170 |
| 4 | 47 | 0.5140 | 0.5319 | 0.6404 | 0.5319 |
| 5 | 47 | 0.5365 | 0.5957 | 0.6411 | 0.5957 |
| 6 | 47 | 0.5575 | 0.5957 | 0.6419 | 0.5957 |
| 7 | 47 | 0.5776 | 0.6170 | 0.6429 | 0.5106 |
| 8 | 47 | 0.6046 | 0.7021 | 0.6438 | 0.6170 |
| 9 | 47 | 0.6354 | 0.6596 | 0.6447 | 0.5106 |
| 10 | 46 | 0.6931 | 0.7391 | 0.6470 | 0.5435 |

### corners_local_mas_4.5

![curva de calibración corners_local_mas_4.5](calibracion/corners_local_mas_4.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.4048 | 0.4468 | 0.4885 | 0.5957 |
| 2 | 47 | 0.4606 | 0.4043 | 0.4904 | 0.5532 |
| 3 | 47 | 0.5022 | 0.5745 | 0.4915 | 0.6170 |
| 4 | 47 | 0.5347 | 0.5532 | 0.4920 | 0.5532 |
| 5 | 47 | 0.5598 | 0.4894 | 0.4924 | 0.5532 |
| 6 | 47 | 0.5830 | 0.5319 | 0.4930 | 0.4681 |
| 7 | 47 | 0.6094 | 0.4255 | 0.4938 | 0.5106 |
| 8 | 47 | 0.6358 | 0.5957 | 0.4948 | 0.5532 |
| 9 | 47 | 0.6664 | 0.7021 | 0.4961 | 0.6383 |
| 10 | 46 | 0.7211 | 0.8478 | 0.4985 | 0.5217 |

### corners_visita_mas_4.5

![curva de calibración corners_visita_mas_4.5](calibracion/corners_visita_mas_4.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.2490 | 0.2766 | 0.4885 | 0.4255 |
| 2 | 47 | 0.3020 | 0.2979 | 0.4904 | 0.4894 |
| 3 | 47 | 0.3279 | 0.3404 | 0.4915 | 0.4255 |
| 4 | 47 | 0.3493 | 0.4043 | 0.4920 | 0.5532 |
| 5 | 47 | 0.3716 | 0.4468 | 0.4924 | 0.4255 |
| 6 | 47 | 0.3926 | 0.4255 | 0.4930 | 0.3404 |
| 7 | 47 | 0.4138 | 0.4255 | 0.4938 | 0.4043 |
| 8 | 47 | 0.4423 | 0.5319 | 0.4948 | 0.3404 |
| 9 | 47 | 0.4761 | 0.4894 | 0.4961 | 0.3191 |
| 10 | 46 | 0.5430 | 0.6087 | 0.4985 | 0.5217 |

### corners_local_mas_5.5

![curva de calibración corners_local_mas_5.5](calibracion/corners_local_mas_5.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.2687 | 0.2340 | 0.3545 | 0.4468 |
| 2 | 47 | 0.3196 | 0.2766 | 0.3562 | 0.5319 |
| 3 | 47 | 0.3592 | 0.4255 | 0.3573 | 0.3191 |
| 4 | 47 | 0.3918 | 0.4043 | 0.3580 | 0.5106 |
| 5 | 47 | 0.4171 | 0.3404 | 0.3585 | 0.3830 |
| 6 | 47 | 0.4416 | 0.4894 | 0.3591 | 0.4255 |
| 7 | 47 | 0.4695 | 0.2979 | 0.3599 | 0.3830 |
| 8 | 47 | 0.4984 | 0.5532 | 0.3607 | 0.4043 |
| 9 | 47 | 0.5329 | 0.5532 | 0.3623 | 0.5106 |
| 10 | 46 | 0.5976 | 0.7174 | 0.3643 | 0.3696 |

### corners_visita_mas_5.5

![curva de calibración corners_visita_mas_5.5](calibracion/corners_visita_mas_5.5.svg)

| Bin | n | p media `poisson (elegido)` | frecuencia `poisson (elegido)` | p media `liga` | frecuencia `liga` |
|---|---|---|---|---|---|
| 1 | 47 | 0.1414 | 0.1915 | 0.3545 | 0.3617 |
| 2 | 47 | 0.1818 | 0.2128 | 0.3562 | 0.2128 |
| 3 | 47 | 0.2026 | 0.2553 | 0.3573 | 0.2766 |
| 4 | 47 | 0.2204 | 0.1915 | 0.3580 | 0.2553 |
| 5 | 47 | 0.2393 | 0.2979 | 0.3585 | 0.2766 |
| 6 | 47 | 0.2574 | 0.3404 | 0.3591 | 0.2766 |
| 7 | 47 | 0.2765 | 0.2979 | 0.3599 | 0.3830 |
| 8 | 47 | 0.3023 | 0.4043 | 0.3607 | 0.2128 |
| 9 | 47 | 0.3340 | 0.3191 | 0.3623 | 0.3191 |
| 10 | 46 | 0.4007 | 0.3913 | 0.3643 | 0.3261 |

## Conclusiones

- De 24 mercados, el modelo elegido mejora de forma significativa a `liga` en 9, es significativamente peor en 0, no hay diferencia significativa en 6 y en 9 gana una referencia (sin mejora).
- Contra la referencia más exigente `liga_condicion`: sobreviven 5 de las 9 mejoras frente a `liga`: `corners_local_mas_3.5`, `corners_visita_mas_3.5`, `corners_local_mas_4.5`, `corners_visita_mas_4.5`, `corners_local_mas_5.5`. Las otras 4 (`goles_local_mas_0.5`, `goles_local_mas_1.5`, `goles_visita_mas_1.5`, `tarjetas_visita_mas_1.5`) se explican por la localía (o no son distinguibles de ella).
- **goles**: mejora en `goles_local_mas_0.5`, `goles_local_mas_1.5`, `goles_visita_mas_1.5`; sin mejora demostrada en `goles_mas_3.5`; gana la referencia en `goles_mas_1.5`, `goles_mas_2.5`, `goles_visita_mas_0.5`, `ambos_marcan`.
- **tarjetas**: mejora en `tarjetas_visita_mas_1.5`; sin mejora demostrada en `tarjetas_mas_3.5`, `tarjetas_mas_5.5`, `tarjetas_local_mas_1.5`, `tarjetas_local_mas_2.5`; gana la referencia en `tarjetas_mas_4.5`, `tarjetas_visita_mas_2.5`.
- **corners**: mejora en `corners_local_mas_3.5`, `corners_visita_mas_3.5`, `corners_local_mas_4.5`, `corners_visita_mas_4.5`, `corners_local_mas_5.5`; sin mejora demostrada en `corners_visita_mas_5.5`; gana la referencia en `corners_mas_8.5`, `corners_mas_9.5`, `corners_mas_10.5`.
- Se prueban muchos mercados correlacionados (líneas y equipos del mismo partido) con IC al 95 % sin corrección por comparaciones múltiples: una «mejora» aislada debe leerse con cautela, y un patrón consistente entre líneas pesa más.
- «Sin diferencia significativa» no prueba que el modelo sea igual a la referencia: con pocos partidos de prueba el IC es ancho. La conclusión vale para estos datos y este periodo.
- Valor esperado del conteo por equipo (bootstrap de partidos): goles/`liga` vs `liga_condicion`: peor; goles/`liga_condicion` vs `liga`: mejora significativa; goles/`poisson` vs `liga`: mejora significativa; goles/`poisson` vs `liga_condicion`: mejora significativa; goles/`gbm` vs `liga`: sin diferencia significativa; goles/`gbm` vs `liga_condicion`: sin diferencia significativa; tarjetas/`liga` vs `liga_condicion`: sin diferencia significativa; tarjetas/`liga_condicion` vs `liga`: sin diferencia significativa; tarjetas/`poisson` vs `liga`: mejora significativa; tarjetas/`poisson` vs `liga_condicion`: sin diferencia significativa; tarjetas/`gbm` vs `liga`: sin diferencia significativa; tarjetas/`gbm` vs `liga_condicion`: sin diferencia significativa; corners/`liga` vs `liga_condicion`: sin diferencia significativa; corners/`liga_condicion` vs `liga`: sin diferencia significativa; corners/`poisson` vs `liga`: mejora significativa; corners/`poisson` vs `liga_condicion`: mejora significativa; corners/`gbm` vs `liga`: peor; corners/`gbm` vs `liga_condicion`: peor.
- Frente a Dixon-Coles (solo los partidos que cubre): `goles_mas_2.5` (n=429): sin diferencia significativa frente a Dixon-Coles (Δ LL -0.0007, elegido `liga_condicion`); `ambos_marcan` (n=429): sin diferencia significativa frente a Dixon-Coles (Δ LL +0.0151, elegido `liga_condicion`).
