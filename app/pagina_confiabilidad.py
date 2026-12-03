"""Página Confiabilidad del modelo (M6, S17): resultados de la validación walk-forward y calibración.

La carga ``app/app.py`` con ``st.navigation``. Lógica pura en ``app/modelo_app.py``.
"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datos  # noqa: E402
import graficos as gr  # noqa: E402
import modelo_app as ma  # noqa: E402

COMO_LEERLA = ("**Cómo leer la calibración:** los partidos se ordenan por la probabilidad que dio el modelo y se "
               "agrupan en bins. Cada punto compara la probabilidad media predicha (eje horizontal) con la "
               "frecuencia con que el evento ocurrió (eje vertical). Sobre la diagonal punteada el modelo está "
               "bien calibrado; por encima, subestima; por debajo, sobreestima. `liga` es la referencia: el "
               "promedio de la liga. Un mercado es «mejor que el promedio» solo si el modelo mejora a `liga` y a "
               "`liga_condicion` (promedio separado por local y visita) con intervalo de confianza 95 % que "
               "excluye el cero.")


def main():
    st.title("¿Qué tan bueno es el modelo?")
    if datos.liga_actual() != datos.LIGA_POR_DEFECTO:
        st.info(ma.AVISO_LIGA)
        st.stop()
    try:
        with st.spinner("Cargando datos de Supabase…"):
            validacion, calibracion = datos.cargar_validacion(), datos.cargar_calibracion()
    except Exception as e:  # noqa: BLE001
        st.error(f"No se pudieron leer los datos de Supabase: {e}")
        st.stop()
    if len(validacion) == 0:
        st.info(f"{ma.SIN_PRONOSTICOS}: la validación del modelo aún no se ha publicado.")
        st.stop()
    periodo = validacion["periodo"].dropna().iloc[0] if validacion["periodo"].notna().any() else "—"
    st.markdown(f"**Periodo validado:** {periodo} · **partidos por mercado:** hasta "
                f"{int(validacion['n'].max())} · **generado:** {ma.hora_chile(validacion['generado'].max())} "
                "(hora de Chile)")
    n_ok = sum(ma.es_confiable(a, b) for a, b in zip(validacion["veredicto_liga"],
                                                     validacion["veredicto_liga_condicion"]))
    st.caption(f"{datos.nombre_liga()} · {n_ok} de {len(validacion)} mercados mejoran a las dos referencias.")

    tabla = ma.tabla_validacion(validacion)
    sty = tabla.style.apply(
        lambda f: ["background-color: #e6eef8; font-weight: 700" if f["Mejor que el promedio"] == ma.VEREDICTO_CONFIABLE
                   else ""] * len(f), axis=1)
    st.dataframe(sty, hide_index=True, width="stretch", height=35 * (len(tabla) + 1) + 3)
    st.caption("Δ = log loss de la referencia − log loss del modelo elegido: positivo = el modelo es mejor. "
               "En azul, los mercados mejores que el promedio. Si gana una referencia, no hay mejora.")

    st.subheader("Calibración por mercado")
    slugs = [m for m in ma.MERCADOS if m in set(validacion["mercado"])] + \
            [m for m in validacion["mercado"] if m not in ma.MERCADOS]
    etiquetas = {ma.etiqueta_mercado(m): m for m in slugs}
    elegida = st.selectbox("Mercado", list(etiquetas), key="conf_mercado")
    slug = etiquetas[elegida]
    cal = calibracion[calibracion["mercado"] == slug] if len(calibracion) else calibracion
    if len(cal) == 0:
        st.info("Este mercado no tiene calibración cargada.")
    else:
        st.plotly_chart(gr.calibracion_curva(cal), width="stretch", key=f"conf_curva_{slug}")
        det = cal.sort_values(["modelo", "bin"])
        df = pd.DataFrame({"Modelo": det["modelo"], "Bin": det["bin"].astype(int),
                           "p media": det["p_media"], "Frecuencia": det["frecuencia"],
                           "n": det["n"].astype(int)})
        sty = df.style.format({"p media": lambda v: f"{v:.3f}".replace(".", ","),
                               "Frecuencia": lambda v: f"{v:.3f}".replace(".", ",")})
        st.dataframe(sty, hide_index=True, width="stretch", height=35 * (len(df) + 1) + 3)
    st.markdown(COMO_LEERLA)
    st.markdown(f"Informe completo de la validación: [docs/modelo/validacion.md]({ma.INFORME_URL})")


main()
