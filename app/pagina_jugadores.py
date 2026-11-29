"""Página Jugadores (E11): goleadores, asistidores y tarjetas por jugador, con su minuto.

La carga ``app/app.py`` con ``st.navigation``. Cálculos en ``app/jugadores_stats.py``.
"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datos  # noqa: E402
import equipos_stats as eqs  # noqa: E402
import estadisticas as est  # noqa: E402
import graficos as gr  # noqa: E402
import jugadores_stats as js  # noqa: E402
import posiciones as pos  # noqa: E402

TODOS, PRIMEROS = "Todos los equipos", f"Los {pos.TOP_POR_DEFECTO} primeros de la tabla"
TOP_N = 10
DEFINICIONES = ("**Definiciones:** goles, asistencias, penales, tiros y minutos salen de las planillas de "
                "jugadores de FBref (`jugadores_partido`); tarjetas y su minuto, de `eventos_partido` "
                "(amarilla + segunda amarilla + roja). Se excluyen los partidos ADJ. PJ = partidos con "
                "minutos. Un jugador que cambió de club aparece una vez por club. Los rankings incluyen los "
                f"empates del puesto {TOP_N}. «{PRIMEROS}» = los de la tabla de posiciones al cierre de la "
                "jornada «hasta».")


def _error(e):
    st.error(f"No se pudieron leer los datos de Supabase: {e}")
    st.stop()


def filtros(partidos, calendario):
    temporadas = sorted(int(t) for t in partidos["temporada"].unique())
    c1, c2, c3 = st.columns([1, 1.6, 2])
    temp = c1.selectbox("Temporada", temporadas, index=len(temporadas) - 1, key="ju_temporada")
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
    tab = pos.tabla(partidos, calendario, temp, hasta)
    opciones = [TODOS, PRIMEROS] + sorted(tab["equipo"])
    alcance = c3.selectbox("Equipos", opciones, key="ju_alcance")
    if alcance == TODOS:
        equipos = None
    elif alcance == PRIMEROS:
        equipos = pos.primeros(tab)
    else:
        equipos = [alcance]
    return temp, desde, hasta, alcance, equipos


def tabla_en_expander(df):
    with st.expander("Ver tabla de datos"):
        st.dataframe(df, hide_index=True, width="stretch")


def seccion_ranking(rank, columna, etiqueta, clave):
    t = js.top(rank, columna, TOP_N)
    if len(t) == 0:
        st.info(f"No hay {etiqueta.lower()} en esta selección.")
        return
    st.plotly_chart(gr.ranking_jugadores_barras(t, columna, etiqueta), width="stretch", key=clave)
    tabla_en_expander(pd.DataFrame({
        "Jugador": t["jugador"], "Equipo": t["equipo"], etiqueta: t[columna], "PJ": t["pj"],
        "Minutos": t["minutos"], "Goles": t["goles"], "Asistencias": t["asistencias"],
        "Penales": t["penales"], "Tiros al arco": t["tiros_al_arco"],
        "Goles por 90": [est.fmt_num(v, 2) if v is not None else "—" for v in t["goles_90"]],
    }))


def seccion_tarjetas(ev_sel, equipos, temp):
    tarj = js.tarjetas(ev_sel, equipos)
    if len(tarj) == 0:
        st.info("No hay tarjetas con jugador en esta selección.")
        return
    t = js.top(tarj, "total", TOP_N)
    st.plotly_chart(gr.ranking_jugadores_barras(t, "total", "Tarjetas"), width="stretch", key="tarjetas")
    st.dataframe(pd.DataFrame({
        "Jugador": t["jugador"], "Equipo": t["equipo"], "Amarillas": t["amarillas"],
        "2.ª amarilla": t["segundas_amarillas"], "Rojas": t["rojas"], "Total": t["total"],
        **{f"{x}'": t[x] for x in est.TRAMOS},
        "Tramo más frecuente": [f"{x}'" if x else "—" for x in t["tramo_frecuente"]],
    }), hide_index=True, width="stretch")
    st.subheader("¿En qué minuto ve las tarjetas?")
    nombres = [f"{j} · {e}" for j, e in zip(tarj["jugador"], tarj["equipo"])]
    elegido = st.selectbox("Jugador", nombres, key="ju_jugador")
    fila = tarj.iloc[nombres.index(elegido)]
    pct = js.minutos_tarjetas_jugador(ev_sel, fila["jugador"], fila["equipo"])
    liga = eqs.minutos_tarjetas(ev_sel)
    st.plotly_chart(gr.minutos_tarjetas_barras(pct, liga, fila["jugador"], nombre_ref=f"Liga {temp}"),
                    width="stretch", key="tarjetas_minuto")
    st.caption(f"{fila['jugador']}: {int(fila['total'])} tarjetas en la selección. El trazo punteado es el "
               f"reparto de todas las tarjetas de la liga en la misma selección. Muestra chica: con pocas "
               "tarjetas, cada una mueve mucho el %.")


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
    st.caption("Primera División de Chile · goleadores, asistidores y tarjetas")
    temp, desde, hasta, alcance, equipos = filtros(partidos, calendario)
    try:
        jug = datos.cargar_jugadores(temp)
        eventos = datos.cargar_eventos()
    except Exception as e:  # noqa: BLE001
        _error(e)
    sel = est.filtrar(jug, temp, desde, hasta) if len(jug) else jug
    jugados = est.filtrar(est.preparar(partidos, calendario), temp, desde, hasta)
    ev_sel = eqs.eventos_de(eventos, jugados)
    st.caption(f"{alcance} · {temp} · {len(jugados)} partidos")
    if jug.attrs.get("sin_cruce"):
        st.caption(f"⚠ {jug.attrs['sin_cruce']} filas de planillas de {temp} no cruzan con un partido jugado "
                   "(adjudicado en mesa o equipo fuera del catálogo) y no se cuentan.")
    rank = js.ranking(sel, equipos) if len(sel) else pd.DataFrame(columns=js.COLUMNAS_RANKING)
    if len(sel) == 0:
        st.info("Todavía no hay planillas de jugadores cargadas para esta temporada (tabla jugadores_partido).")
    g, a, ga, t = st.tabs(["Goleadores", "Asistidores", "Goles + asistencias", "Tarjetas"])
    with g:
        seccion_ranking(rank, "goles", "Goles", "goleadores")
    with a:
        seccion_ranking(rank, "asistencias", "Asistencias", "asistidores")
    with ga:
        seccion_ranking(rank, "goles_asist", "Goles + asistencias", "goles_asist")
    with t:
        seccion_tarjetas(ev_sel, equipos, temp)
    st.divider()
    st.caption(DEFINICIONES)


main()
