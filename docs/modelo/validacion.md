# Validación walk-forward del modelo de goles, tarjetas y córners

## Datos

- Fechas de prueba: 2025-02-15 a 2026-11-29 (470 partidos).
- Modelos: `liga`, `poisson`, `gbm`; referencia: `liga`.
- goles: 940 filas equipo-partido con dato, 470 partidos con dato en los dos equipos.
- tarjetas: 940 filas equipo-partido con dato, 470 partidos con dato en los dos equipos.
- corners: 938 filas equipo-partido con dato, 469 partidos con dato en los dos equipos.
- Dixon-Coles (`pronosticos_backtest`): cubre 429 partidos de prueba (solo goles; se compara en los mismos partidos).
- Temporadas de prueba: 2025–2026; liga CHI; variables v1 (`modelo.variables`).

## Protocolo

- Walk-forward estricto: cada bloque de fechas se predice con un modelo entrenado solo con filas entrenables (objetivo no vacío, con historial) de fechas estrictamente anteriores al inicio del bloque. Nunca se usa la fecha predicha, el mismo día ni fechas posteriores.
- Ventana de entrenamiento: todo lo anterior (ventana creciente, desde el inicio de los datos). Reentrenamiento por bloques de 7 días corridos (aproxima una jornada); cada bloque usa una copia nueva del modelo.
- La dispersión de la binomial negativa se estima por momentos en el entrenamiento de cada bloque; con dispersión 0 se usa Poisson.
- Mismos partidos para todos los modelos de un mercado (se descartan los que tienen algún dato faltante).
- Métricas: log loss y Brier por mercado. Bootstrap por partido (seed fija) de la diferencia de log loss `liga` − modelo, con 2000 remuestreos; IC 95 % por percentiles. Positivo = el modelo es mejor.
- Modelo elegido por mercado: el de menor log loss medio entre los que no son la referencia. Es «mejora significativa» solo si el IC 95 % excluye 0 por arriba, «peor» si lo excluye por abajo y «sin diferencia significativa» si contiene 0.

## Resultados por mercado

### Goles

Conteo por equipo (log-verosimilitud media, MAE de λ; Δ = modelo − `liga`):

| Modelo | n | Log-verosimilitud | MAE λ | Δ log-verosim. [IC 95 %] | Veredicto |
|---|---|---|---|---|---|
| `liga` | 940 | -1.5038 | 0.9580 | — | — |
| `poisson` | 940 | -1.4716 | 0.9126 | +0.0322 [+0.0175, +0.0481] | mejora significativa |
| `gbm` | 940 | -1.4873 | 0.9262 | +0.0165 [-0.0047, +0.0386] | sin diferencia significativa |

Mercados binarios (LL = log loss; Δ = referencia − modelo elegido):

| Mercado | n | LL `liga` | LL `poisson` | LL `gbm` | Brier `liga` | Brier `poisson` | Brier `gbm` | Modelo elegido | Δ LL vs `liga` [IC 95 %] | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|
| `goles_mas_1.5` | 470 | 0.5923 | 0.5939 | 0.5977 | 0.2013 | 0.2016 | 0.2032 | `poisson` | -0.0016 [-0.0101, +0.0064] | sin diferencia significativa |
| `goles_mas_2.5` | 470 | 0.6946 | 0.6947 | 0.7023 | 0.2507 | 0.2507 | 0.2541 | `poisson` | -0.0001 [-0.0087, +0.0081] | sin diferencia significativa |
| `goles_mas_3.5` | 470 | 0.6067 | 0.6057 | 0.6217 | 0.2079 | 0.2077 | 0.2131 | `poisson` | +0.0010 [-0.0073, +0.0089] | sin diferencia significativa |
| `goles_local_mas_0.5` | 470 | 0.5237 | 0.5081 | 0.5134 | 0.1696 | 0.1642 | 0.1658 | `poisson` | +0.0156 [+0.0037, +0.0271] | mejora significativa |
| `goles_visita_mas_0.5` | 470 | 0.6196 | 0.6216 | 0.6336 | 0.2139 | 0.2150 | 0.2208 | `poisson` | -0.0020 [-0.0166, +0.0129] | sin diferencia significativa |
| `goles_local_mas_1.5` | 470 | 0.7110 | 0.6830 | 0.6939 | 0.2586 | 0.2448 | 0.2499 | `poisson` | +0.0280 [+0.0101, +0.0450] | mejora significativa |
| `goles_visita_mas_1.5` | 470 | 0.6295 | 0.6124 | 0.6254 | 0.2187 | 0.2111 | 0.2163 | `poisson` | +0.0171 [+0.0009, +0.0332] | mejora significativa |
| `ambos_marcan` | 470 | 0.6912 | 0.6947 | 0.6996 | 0.2490 | 0.2508 | 0.2531 | `poisson` | -0.0035 [-0.0106, +0.0037] | sin diferencia significativa |

Frente a Dixon-Coles (solo los partidos que cubre; Δ = DC − modelo elegido):

| Mercado | n | LL DC | LL `liga` | LL `poisson` | LL `gbm` | Brier DC | Brier `liga` | Brier `poisson` | Brier `gbm` | Modelo elegido | Δ LL vs DC [IC 95 %] | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `goles_mas_2.5` | 429 | 0.6939 | 0.6946 | 0.6965 | 0.7030 | 0.2501 | 0.2507 | 0.2516 | 0.2544 | `poisson` | -0.0026 [-0.0199, +0.0135] | sin diferencia significativa |
| `ambos_marcan` | 429 | 0.7069 | 0.6920 | 0.6962 | 0.7014 | 0.2566 | 0.2494 | 0.2515 | 0.2540 | `poisson` | +0.0107 [-0.0045, +0.0262] | sin diferencia significativa |

### Tarjetas

Conteo por equipo (log-verosimilitud media, MAE de λ; Δ = modelo − `liga`):

| Modelo | n | Log-verosimilitud | MAE λ | Δ log-verosim. [IC 95 %] | Veredicto |
|---|---|---|---|---|---|
| `liga` | 940 | -1.8129 | 1.1899 | — | — |
| `poisson` | 940 | -1.8000 | 1.1805 | +0.0129 [+0.0002, +0.0264] | mejora significativa |
| `gbm` | 940 | -1.8193 | 1.2054 | -0.0064 [-0.0229, +0.0112] | sin diferencia significativa |

Mercados binarios (LL = log loss; Δ = referencia − modelo elegido):

| Mercado | n | LL `liga` | LL `poisson` | LL `gbm` | Brier `liga` | Brier `poisson` | Brier `gbm` | Modelo elegido | Δ LL vs `liga` [IC 95 %] | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|
| `tarjetas_mas_3.5` | 470 | 0.4692 | 0.4662 | 0.4833 | 0.1467 | 0.1460 | 0.1514 | `poisson` | +0.0030 [-0.0089, +0.0152] | sin diferencia significativa |
| `tarjetas_mas_4.5` | 470 | 0.6322 | 0.6337 | 0.6548 | 0.2202 | 0.2207 | 0.2296 | `poisson` | -0.0015 [-0.0158, +0.0133] | sin diferencia significativa |
| `tarjetas_mas_5.5` | 470 | 0.6938 | 0.6868 | 0.7088 | 0.2503 | 0.2467 | 0.2566 | `poisson` | +0.0070 [-0.0072, +0.0213] | sin diferencia significativa |
| `tarjetas_local_mas_1.5` | 470 | 0.5500 | 0.5437 | 0.5573 | 0.1818 | 0.1797 | 0.1848 | `poisson` | +0.0064 [-0.0101, +0.0229] | sin diferencia significativa |
| `tarjetas_visita_mas_1.5` | 470 | 0.4689 | 0.4574 | 0.4659 | 0.1460 | 0.1425 | 0.1459 | `poisson` | +0.0115 [+0.0016, +0.0211] | mejora significativa |
| `tarjetas_local_mas_2.5` | 470 | 0.6992 | 0.6841 | 0.7066 | 0.2530 | 0.2456 | 0.2562 | `poisson` | +0.0152 [-0.0031, +0.0333] | sin diferencia significativa |
| `tarjetas_visita_mas_2.5` | 470 | 0.6774 | 0.6721 | 0.6741 | 0.2421 | 0.2397 | 0.2405 | `poisson` | +0.0052 [-0.0083, +0.0185] | sin diferencia significativa |

### Corners

Conteo por equipo (log-verosimilitud media, MAE de λ; Δ = modelo − `liga`):

| Modelo | n | Log-verosimilitud | MAE λ | Δ log-verosim. [IC 95 %] | Veredicto |
|---|---|---|---|---|---|
| `liga` | 938 | -2.4005 | 2.2491 | — | — |
| `poisson` | 938 | -2.3631 | 2.1432 | +0.0375 [+0.0165, +0.0587] | mejora significativa |
| `gbm` | 938 | -2.4477 | 2.2232 | -0.0472 [-0.0883, -0.0089] | peor |

Mercados binarios (LL = log loss; Δ = referencia − modelo elegido):

| Mercado | n | LL `liga` | LL `poisson` | LL `gbm` | Brier `liga` | Brier `poisson` | Brier `gbm` | Modelo elegido | Δ LL vs `liga` [IC 95 %] | Veredicto |
|---|---|---|---|---|---|---|---|---|---|---|
| `corners_mas_8.5` | 469 | 0.6660 | 0.6703 | 0.6942 | 0.2365 | 0.2387 | 0.2488 | `poisson` | -0.0043 [-0.0146, +0.0059] | sin diferencia significativa |
| `corners_mas_9.5` | 469 | 0.6952 | 0.6979 | 0.7212 | 0.2510 | 0.2523 | 0.2633 | `poisson` | -0.0027 [-0.0131, +0.0082] | sin diferencia significativa |
| `corners_mas_10.5` | 469 | 0.6753 | 0.6784 | 0.7043 | 0.2411 | 0.2423 | 0.2538 | `poisson` | -0.0031 [-0.0144, +0.0081] | sin diferencia significativa |
| `corners_local_mas_3.5` | 469 | 0.6051 | 0.5736 | 0.6019 | 0.2069 | 0.1940 | 0.2043 | `poisson` | +0.0316 [+0.0131, +0.0496] | mejora significativa |
| `corners_visita_mas_3.5` | 469 | 0.6888 | 0.6642 | 0.6875 | 0.2476 | 0.2357 | 0.2467 | `poisson` | +0.0246 [+0.0005, +0.0474] | mejora significativa |
| `corners_local_mas_4.5` | 469 | 0.6949 | 0.6666 | 0.7050 | 0.2509 | 0.2373 | 0.2538 | `poisson` | +0.0283 [+0.0070, +0.0478] | mejora significativa |
| `corners_visita_mas_4.5` | 469 | 0.6913 | 0.6670 | 0.7077 | 0.2491 | 0.2374 | 0.2556 | `poisson` | +0.0243 [+0.0003, +0.0487] | mejora significativa |
| `corners_local_mas_5.5` | 469 | 0.6934 | 0.6534 | 0.6756 | 0.2498 | 0.2306 | 0.2406 | `poisson` | +0.0400 [+0.0179, +0.0620] | mejora significativa |
| `corners_visita_mas_5.5` | 469 | 0.6128 | 0.5942 | 0.6301 | 0.2106 | 0.2027 | 0.2149 | `poisson` | +0.0185 [-0.0075, +0.0421] | sin diferencia significativa |

## Calibración

Por deciles de probabilidad predicha, del modelo elegido en cada mercado representativo (`n` = partidos; una buena calibración tiene `p_media` ≈ `frecuencia`).

**goles_mas_2.5** (modelo `poisson`)

| Decil | p media | Frecuencia | n |
|---|---|---|---|
| 4 | 0.3757 | 0.2857 | 14 |
| 5 | 0.4630 | 0.5357 | 280 |
| 6 | 0.5307 | 0.5325 | 169 |
| 7 | 0.6218 | 0.6667 | 6 |
| 8 | 0.7297 | 0.0000 | 1 |

**ambos_marcan** (modelo `poisson`)

| Decil | p media | Frecuencia | n |
|---|---|---|---|
| 4 | 0.3801 | 0.0000 | 1 |
| 5 | 0.4749 | 0.5185 | 135 |
| 6 | 0.5335 | 0.5333 | 330 |
| 7 | 0.6200 | 1.0000 | 3 |
| 8 | 0.7037 | 0.0000 | 1 |

**tarjetas_mas_4.5** (modelo `poisson`)

| Decil | p media | Frecuencia | n |
|---|---|---|---|
| 5 | 0.4821 | 0.5833 | 12 |
| 6 | 0.5667 | 0.6238 | 101 |
| 7 | 0.6484 | 0.6692 | 263 |
| 8 | 0.7312 | 0.7609 | 92 |
| 9 | 0.8326 | 0.0000 | 2 |

**corners_mas_9.5** (modelo `poisson`)

| Decil | p media | Frecuencia | n |
|---|---|---|---|
| 3 | 0.2652 | 0.2500 | 4 |
| 4 | 0.3737 | 0.4906 | 53 |
| 5 | 0.4551 | 0.5164 | 304 |
| 6 | 0.5281 | 0.5143 | 105 |
| 7 | 0.6403 | 0.3333 | 3 |

## Conclusiones

- De 24 mercados evaluados, el modelo elegido mejora de forma significativa a `liga` en 9 y es significativamente peor en 0; en 15 no hay diferencia significativa.
- **goles**: mejora en `goles_local_mas_0.5`, `goles_local_mas_1.5`, `goles_visita_mas_1.5`; sin mejora demostrada en `goles_mas_1.5`, `goles_mas_2.5`, `goles_mas_3.5`, `goles_visita_mas_0.5`, `ambos_marcan`.
- **tarjetas**: mejora en `tarjetas_visita_mas_1.5`; sin mejora demostrada en `tarjetas_mas_3.5`, `tarjetas_mas_4.5`, `tarjetas_mas_5.5`, `tarjetas_local_mas_1.5`, `tarjetas_local_mas_2.5`, `tarjetas_visita_mas_2.5`.
- **corners**: mejora en `corners_local_mas_3.5`, `corners_visita_mas_3.5`, `corners_local_mas_4.5`, `corners_visita_mas_4.5`, `corners_local_mas_5.5`; sin mejora demostrada en `corners_mas_8.5`, `corners_mas_9.5`, `corners_mas_10.5`, `corners_visita_mas_5.5`.
- Se prueban muchos mercados correlacionados (líneas y equipos del mismo partido) con IC al 95 % sin corrección por comparaciones múltiples: una «mejora» aislada debe leerse con cautela, y un patrón consistente entre líneas pesa más.
- «Sin diferencia significativa» no prueba que el modelo sea igual a la referencia: con pocos partidos de prueba el IC es ancho. La conclusión vale para estos datos y este periodo.
- Valor esperado del conteo por equipo (log-verosimilitud frente a `liga`): goles/`poisson`: mejora significativa; goles/`gbm`: sin diferencia significativa; tarjetas/`poisson`: mejora significativa; tarjetas/`gbm`: sin diferencia significativa; corners/`poisson`: mejora significativa; corners/`gbm`: peor.
- Frente a Dixon-Coles (solo los partidos que cubre): `goles_mas_2.5` (n=429): sin diferencia significativa frente a Dixon-Coles (Δ LL -0.0026); `ambos_marcan` (n=429): sin diferencia significativa frente a Dixon-Coles (Δ LL +0.0107).
