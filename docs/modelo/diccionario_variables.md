# Diccionario de variables del modelo (v1)

Generado por `python -m modelo.diccionario` desde `modelo/variables.py`; no editar a mano.

## Regla anti-fuga

Las variables de un partido con fecha d usan solo partidos con fecha estrictamente anterior a d: nunca el propio partido, ni partidos del mismo día, ni posteriores. Los partidos adjudicados en mesa (ADJ) se excluyen.

## Variables (33)

### `gf_ewm`

- **Definición:** Goles a favor del equipo. Promedio con pesos 0.5 ** (edad / vida_media) (edad 0 = partido previo más reciente con dato; vida media en partidos, por defecto 5) encogido hacia el promedio de la liga anterior a la fecha d con k_shrink partidos ficticios (por defecto 5): (suma(peso*x) + k_shrink*liga) / (suma(peso) + k_shrink).
- **Fuente:** partidos.goles_local / goles_visita
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `gc_ewm`

- **Definición:** Goles en contra del equipo. Promedio con pesos 0.5 ** (edad / vida_media) (edad 0 = partido previo más reciente con dato; vida media en partidos, por defecto 5) encogido hacia el promedio de la liga anterior a la fecha d con k_shrink partidos ficticios (por defecto 5): (suma(peso*x) + k_shrink*liga) / (suma(peso) + k_shrink).
- **Fuente:** partidos.goles_local / goles_visita
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `gf_cond_ewm`

- **Definición:** Goles a favor del equipo. Promedio con pesos 0.5 ** (edad / vida_media) (edad 0 = partido previo más reciente con dato; vida media en partidos, por defecto 5) encogido hacia el promedio de la liga anterior a la fecha d con k_shrink partidos ficticios (por defecto 5): (suma(peso*x) + k_shrink*liga) / (suma(peso) + k_shrink). Usa solo partidos previos del equipo con la misma condición (de local o de visita) que el partido a pronosticar; encoge hacia el promedio de la liga general, no el condicional.
- **Fuente:** partidos.goles_local / goles_visita
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `gc_cond_ewm`

- **Definición:** Goles en contra del equipo. Promedio con pesos 0.5 ** (edad / vida_media) (edad 0 = partido previo más reciente con dato; vida media en partidos, por defecto 5) encogido hacia el promedio de la liga anterior a la fecha d con k_shrink partidos ficticios (por defecto 5): (suma(peso*x) + k_shrink*liga) / (suma(peso) + k_shrink). Usa solo partidos previos del equipo con la misma condición (de local o de visita) que el partido a pronosticar; encoge hacia el promedio de la liga general, no el condicional.
- **Fuente:** partidos.goles_local / goles_visita
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `tarj_ewm`

- **Definición:** Tarjetas propias del equipo. Promedio con pesos 0.5 ** (edad / vida_media) (edad 0 = partido previo más reciente con dato; vida media en partidos, por defecto 5) encogido hacia el promedio de la liga anterior a la fecha d con k_shrink partidos ficticios (por defecto 5): (suma(peso*x) + k_shrink*liga) / (suma(peso) + k_shrink).
- **Fuente:** eventos.tipo (amarilla, segunda_amarilla, roja) por equipo
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `tarj_rival_ewm`

- **Definición:** Tarjetas del rival del equipo. Promedio con pesos 0.5 ** (edad / vida_media) (edad 0 = partido previo más reciente con dato; vida media en partidos, por defecto 5) encogido hacia el promedio de la liga anterior a la fecha d con k_shrink partidos ficticios (por defecto 5): (suma(peso*x) + k_shrink*liga) / (suma(peso) + k_shrink).
- **Fuente:** eventos.tipo (amarilla, segunda_amarilla, roja) del rival
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `corners_ewm`

- **Definición:** Córners a favor del equipo. Promedio con pesos 0.5 ** (edad / vida_media) (edad 0 = partido previo más reciente con dato; vida media en partidos, por defecto 5) encogido hacia el promedio de la liga anterior a la fecha d con k_shrink partidos ficticios (por defecto 5): (suma(peso*x) + k_shrink*liga) / (suma(peso) + k_shrink).
- **Fuente:** estadisticas.corners
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `corners_rival_ewm`

- **Definición:** Córners en contra del equipo. Promedio con pesos 0.5 ** (edad / vida_media) (edad 0 = partido previo más reciente con dato; vida media en partidos, por defecto 5) encogido hacia el promedio de la liga anterior a la fecha d con k_shrink partidos ficticios (por defecto 5): (suma(peso*x) + k_shrink*liga) / (suma(peso) + k_shrink).
- **Fuente:** estadisticas.corners del rival
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `arco_ewm`

- **Definición:** Tiros al arco a favor del equipo. Promedio con pesos 0.5 ** (edad / vida_media) (edad 0 = partido previo más reciente con dato; vida media en partidos, por defecto 5) encogido hacia el promedio de la liga anterior a la fecha d con k_shrink partidos ficticios (por defecto 5): (suma(peso*x) + k_shrink*liga) / (suma(peso) + k_shrink).
- **Fuente:** estadisticas_equipo_partido.tiros_al_arco
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `arco_rival_ewm`

- **Definición:** Tiros al arco en contra del equipo. Promedio con pesos 0.5 ** (edad / vida_media) (edad 0 = partido previo más reciente con dato; vida media en partidos, por defecto 5) encogido hacia el promedio de la liga anterior a la fecha d con k_shrink partidos ficticios (por defecto 5): (suma(peso*x) + k_shrink*liga) / (suma(peso) + k_shrink).
- **Fuente:** estadisticas_equipo_partido.tiros_al_arco del rival
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `faltas_ewm`

- **Definición:** Faltas cometidas del equipo. Promedio con pesos 0.5 ** (edad / vida_media) (edad 0 = partido previo más reciente con dato; vida media en partidos, por defecto 5) encogido hacia el promedio de la liga anterior a la fecha d con k_shrink partidos ficticios (por defecto 5): (suma(peso*x) + k_shrink*liga) / (suma(peso) + k_shrink).
- **Fuente:** estadisticas.faltas
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `faltas_rival_ewm`

- **Definición:** Faltas recibidas del equipo. Promedio con pesos 0.5 ** (edad / vida_media) (edad 0 = partido previo más reciente con dato; vida media en partidos, por defecto 5) encogido hacia el promedio de la liga anterior a la fecha d con k_shrink partidos ficticios (por defecto 5): (suma(peso*x) + k_shrink*liga) / (suma(peso) + k_shrink).
- **Fuente:** estadisticas.faltas del rival
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `riv_gf_ewm`

- **Definición:** La variable gf_ewm del rival, calculada sobre el historial propio del rival (con su propia condición de local o visita) y estrictamente antes de la fecha del partido.
- **Fuente:** partidos.goles_local / goles_visita
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `riv_gc_ewm`

- **Definición:** La variable gc_ewm del rival, calculada sobre el historial propio del rival (con su propia condición de local o visita) y estrictamente antes de la fecha del partido.
- **Fuente:** partidos.goles_local / goles_visita
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `riv_gf_cond_ewm`

- **Definición:** La variable gf_cond_ewm del rival, calculada sobre el historial propio del rival (con su propia condición de local o visita) y estrictamente antes de la fecha del partido.
- **Fuente:** partidos.goles_local / goles_visita
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `riv_gc_cond_ewm`

- **Definición:** La variable gc_cond_ewm del rival, calculada sobre el historial propio del rival (con su propia condición de local o visita) y estrictamente antes de la fecha del partido.
- **Fuente:** partidos.goles_local / goles_visita
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `riv_tarj_ewm`

- **Definición:** La variable tarj_ewm del rival, calculada sobre el historial propio del rival (con su propia condición de local o visita) y estrictamente antes de la fecha del partido.
- **Fuente:** eventos.tipo (amarilla, segunda_amarilla, roja) por equipo
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `riv_tarj_rival_ewm`

- **Definición:** La variable tarj_rival_ewm del rival, calculada sobre el historial propio del rival (con su propia condición de local o visita) y estrictamente antes de la fecha del partido.
- **Fuente:** eventos.tipo (amarilla, segunda_amarilla, roja) del rival
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `riv_corners_ewm`

- **Definición:** La variable corners_ewm del rival, calculada sobre el historial propio del rival (con su propia condición de local o visita) y estrictamente antes de la fecha del partido.
- **Fuente:** estadisticas.corners
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `riv_corners_rival_ewm`

- **Definición:** La variable corners_rival_ewm del rival, calculada sobre el historial propio del rival (con su propia condición de local o visita) y estrictamente antes de la fecha del partido.
- **Fuente:** estadisticas.corners del rival
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `riv_arco_ewm`

- **Definición:** La variable arco_ewm del rival, calculada sobre el historial propio del rival (con su propia condición de local o visita) y estrictamente antes de la fecha del partido.
- **Fuente:** estadisticas_equipo_partido.tiros_al_arco
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `riv_arco_rival_ewm`

- **Definición:** La variable arco_rival_ewm del rival, calculada sobre el historial propio del rival (con su propia condición de local o visita) y estrictamente antes de la fecha del partido.
- **Fuente:** estadisticas_equipo_partido.tiros_al_arco del rival
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `riv_faltas_ewm`

- **Definición:** La variable faltas_ewm del rival, calculada sobre el historial propio del rival (con su propia condición de local o visita) y estrictamente antes de la fecha del partido.
- **Fuente:** estadisticas.faltas
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `riv_faltas_rival_ewm`

- **Definición:** La variable faltas_rival_ewm del rival, calculada sobre el historial propio del rival (con su propia condición de local o visita) y estrictamente antes de la fecha del partido.
- **Fuente:** estadisticas.faltas del rival
- **Momento:** antes del partido
- **Faltantes:** Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin historial con dato el valor es el promedio de la liga anterior a d; si la liga tampoco tiene datos, queda NaN.

### `es_local`

- **Definición:** 1 si el equipo es el local nominal del partido, 0 si es la visita.
- **Fuente:** partidos.local / visita
- **Momento:** antes del partido
- **Faltantes:** Sin faltantes: se conoce al publicarse el fixture.

### `neutral`

- **Definición:** 1 si el partido se juega en cancha neutral, 0 si no.
- **Fuente:** partidos.neutral
- **Momento:** antes del partido
- **Faltantes:** Un valor faltante se trata como 0 (cancha no neutral).

### `dias_descanso`

- **Definición:** Días corridos entre la fecha del partido y el último partido previo del equipo.
- **Fuente:** partidos.fecha
- **Momento:** antes del partido
- **Faltantes:** NaN si el equipo no tiene partidos previos (sin_historial = 1).

### `n_previos_temporada`

- **Definición:** Cantidad de partidos previos del equipo en la misma temporada (fecha < d).
- **Fuente:** partidos.temporada, partidos.fecha
- **Momento:** antes del partido
- **Faltantes:** Sin faltantes: 0 al comienzo de la temporada.

### `liga_goles_pp`

- **Definición:** Promedio de goles por equipo y partido en todas las filas equipo-partido con fecha estrictamente anterior a d.
- **Fuente:** partidos.goles_local / goles_visita
- **Momento:** antes del partido
- **Faltantes:** Las filas sin dato no cuentan. NaN si aún no hay ninguna fila previa con dato (por ejemplo, tarjetas y córners antes de 2024).

### `liga_tarjetas_pp`

- **Definición:** Promedio de tarjetas por equipo y partido en todas las filas equipo-partido con fecha estrictamente anterior a d.
- **Fuente:** eventos.tipo (amarilla, segunda_amarilla, roja) por equipo
- **Momento:** antes del partido
- **Faltantes:** Las filas sin dato no cuentan. NaN si aún no hay ninguna fila previa con dato (por ejemplo, tarjetas y córners antes de 2024).

### `liga_corners_pp`

- **Definición:** Promedio de córners por equipo y partido en todas las filas equipo-partido con fecha estrictamente anterior a d.
- **Fuente:** estadisticas.corners
- **Momento:** antes del partido
- **Faltantes:** Las filas sin dato no cuentan. NaN si aún no hay ninguna fila previa con dato (por ejemplo, tarjetas y córners antes de 2024).

### `arbitro_tarjetas`

- **Definición:** Tarjetas por equipo y partido en partidos previos del árbitro designado, encogidas hacia liga_tarjetas_pp con k_shrink partidos ficticios: (suma(tarjetas previas del árbitro) + k_shrink*liga_tarjetas_pp) / (n_previos + k_shrink). Sin ponderación por recencia.
- **Fuente:** calendario.arbitro; eventos.tipo (amarilla, segunda_amarilla, roja)
- **Momento:** antes del partido
- **Faltantes:** Sin árbitro designado, o sin partidos previos del árbitro, toma el valor de liga_tarjetas_pp. Las filas previas sin dato de tarjetas no cuentan.

### `sin_historial`

- **Definición:** 1 si el equipo no tiene partidos previos (fecha < d); en ese caso las variables del equipo toman el promedio de la liga.
- **Fuente:** partidos.fecha
- **Momento:** antes del partido
- **Faltantes:** Sin faltantes.

## Variables excluidas en v1

- **Clima:** Los datos de clima son observados después del partido, no pronosticados; usarlos filtraría información que no se tiene antes del partido.
- **Alineaciones:** Las alineaciones no se conocen con suficiente anticipación; se publican poco antes del partido y no hay histórico de alineaciones anunciadas.
- **Historial directo:** El historial directo entre ambos equipos tiene muestra muy chica (pocos partidos por pareja) y aporta más ruido que señal.
