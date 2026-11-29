"""Tendencias de la liga (E2b, S9 y S11-S13). Se ejecuta con ``streamlit run app/app.py``."""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datos  # noqa: E402
import estadisticas as est  # noqa: E402
import graficos as gr  # noqa: E402

st.set_page_config(page_title="Tendencias de la liga · Modelo XG", layout="wide")

VENTANAS = {"Últimos 5": "ultimos_5", "Últimos 10": "ultimos_10",
            "Ponderada por recencia": "ponderada"}
LINEAS = {"Más de 1,5": 1.5, "Más de 2,5": 2.5, "Más de 3,5": 3.5}
AVISO_JORNADAS = "Jornadas disponibles desde 2024"
FUENTE = ("**Fuente:** base Supabase del proyecto (FBref y football-data). Todos los porcentajes se "
          "calculan sobre partidos jugados; los partidos adjudicados en mesa se excluyen. "
          "Histórico = temporadas anteriores a la elegida. «6+» agrupa 6 o más goles.")


# ---------- utilidades ----------
def pct(v, d=1):
    return "—" if v is None else f"{est.fmt_num(v, d)}%"


def delta_pp(valor, ref):
    """Texto del delta en pp (``None`` si no hay histórico)."""
    d = est.delta(valor, ref)
    if d is None:
        return None
    return f"{'+' if round(d, 1) > 0 else ''}{est.fmt_num(d, 1)} pp"


def metrica(etiqueta, valor, ref, n, temp, hist):
    """Métrica grande (delta en pp) y bajada con histórico y n, como el boceto."""
    st.metric(etiqueta, pct(valor), delta=delta_pp(valor, ref), delta_color="off")
    if len(hist):
        a, b = int(hist["temporada"].min()), int(hist["temporada"].max())
        rango = f"{a}" if a == b else f"{a}–{b}"
        ref_txt = f"frente al histórico {rango} ({est.fmt_num(ref)} %)"
    else:
        ref_txt = "sin histórico para comparar"
    st.caption(f"{ref_txt} · {temp} · n = {n} partidos")


def segmentado(etiqueta, opciones, defecto):
    """Control segmentado que nunca queda vacío."""
    v = st.segmented_control(etiqueta, list(opciones), default=defecto, key=etiqueta)
    return v if v is not None else defecto


def tabla(df: pd.DataFrame):
    with st.expander("Ver tabla de datos"):
        st.dataframe(df, hide_index=True, width="stretch")


def fmt_df(df, columnas: dict, dec: dict | None = None) -> pd.DataFrame:
    """Renombra columnas y formatea números con coma decimal."""
    dec = dec or {}
    out = pd.DataFrame()
    for c, nombre in columnas.items():
        out[nombre] = [est.fmt_num(v, dec[c]) for v in df[c]] if c in dec else list(df[c])
    return out


# ---------- carga y filtros ----------
def cargar_datos() -> pd.DataFrame:
    try:
        with st.spinner("Cargando datos de Supabase…"):
            return datos.cargar()
    except Exception as e:  # noqa: BLE001 - se muestra explicado, sin traceback
        st.error(f"No se pudieron leer los datos de Supabase: {e}")
        st.info("Revisa que SUPABASE_URL y SUPABASE_KEY (la clave publishable) estén en "
                "`.streamlit/secrets.toml` o en las variables de entorno, y que la base responda.")
        st.stop()


def encabezado(temp_df: pd.DataFrame, temp: int):
    izq, der = st.columns([3, 2])
    with izq:
        st.title("Tendencias de la liga")
        st.caption("Primera División de Chile · goles y localía")
    with der:
        fecha = temp_df["fecha"].max()
        txt = fecha.strftime("%d-%m-%Y") if pd.notna(fecha) else "—"
        n = f"{len(temp_df):,}".replace(",", ".")
        st.markdown(f"<p style='text-align:right;color:#556070;margin-top:2.2rem'>"
                    f"Datos hasta el {txt} · {n} partidos</p>", unsafe_allow_html=True)


def filtros(df: pd.DataFrame):
    temporadas = sorted(int(t) for t in df["temporada"].unique())
    c1, c2, c3, c4 = st.columns([1, 1.6, 1.6, 2.2])
    temp = c1.selectbox("Temporada", temporadas, index=len(temporadas) - 1)
    temp_df = df[df["temporada"] == temp]
    jornadas = sorted(int(j) for j in temp_df["jornada"].dropna().unique())
    with c2:
        st.markdown("**Jornadas**")
        a, b = st.columns(2)
        if jornadas:
            desde = a.number_input("Desde", min_value=jornadas[0], max_value=jornadas[-1],
                                   value=jornadas[0], step=1, key=f"desde_{temp}")
            hasta = b.number_input("Hasta", min_value=jornadas[0], max_value=jornadas[-1],
                                   value=jornadas[-1], step=1, key=f"hasta_{temp}")
        else:
            a.number_input("Desde", value=0, disabled=True, key=f"desde_{temp}")
            b.number_input("Hasta", value=0, disabled=True, key=f"hasta_{temp}")
            st.info(AVISO_JORNADAS)
    if jornadas:  # rango completo = sin filtro (conserva partidos sin jornada)
        desde = None if desde == jornadas[0] else int(desde)
        hasta = None if hasta == jornadas[-1] else int(hasta)
    else:
        desde = hasta = None
    equipos = ["Ninguno"] + sorted(set(temp_df["local"]) | set(temp_df["visita"]))
    eq = c3.selectbox("Equipo a resaltar", equipos)
    with c4:
        ventana = segmentado("Ventana de forma", VENTANAS, "Últimos 5")
    return temp, temp_df, desde, hasta, (None if eq == "Ninguno" else eq), VENTANAS[ventana], ventana


# ---------- pestañas ----------
def tab_goles(df, sel, temp, hist, desde, hasta, resaltado, ventana, ventana_txt):
    linea_txt = segmentado("Línea de goles", LINEAS, "Más de 2,5")
    linea = LINEAS[linea_txt]
    l = linea_txt.removeprefix("Más de ")
    izq, der = st.columns([5, 6])
    val = est.pct_mas_de(sel, linea)
    ref = est.pct_mas_de(hist, linea) if len(hist) else None
    por_t = est.por_temporada(df[df["temporada"] <= temp])
    col = {1.5: "pct_mas_1_5", 2.5: "pct_mas_2_5", 3.5: "pct_mas_3_5"}[linea]
    with izq:
        metrica(f"% de partidos con más de {l} goles", val, ref, len(sel), temp, hist)
        st.markdown(f"##### Evolución por temporada · más de {l}")
        st.plotly_chart(gr.evolucion_temporada(por_t, col, ref, f"Más de {l}"),
                        width="stretch", key=f"evo_{col}")
        tabla(fmt_df(por_t, {"temporada": "Temporada", col: "%", "partidos": "Partidos"}, {col: 1}))
        goles_jornada(df, temp, hist, desde, hasta, ventana, ventana_txt)
    with der:
        rank = est.ranking_equipos(sel, linea)
        st.markdown(f"##### Ranking por equipo · más de {l}")
        st.plotly_chart(gr.ranking_equipos(
            rank, "pct_linea", val, f"% más de {l}",
            [("pct_linea_local", "circle", "Como local"), ("pct_linea_visita", "square", "Como visita")],
            resaltado, "Liga"), width="stretch", key=f"rank_{col}")
        tabla(fmt_df(rank, {"equipo": "Equipo", "pj": "PJ", "pct_linea": "% total",
                            "pct_linea_local": "% local", "pct_linea_visita": "% visita"},
                     {"pct_linea": 1, "pct_linea_local": 1, "pct_linea_visita": 1}))


def goles_jornada(df, temp, hist, desde, hasta, ventana, ventana_txt):
    st.markdown(f"##### Goles por jornada {temp}")
    jor = est.por_jornada(est.filtrar(df, temp), ventana)
    if len(jor) == 0:
        st.info(AVISO_JORNADAS)
        return
    if desde is not None:
        jor = jor[jor["jornada"] >= desde]
    if hasta is not None:
        jor = jor[jor["jornada"] <= hasta]
    ref = est.goles_por_partido(hist) if len(hist) else None
    st.plotly_chart(gr.goles_jornada(jor, ref, ventana_txt), width="stretch", key="jornada")
    tabla(fmt_df(jor, {"jornada": "Jornada", "partidos": "Partidos", "goles_pp": "Goles por partido",
                       "forma": "Forma"}, {"goles_pp": 2, "forma": 2}))


def tab_ambos(df, sel, temp, hist, resaltado):
    izq, der = st.columns([5, 6])
    val = est.pct_ambos_marcan(sel)
    ref = est.pct_ambos_marcan(hist) if len(hist) else None
    por_t = est.por_temporada(df[df["temporada"] <= temp])
    with izq:
        metrica("% de partidos con ambos equipos marcando", val, ref, len(sel), temp, hist)
        st.markdown("##### Evolución por temporada · ambos marcan")
        st.plotly_chart(gr.evolucion_temporada(por_t, "pct_ambos_marcan", ref, "Ambos marcan"),
                        width="stretch", key="evo_btts")
        tabla(fmt_df(por_t, {"temporada": "Temporada", "pct_ambos_marcan": "%", "partidos": "Partidos"},
                     {"pct_ambos_marcan": 1}))
    with der:
        rank = est.ranking_equipos(sel, 2.5).sort_values(
            ["pct_ambos_marcan", "equipo"], ascending=[False, True]).reset_index(drop=True)
        st.markdown("##### Ranking por equipo · ambos marcan")
        st.plotly_chart(gr.ranking_equipos(
            rank, "pct_ambos_marcan", val, "% ambos marcan",
            [("pct_valla_invicta", "diamond", "% valla invicta")], resaltado, "Liga"),
            width="stretch", key="rank_btts")
        tabla(fmt_df(rank, {"equipo": "Equipo", "pj": "PJ", "pct_ambos_marcan": "% ambos marcan",
                            "pct_valla_invicta": "% valla invicta"},
                     {"pct_ambos_marcan": 1, "pct_valla_invicta": 1}))


def tab_localia(df, sel, temp, hist):
    res = est.pct_resultados(sel)
    ref = est.pct_resultados(hist) if len(hist) else None
    cols = st.columns(3)
    for c, (k, nombre) in zip(cols, [("L", "victoria local"), ("E", "empate"), ("V", "victoria visita")]):
        with c:
            r = ref[k] if ref else None
            st.metric(f"% {nombre} {temp}", pct(res[k]), delta=delta_pp(res[k], r), delta_color="off")
            st.caption(f"frente al histórico ({est.fmt_num(r)} %)" if r is not None
                       else "sin histórico para comparar")
    n_h = f" · histórico n = {len(hist)} partidos" if len(hist) else ""
    st.caption(f"{temp} · n = {len(sel)} partidos{n_h}")
    por_t = est.por_temporada(df[df["temporada"] <= temp])
    izq, der = st.columns(2)
    with izq:
        st.markdown("##### Resultado por temporada")
        st.plotly_chart(gr.localia_apilada(por_t, ref), width="stretch", key="localia")
        tabla(fmt_df(por_t, {"temporada": "Temporada", "pct_local": "% local",
                             "pct_empate": "% empate", "pct_visita": "% visita"},
                     {"pct_local": 1, "pct_empate": 1, "pct_visita": 1}))
    with der:
        st.markdown("##### Goles por partido: local vs visita")
        st.plotly_chart(gr.goles_local_visita(por_t), width="stretch", key="goles_lv")
        tabla(fmt_df(por_t, {"temporada": "Temporada", "goles_local_pp": "Local",
                             "goles_visita_pp": "Visita"}, {"goles_local_pp": 2, "goles_visita_pp": 2}))


def distribucion(sel, hist, temp):
    st.subheader("Distribución de goles por partido")
    st.caption(f"Porcentaje de partidos según goles totales: {temp} frente al histórico. "
               "Aplica a todos los mercados.")
    d_sel = est.distribucion_goles(sel)
    d_hist = est.distribucion_goles(hist) if len(hist) else None
    st.plotly_chart(gr.distribucion_goles(d_sel, d_hist, str(temp)), width="stretch", key="dist")
    t = d_sel.rename(columns={"goles": "Goles", "pct": f"{temp} %"})
    t[f"{temp} %"] = [est.fmt_num(v) for v in t[f"{temp} %"]]
    if d_hist is not None:
        t["Histórico %"] = [est.fmt_num(v) for v in d_hist["pct"]]
    tabla(t)


# ---------- página ----------
def main():
    df = cargar_datos()
    if len(df) == 0:
        st.warning("No hay partidos jugados en esta selección")
        st.stop()
    # El encabezado va primero visualmente; sus datos dependen de la temporada elegida.
    cab = st.container()
    temp, temp_df, desde, hasta, resaltado, ventana, ventana_txt = filtros(df)
    with cab:
        encabezado(temp_df, temp)
    sel = est.filtrar(df, temp, desde, hasta)
    if len(sel) == 0:
        st.warning("No hay partidos jugados en esta selección")
        st.info("Amplía el rango de jornadas o elige otra temporada.")
        st.stop()
    hist = est.historico(df, temp)
    t1, t2, t3 = st.tabs(["Más/menos goles", "Ambos marcan", "Localía"])
    with t1:
        tab_goles(df, sel, temp, hist, desde, hasta, resaltado, ventana, ventana_txt)
    with t2:
        tab_ambos(df, sel, temp, hist, resaltado)
    with t3:
        tab_localia(df, sel, temp, hist)
    distribucion(sel, hist, temp)
    st.divider()
    st.caption(FUENTE)


main()
