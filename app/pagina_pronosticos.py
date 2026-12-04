"""Página Pronósticos (M6, S17): probabilidades del modelo para los partidos por jugar.

La carga ``app/app.py`` con ``st.navigation``. Lógica pura en ``app/modelo_app.py``.
"""
import html
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datos  # noqa: E402
import escudos  # noqa: E402
import juego_responsable as jr  # noqa: E402
import modelo_app as ma  # noqa: E402

CUOTA = ("Cuota justa = 1 ÷ probabilidad, sin margen de casa de apuestas. «↑ mejor que el promedio» = el modelo "
         "mejoró a las referencias `liga` y `liga_condicion` en la validación walk-forward. " + ma.LEYENDA_MEJOR)


def _num(x, dec: int) -> str:
    return "—" if x is None or x != x else f"{x:.{dec}f}".replace(".", ",")


def _cabecera_partido(fila) -> None:
    def equipo(nombre):
        uri = escudos.data_uri(nombre)
        img = f'<img src="{uri}" height="36" style="vertical-align:middle;margin-right:8px">' if uri else ""
        return f"{img}<b>{html.escape(nombre)}</b>"
    st.markdown(f"{equipo(fila['local'])} &nbsp; vs &nbsp; {equipo(fila['visita'])}", unsafe_allow_html=True)
    jornada = "" if pd.isna(fila["jornada"]) else f"Jornada {int(fila['jornada'])} · "
    st.caption(f"{jornada}{fila['fecha']:%d-%m-%Y}")


def _cargar_cuotas() -> pd.DataFrame:
    """Cuotas de referencia; sin tabla o sin datos la página sigue igual, y otro error se avisa."""
    try:
        return datos.cargar_cuotas()
    except Exception as e:  # noqa: BLE001
        st.warning(f"No se pudieron leer las cuotas de referencia: {e}")
        return pd.DataFrame()


def main():
    st.title("Pronósticos")
    st.caption(jr.TEXTO_CORTO)
    if datos.liga_actual() != datos.LIGA_POR_DEFECTO:
        st.info(ma.AVISO_LIGA)
        st.stop()
    try:
        with st.spinner("Cargando datos de Supabase…"):
            pron, validacion = datos.cargar_pronosticos(), datos.cargar_validacion()
    except Exception as e:  # noqa: BLE001
        st.error(f"No se pudieron leer los datos de Supabase: {e}")
        st.stop()
    hoy = pd.Timestamp.now(tz="America/Santiago").tz_localize(None).normalize()
    pron = pron[pron["fecha"] >= hoy] if len(pron) else pron
    if len(pron) == 0:
        st.info(f"{ma.SIN_PRONOSTICOS}. Se generan con `python -m modelo.pronosticar --guardar`.")
        st.stop()
    st.caption(f"{datos.nombre_liga()} · generado el {ma.hora_chile(pron['generado'].max())} (hora de Chile) · "
               f"versión del modelo {pron['version_modelo'].iloc[0]}")
    st.info(ma.DISCLAIMER)
    if len(validacion) == 0:
        st.warning("La validación del modelo aún no está cargada: ningún mercado se marca como «mejor que el promedio».")

    partidos = ma.partidos_disponibles(pron)
    etiqueta = st.selectbox("Partido", list(partidos["etiqueta"]), key="pron_partido")
    fila = partidos[partidos["etiqueta"] == etiqueta].iloc[0]
    _cabecera_partido(fila)
    sel = pron[(pron["fecha"] == fila["fecha"]) & (pron["local"] == fila["local"])
               & (pron["visita"] == fila["visita"])]
    cuotas = ma.cuotas_del_partido(_cargar_cuotas(), fila["fecha"], fila["local"], fila["visita"])

    lam = ma.resumen_lambdas(sel)
    cols = st.columns(3)
    for col, (obj, nombre) in zip(cols, (("goles", "Goles"), ("tarjetas", "Tarjetas"), ("corners", "Córners"))):
        col.metric(f"{nombre} esperados · {fila['local']}", _num(lam[obj]["local"], 2))
        col.metric(f"{nombre} esperados · {fila['visita']}", _num(lam[obj]["visita"], 2))

    solo = st.toggle("Solo mercados mejores que el promedio", key="pron_confiables")
    tabla = ma.tabla_mercados(sel, validacion)
    if solo:
        tabla = ma.solo_confiables(tabla)
        if len(tabla) == 0:
            st.info("Ningún mercado de este partido está marcado como «mejor que el promedio».")
            st.stop()
    con_cuotas = len(cuotas) > 0
    cols_df = {"Mercado": tabla["mercado"], "Probabilidad (%)": tabla["prob_pct"],
               "Cuota justa": tabla["cuota_justa"]}
    if con_cuotas:
        tc = ma.tabla_con_cuotas(tabla, sel, cuotas)
        cols_df.update({"Cuota de mercado": tc["cuota_mercado"],
                        "Casa de la cuota": [ma.nombre_casa(c) if isinstance(c, str) else "—" for c in tc["casa"]],
                        "Prob. mercado sin margen (%)": tc["prob_mercado_pct"],
                        "Diferencia (pp)": tc["diferencia_pp"]})
    cols_df["Mejor que el promedio"] = tabla["veredicto"]
    df = pd.DataFrame(cols_df)
    formatos = {"Probabilidad (%)": lambda v: _num(v, 1), "Cuota justa": lambda v: _num(v, 2),
                "Cuota de mercado": lambda v: _num(v, 2), "Prob. mercado sin margen (%)": lambda v: _num(v, 1),
                "Diferencia (pp)": lambda v: "—" if v is None or v != v else f"{v:+.1f}".replace(".", ",")}
    sty = (df.style
           .apply(lambda f: ["background-color: #e6eef8; font-weight: 700" if f["Mejor que el promedio"] == ma.VEREDICTO_CONFIABLE
                             else ""] * len(f), axis=1)
           .format({k: v for k, v in formatos.items() if k in df.columns}))
    st.dataframe(sty, hide_index=True, width="stretch", height=35 * (len(df) + 1) + 3)
    st.caption(CUOTA)
    if con_cuotas:
        st.caption(ma.texto_cuotas(cuotas))
    jr.aviso()


main()
