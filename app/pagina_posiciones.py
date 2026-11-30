"""Página Posiciones (E11): tabla de posiciones por temporada y hasta una jornada.

La carga ``app/app.py`` con ``st.navigation``. Cálculos en ``app/posiciones.py``.
"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datos  # noqa: E402
import escudos  # noqa: E402
import posiciones as pos  # noqa: E402

SIN_ESCUDO = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGBgAAAABQABpfZFQAAAAABJRU5ErkJggg==")
DEFINICIONES = ("**Definiciones:** victoria 3 puntos, empate 1. Orden: puntos, diferencia de gol y goles a favor. "
                "Los partidos adjudicados en mesa (ADJ) **sí cuentan** aquí, con el marcador registrado. "
                "No se aplican descuentos de puntos por sanciones (la base no los tiene): compara con la "
                "tabla oficial antes de publicar.")


def main():
    try:
        with st.spinner("Cargando datos de Supabase…"):
            partidos, calendario = datos.cargar_partidos(), datos.cargar_calendario()
    except Exception as e:  # noqa: BLE001
        st.error(f"No se pudieron leer los datos de Supabase: {e}")
        st.stop()
    if len(partidos) == 0:
        st.warning("No hay partidos cargados en Supabase.")
        st.stop()
    st.title("Posiciones")
    st.caption(f"{datos.nombre_liga()} · tabla calculada desde los marcadores de la base")
    temporadas = sorted(int(t) for t in partidos["temporada"].unique())
    c1, c2, c3 = st.columns([1, 1, 2])
    temp = c1.selectbox("Temporada", temporadas, index=datos.indice_temporada(temporadas), format_func=datos.etiqueta_temporada, key="pos_temporada")
    completa = pos.tabla(partidos, calendario, temp)
    jornadas = sorted(int(j) for j in pos._con_jornada(partidos[partidos["temporada"] == temp], calendario)  # noqa: SLF001
                      ["jornada"].dropna().unique())
    hasta = None
    if jornadas:
        h = c2.number_input("Hasta la jornada", min_value=jornadas[0], max_value=jornadas[-1],
                            value=jornadas[-1], step=1, key=f"pos_hasta_{temp}")
        hasta = None if h == jornadas[-1] else int(h)
    n_top = c3.slider("Resaltar los primeros", 1, 10, pos.TOP_POR_DEFECTO, key="pos_top")
    tab = completa if hasta is None else pos.tabla(partidos, calendario, temp, hasta)
    if len(tab) == 0:
        st.warning("No hay partidos jugados en esta selección")
        st.stop()
    top = set(pos.primeros(tab, n_top))
    df = pd.DataFrame({
        "Escudo": [escudos.data_uri(e) or SIN_ESCUDO for e in tab["equipo"]],
        "Pos": tab["pos"], "Equipo": tab["equipo"], "PJ": tab["pj"], "G": tab["g"], "E": tab["e"],
        "P": tab["p"], "GF": tab["gf"], "GC": tab["gc"], "DG": tab["dg"], "Pts": tab["pts"],
    })

    def estilos(fila):
        return ["background-color: #e6eef8; font-weight: 700" if fila["Equipo"] in top else ""] * len(fila)

    sty = df.style.apply(estilos, axis=1).format(na_rep="", subset=["Escudo"])
    config = {"Escudo": st.column_config.ImageColumn("", width="small")}
    if all(x == SIN_ESCUDO for x in df["Escudo"]):
        sty = sty.hide(axis="columns", subset=["Escudo"])
        config = {}
    st.dataframe(sty, hide_index=True, width="stretch", height=35 * (len(df) + 1) + 3, column_config=config)
    corte = f"jornada {hasta}" if hasta is not None else "la última jornada cargada"
    st.caption(f"En azul, los {n_top} primeros hasta {corte}.")
    st.divider()
    st.caption(DEFINICIONES)


main()
