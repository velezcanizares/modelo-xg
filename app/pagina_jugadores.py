"""Página Jugadores (E11, S19, S25): rankings, tarjetas, ficha del jugador y dependencia goleadora.

La carga ``app/app.py`` con ``st.navigation``. Cálculos en ``app/jugadores_stats.py``.
"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datos  # noqa: E402
import equipos_stats as eqs  # noqa: E402
import escudos  # noqa: E402
import estadisticas as est  # noqa: E402
import graficos as gr  # noqa: E402
import jugadores_stats as js  # noqa: E402
import posiciones as pos  # noqa: E402

TODOS, PRIMEROS = "Todos los equipos", f"Los {pos.TOP_POR_DEFECTO} primeros de la tabla"
TOP_N = 10
MINUTOS_POR_DEFECTO = 270
AVISO_JORNADAS = "Jornadas disponibles desde 2024"
CONDICIONES = {"Todos": "todos", "Local": "local", "Visita": "visita"}
MODOS = {"Totales": "totales", "Por 90'": "por90"}
DEFINICIONES = ("**Definiciones:** goles, asistencias, penales, tiros y minutos salen de las planillas de "
                "jugadores (FBref en Chile, ESPN en las demás ligas; `jugadores_partido`); tarjetas y su minuto, de `eventos_partido` "
                "(amarilla + segunda amarilla + roja). Se excluyen los partidos ADJ. PJ = partidos con "
                "minutos. Por 90' = valor ÷ minutos × 90. El mínimo de minutos aplica a los rankings. "
                "% de partidos con tarjeta = partidos con al menos una tarjeta ÷ PJ. Un jugador que "
                f"cambió de club aparece una vez por club. Los rankings incluyen los empates del puesto "
                f"{TOP_N}. «{PRIMEROS}» = los de la tabla de posiciones al cierre de la jornada «hasta».")


def _error(e):
    st.error(f"No se pudieron leer los datos de Supabase: {e}")
    st.info("Revisa que SUPABASE_URL y SUPABASE_KEY (la clave publishable) estén en "
            "`.streamlit/secrets.toml` o en las variables de entorno, y que la base responda.")
    st.stop()


def segmentado(etiqueta, opciones, defecto, key):
    v = st.segmented_control(etiqueta, list(opciones), default=defecto, key=key)
    return v if v is not None else defecto


def uris(equipos) -> dict:
    return {e: escudos.data_uri(e) for e in set(equipos)}


def filtros(partidos, calendario):
    temporadas = sorted(int(t) for t in partidos["temporada"].unique())
    c1, c2, c3 = st.columns([1, 1.6, 2])
    temp = c1.selectbox("Temporada", temporadas, index=datos.indice_temporada(temporadas), format_func=datos.etiqueta_temporada, key="ju_temporada")
    jornadas = sorted(int(j) for j in est.preparar(partidos[partidos["temporada"] == temp], calendario)
                      ["jornada"].dropna().unique())
    desde = hasta = None
    with c2:
        st.markdown("**Jornadas**")
        a, b = st.columns(2)
        if jornadas:
            d = a.number_input("Desde", min_value=jornadas[0], max_value=jornadas[-1], value=jornadas[0],
                               step=1, key=f"ju_desde_{temp}")
            h = b.number_input("Hasta", min_value=jornadas[0], max_value=jornadas[-1], value=jornadas[-1],
                               step=1, key=f"ju_hasta_{temp}")
            desde = None if d == jornadas[0] else int(d)
            hasta = None if h == jornadas[-1] else int(h)
        else:
            a.number_input("Desde", value=0, disabled=True, key=f"ju_desde_{temp}")
            b.number_input("Hasta", value=0, disabled=True, key=f"ju_hasta_{temp}")
            st.info(AVISO_JORNADAS)
    disponibles = js.equipos_disponibles(partidos, temp)
    alcance = c3.selectbox("Equipos", [TODOS, PRIMEROS] + disponibles, key="ju_alcance")
    if alcance == TODOS:
        equipos = None
    elif alcance == PRIMEROS:
        equipos = pos.primeros(pos.tabla(partidos, calendario, temp, hasta))
    else:
        equipos = [alcance]
    d1, d2, d3 = st.columns([2, 1.4, 2], vertical_alignment="bottom")
    with d1:
        condicion = segmentado("Condición", CONDICIONES, "Todos", "ju_condicion")
    minimo = d2.number_input("Mínimo de minutos", min_value=0, value=MINUTOS_POR_DEFECTO, step=30,
                             key="ju_minimos")
    with d3:
        modo = segmentado("Valores", MODOS, "Totales", "ju_modo")
    return temp, desde, hasta, alcance, equipos, CONDICIONES[condicion], int(minimo), MODOS[modo], disponibles


def tabla_en_expander(df, config=None, titulo="Ver tabla de datos"):
    with st.expander(titulo):
        st.dataframe(df, hide_index=True, width="stretch", column_config=config or {})


def con_escudo(df, equipos, columna="Escudo"):
    """Inserta la columna de escudos (data URI) al inicio; devuelve (df, column_config)."""
    u = uris(equipos)
    if not any(u.values()):
        return df, {}
    df = df.copy()
    df.insert(0, columna, [u[e] for e in equipos])
    return df, {columna: st.column_config.ImageColumn("", width="small")}


def _fmt(v, d):
    return "—" if v is None or v != v else est.fmt_num(v, d)


def seccion_ranking(r, etiqueta, modo, clave):
    t = js.top(r, "valor", TOP_N)
    if len(t) == 0:
        st.info(f"No hay {etiqueta.lower()} en esta selección.")
        return
    por90 = modo == "por90"
    nombre = f"{etiqueta} por 90'" if por90 else etiqueta
    st.plotly_chart(gr.ranking_jugadores_barras(t, "valor", nombre, uris(t["equipo"]), 2 if por90 else 0),
                    width="stretch", key=clave)
    tabla = pd.DataFrame({
        "Jugador": t["jugador"], "Equipo": t["equipo"], nombre: [_fmt(v, 2 if por90 else 0) for v in t["valor"]],
        "PJ": t["pj"], "Minutos": t["minutos"], "Goles": t["goles"], "Asistencias": t["asistencias"],
        "Tiros al arco": t["tiros_al_arco"]})
    tabla, config = con_escudo(tabla, list(t["equipo"]))
    tabla_en_expander(tabla, config)


def seccion_amarillas(tj, modo):
    por90 = modo == "por90"
    col = "amarillas_90" if por90 else "amarillas"
    nombre = "Amarillas por 90'" if por90 else "Amarillas"
    t = js.top(tj.assign(valor=tj[col]), "valor", TOP_N)
    if len(t):
        st.plotly_chart(gr.ranking_jugadores_barras(t, "valor", nombre, uris(t["equipo"]), 2 if por90 else 0),
                        width="stretch", key="tarjetas")
    pct = js.top(tj.assign(valor=tj["pct_con_tarjeta"].fillna(0)), "valor", TOP_N)
    st.markdown("##### % de partidos con tarjeta")
    st.caption("Partidos con al menos una amarilla, segunda amarilla o roja ÷ partidos jugados.")
    if len(pct):
        st.plotly_chart(gr.ranking_jugadores_barras(pct, "valor", "% de partidos con tarjeta",
                                                    uris(pct["equipo"]), 1), width="stretch",
                        key="tarjetas_pct")
    tabla = pd.DataFrame({
        "Jugador": t["jugador"], "Equipo": t["equipo"], "Amarillas": t["amarillas"],
        "Amarillas por 90'": [_fmt(v, 2) for v in t["amarillas_90"]],
        "% partidos con tarjeta": [_fmt(v, 1) for v in t["pct_con_tarjeta"]], "PJ": t["pj"],
        "Minutos": t["minutos"]})
    tabla, config = con_escudo(tabla, list(t["equipo"]))
    tabla_en_expander(tabla, config)


def seccion_tarjetas(sel, ev_sel, equipos, temp, modo, minimo):
    tj = js.tarjetas_jugadores(sel, ev_sel, equipos)
    tj = tj[tj["minutos"] >= minimo]
    tarj = js.tarjetas(ev_sel, equipos)
    hay_tj = len(tj) > 0 and (tj["amarillas"].sum() > 0 or tj["partidos_con_tarjeta"].sum() > 0)
    if not hay_tj and len(tarj) == 0:
        st.info("No hay tarjetas con jugador en esta selección.")
        return
    if hay_tj:
        seccion_amarillas(tj, modo)
    if len(tarj) == 0:
        return
    t2 = js.top(tarj, "total", TOP_N)
    st.markdown("##### Tarjetas por tramo de minutos")
    tabla2 = pd.DataFrame({
        "Jugador": t2["jugador"], "Equipo": t2["equipo"], "Amarillas": t2["amarillas"],
        "2.ª amarilla": t2["segundas_amarillas"], "Rojas": t2["rojas"], "Total": t2["total"],
        **{f"{x}'": t2[x] for x in est.TRAMOS},
        "Tramo más frecuente": [f"{x}'" if x else "—" for x in t2["tramo_frecuente"]]})
    tabla2, config2 = con_escudo(tabla2, list(t2["equipo"]))
    st.dataframe(tabla2, hide_index=True, width="stretch", column_config=config2)
    st.subheader("¿En qué minuto ve las tarjetas?")
    nombres = [f"{j} · {e}" for j, e in zip(tarj["jugador"], tarj["equipo"])]
    elegido = st.selectbox("Jugador", nombres, key="ju_jugador")
    fila = tarj.iloc[nombres.index(elegido)]
    pc = js.minutos_tarjetas_jugador(ev_sel, fila["jugador"], fila["equipo"])
    liga = eqs.minutos_tarjetas(ev_sel)
    st.plotly_chart(gr.minutos_tarjetas_barras(pc, liga, fila["jugador"], nombre_ref=f"Liga {datos.etiqueta_temporada(temp)}"),
                    width="stretch", key="tarjetas_minuto")
    st.caption(f"{fila['jugador']}: {int(fila['total'])} tarjetas en la selección. El trazo punteado es el "
               "reparto de todas las tarjetas de la liga en la misma selección. Muestra chica: con pocas "
               "tarjetas, cada una mueve mucho el %.")


def ficha(sel, ev_sel, equipos):
    st.subheader("Ficha del jugador")
    base = js.ranking(sel, equipos)
    base = base[base["pj"] > 0].sort_values(["jugador", "equipo"])
    if len(base) == 0:
        st.info("No hay jugadores con minutos en esta selección.")
        return
    nombres = [f"{j} · {e}" for j, e in zip(base["jugador"], base["equipo"])]
    elegido = st.selectbox("Jugador", nombres, key="ju_ficha_jugador")
    fila = base.iloc[nombres.index(elegido)]
    tabla, r = js.ficha_jugador(sel, ev_sel, fila["jugador"], fila["equipo"])
    st.caption(f"{fila['jugador']} · {fila['equipo']}: PJ {r['pj']} · Titular en {r['titularidades']} · "
               f"{r['minutos']} minutos · Goles por 90' {_fmt(r['goles_90'], 2)} · "
               f"Partidos con tarjeta {_fmt(r['pct_con_tarjeta'], 1)}{'' if r['pct_con_tarjeta'] is None else ' %'}")
    vista = pd.DataFrame({
        "Fecha": [d.strftime("%d-%m") if pd.notna(d) else "—" for d in tabla["fecha"]],
        "Rival": tabla["rival"], "L/V": tabla["condicion"].str[0].str.upper(), "Minutos": tabla["minutos"],
        "Titular": ["Sí" if v else "No" for v in tabla["titular"]], "Goles": tabla["goles"],
        "Asistencias": tabla["asistencias"], "Tiros": tabla["tiros"], "Al arco": tabla["tiros_al_arco"],
        "Tarjetas": tabla["tarjetas"]})
    vista, config = con_escudo(vista, list(tabla["rival"]), "Escudo rival")
    st.dataframe(vista, hide_index=True, width="stretch", column_config=config)


def dependencia(sel, disponibles):
    st.subheader("Dependencia goleadora")
    equipo = st.selectbox("Equipo", ["Ninguno"] + disponibles, key="ju_dep_equipo")
    if equipo == "Ninguno":
        st.caption("Elige un equipo para ver qué % de sus goles hace cada jugador.")
        return
    dep, total = js.dependencia_goleadora(sel, equipo)
    if total == 0:
        st.info(f"{equipo} no tiene goles de jugadores en esta selección.")
        return
    st.plotly_chart(gr.dependencia_barras(dep, total, equipo), width="stretch", key="dependencia")
    st.caption(f"{equipo}: {total} goles en la selección (sin contar goles en contra). Cada barra es el % de "
               "esos goles que hizo el jugador; entre paréntesis, sus goles.")
    tabla = pd.DataFrame({"Jugador": dep["jugador"], "Goles": dep["goles"],
                          "% de los goles del equipo": [est.fmt_num(v, 1) for v in dep["pct_goles"]]})
    tabla_en_expander(tabla)


def main():
    try:
        with st.spinner("Cargando datos de Supabase…"):
            partidos, calendario = datos.cargar_partidos(), datos.cargar_calendario()
    except Exception as e:  # noqa: BLE001
        _error(e)
    if len(partidos) == 0:
        st.warning("No hay partidos cargados en Supabase.")
        st.stop()
    st.title("Jugadores")
    st.caption(f"{datos.nombre_liga()} · goleadores, asistidores, tarjetas, ficha y dependencia goleadora")
    temp, desde, hasta, alcance, equipos, condicion, minimo, modo, disponibles = filtros(partidos, calendario)
    try:
        jug = datos.cargar_jugadores(temp)
        eventos = datos.cargar_eventos()
    except Exception as e:  # noqa: BLE001
        _error(e)
    if len(jug) == 0:
        st.info("Todavía no hay planillas de jugadores cargadas para esta temporada (tabla jugadores_partido).")
        st.stop()
    sel = js.filtrar_condicion(est.filtrar(jug, temp, desde, hasta), condicion)
    jugados = est.filtrar(est.preparar(partidos, calendario), temp, desde, hasta)
    ev_sel = eqs.eventos_de(eventos, jugados)
    st.caption(f"{alcance} · {datos.etiqueta_temporada(temp)} · {len(jugados)} partidos")
    if jug.attrs.get("sin_cruce"):
        st.caption(f"⚠ {jug.attrs['sin_cruce']} filas de planillas de {datos.etiqueta_temporada(temp)} no cruzan con un partido jugado "
                   "(adjudicado en mesa o equipo fuera del catálogo) y no se cuentan.")
    if len(js.ranking_metrica(sel, "goles", "totales", minimo, equipos)) == 0:
        st.info("No hay datos de jugadores con estos filtros")
        st.caption("Amplía el rango de jornadas, elige otros equipos, quita la condición o baja el mínimo "
                   "de minutos.")
        st.stop()
    etiquetas = [("goles", "Goles", "Goles"), ("asistencias", "Asistencias", "Asistencias"),
                 ("goles_asist", "Goles + asistencias", "Goles + asistencias"), ("tiros", "Tiros", "Tiros"),
                 ("tiros_al_arco", "Tiros al arco", "Tiros al arco")]
    pestanas = st.tabs([e[1] for e in etiquetas] + ["Tarjetas"])
    for tab, (metrica, etiqueta, _) in zip(pestanas, etiquetas):
        with tab:
            seccion_ranking(js.ranking_metrica(sel, metrica, modo, minimo, equipos), etiqueta, modo,
                            f"ranking_{metrica}")
    with pestanas[-1]:
        seccion_tarjetas(sel, ev_sel, equipos, temp, modo, minimo)
    ficha(sel, ev_sel, equipos)
    dependencia(sel, disponibles)
    st.divider()
    st.caption(DEFINICIONES)


main()
