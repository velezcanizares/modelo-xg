"""Página «Rendimiento en X» (E14): qué funciona en la cuenta @sense_char.

Lee de Supabase ``posts_x``, ``metricas_x`` y ``cuenta_x`` (migración 004), que llena ``metricas_x.py`` una vez al día.
Cálculos en ``app/x_stats.py``. No depende de la liga elegida.
"""
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datos  # noqa: E402,F401 - deja db_supabase en sys.path
import graficos as gr  # noqa: E402
import x_stats as xs  # noqa: E402

DEFINICIONES = ("**Definiciones:** interacciones = respuestas + reposts + Me gusta + guardados. Tasa de interacción = "
                "interacciones ÷ vistas. Cifras públicas de X, medidas una vez al día (acumuladas); se usa la última "
                f"medición de cada post. Con menos de {xs.MUESTRA_MINIMA} posts por grupo, la comparación es solo "
                "una pista (muestra chica).")


@st.cache_data(ttl=600)
def cargar():
    import db_supabase  # noqa: PLC0415
    return (db_supabase.leer("posts_x"), db_supabase.leer("metricas_x"), db_supabase.leer("cuenta_x"))


def _num(v, d=0):
    return "—" if v is None or v != v else f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _pct(v):
    return "—" if v is None or v != v else _num(v * 100, 1) + " %"


def tabla_comparacion(df, columna, etiquetas, titulo):
    c = xs.comparar(df, columna)
    if len(c) == 0:
        return
    st.markdown(f"**{titulo}**")
    st.dataframe(pd.DataFrame({
        titulo: [etiquetas.get(x, x) for x in c[columna]],
        "Posts": c["n"], "Vistas promedio": [_num(v) for v in c["vistas_prom"]],
        "Mediana": [_num(v) for v in c["vistas_mediana"]], "Tasa de interacción": [_pct(v) for v in c["tasa"]],
        "Nota": ["muestra chica" if m else "" for m in c["muestra_chica"]],
    }), hide_index=True, width="stretch")


def main():
    st.title("Rendimiento en X")
    st.caption("@sense_char · qué posts funcionan y qué aprendemos")
    try:
        posts, metricas, cuenta = cargar()
    except Exception as e:  # noqa: BLE001
        st.error(f"No se pudieron leer las métricas de X: {e}")
        st.info("¿Está creada la migración 004 (posts_x, metricas_x, cuenta_x) en Supabase?")
        st.stop()
    df = xs.preparar(posts, metricas)
    if len(df) == 0:
        st.info("Todavía no hay mediciones guardadas. Se cargan una vez al día con `metricas_x.py`.")
        st.stop()
    k = xs.kpis(df, cuenta)
    medido = max(df["medido"])
    st.caption(f"Última medición: {medido.strftime('%d-%m-%Y')}")
    c = st.columns(5)
    c[0].metric("Seguidores", _num(k["seguidores"]),
                delta=None if k["seguidores_delta"] in (None, 0) else f"{k['seguidores_delta']:+d} desde la 1.ª medición")
    c[1].metric("Posts medidos", k["posts"], help=f"{k['hilos']} hilos y {k['comentarios']} comentarios")
    c[2].metric("Vistas", _num(k["vistas"]))
    c[3].metric("Tasa de interacción", _pct(k["tasa"]))
    c[4].metric("Vistas por hilo", _num(k["vistas_por_hilo"]), help="Suma de vistas de todos los posts de un hilo")

    st.subheader("Lo que aprendemos")
    for frase in xs.aprendizajes(df):
        st.markdown(f"- {frase}")

    izq, der = st.columns(2)
    with izq:
        st.subheader("Vistas por posición en el hilo")
        ca = xs.caida_en_hilo(df)
        if len(ca):
            fig = go.Figure(go.Bar(x=[("Primer post" if p == 0 else f"{p}/5") for p in ca["posicion"]],
                                   y=ca["vistas_prom"], marker_color=gr.ACENTO,
                                   text=[_num(v) for v in ca["vistas_prom"]], textposition="outside"))
            gr._base(fig, 300)  # noqa: SLF001
            fig.update_yaxes(title="Vistas promedio")
            st.plotly_chart(fig, width="stretch", key="x_caida")
    with der:
        st.subheader("Vistas nuevas por día")
        vd = xs.vistas_por_dia(df)
        fig = go.Figure(go.Bar(x=[d.strftime("%d-%m") for d in vd["medido"]], y=vd["vistas_nuevas"],
                               marker_color=gr.ACENTO))
        gr._base(fig, 300)  # noqa: SLF001
        fig.update_yaxes(title="Vistas")
        st.plotly_chart(fig, width="stretch", key="x_dias")
        if len(vd) < 2:
            st.caption("Con una sola medición, todas las vistas caen el mismo día; desde mañana se ve el día a día.")

    st.subheader("Comparaciones")
    a, b = st.columns(2)
    with a:
        tabla_comparacion(df, "tipo", xs.TIPOS, "Tipo")
        tabla_comparacion(df, "serie", xs.SERIES, "Serie")
    with b:
        d2 = df.assign(con_imagen=df["imagenes"].gt(0).map({True: "Con imagen", False: "Sin imagen"}))
        tabla_comparacion(d2, "con_imagen", {}, "Imagen")
        tabla_comparacion(df.assign(hora_txt=df["hora"].map(lambda h: f"{int(h):02d}:00")), "hora_txt", {}, "Hora")

    st.subheader("Todos los posts")
    u = xs.ultima(df)
    st.dataframe(pd.DataFrame({
        "Publicado": u["publicado"].dt.strftime("%d-%m %H:%M"), "Tipo": u["tipo"].map(xs.TIPOS),
        "Tema": u["tema"].fillna("—"), "Texto": u["texto"].str.slice(0, 90), "Vistas": u["vistas"],
        "Respuestas": u["respuestas"], "Reposts": u["reposts"], "Me gusta": u["likes"], "Guardados": u["guardados"],
        "Tasa": [_pct(v) for v in u["tasa"]], "Enlace": u["url"],
    }), hide_index=True, width="stretch",
        column_config={"Enlace": st.column_config.LinkColumn("Enlace", display_text="ver")})
    if len(cuenta) > 1:
        st.subheader("Seguidores")
        c2 = cuenta.sort_values("medido")
        st.line_chart(c2.set_index("medido")["seguidores"])
    st.divider()
    st.caption(DEFINICIONES)


main()
