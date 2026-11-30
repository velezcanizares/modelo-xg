"""Punto de entrada de la app (E10, S21): navegación entre Tendencias, Equipos, Jugadores y Posiciones (E11).

E12: selector de liga en la barra lateral; todas las páginas leen la liga elegida (``datos.liga_actual``).
Se ejecuta con ``streamlit run app/app.py`` desde la raíz del repo.
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datos  # noqa: E402

st.set_page_config(page_title="Modelo XG · Estadísticas", layout="wide")

try:
    ligas = datos.cargar_ligas()
except Exception:  # noqa: BLE001 - sin base, la página mostrará el error
    ligas = datos.LIGAS_RESPALDO
codigos = [x["codigo"] for x in ligas]
nombres = {x["codigo"]: f"{x.get('pais') or ''} · {x['nombre']}".strip(" ·") for x in ligas}
if st.session_state.get("liga") not in codigos:
    st.session_state["liga"] = datos.LIGA_POR_DEFECTO if datos.LIGA_POR_DEFECTO in codigos else codigos[0]


def _cambio_de_liga():
    """Al cambiar de liga se reinician los filtros de las páginas (temporadas, jornadas y equipos cambian)."""
    for k in list(st.session_state):
        if k != "liga":
            del st.session_state[k]


st.sidebar.selectbox("Liga", codigos, format_func=lambda c: nombres.get(c, c), key="liga",
                     on_change=_cambio_de_liga)

pagina = st.navigation([
    st.Page("pagina_tendencias.py", title="Tendencias", url_path="tendencias", default=True),
    st.Page("pagina_equipos.py", title="Equipos", url_path="equipos"),
    st.Page("pagina_jugadores.py", title="Jugadores", url_path="jugadores"),
    st.Page("pagina_posiciones.py", title="Posiciones", url_path="posiciones"),
])
pagina.run()
