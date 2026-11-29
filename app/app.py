"""Punto de entrada de la app (E10, S21): navegación entre Tendencias, Equipos, Jugadores y Posiciones (E11).

Se ejecuta con ``streamlit run app/app.py`` desde la raíz del repo.
"""
import streamlit as st

st.set_page_config(page_title="Modelo XG · Estadísticas", layout="wide")

pagina = st.navigation([
    st.Page("pagina_tendencias.py", title="Tendencias", url_path="tendencias", default=True),
    st.Page("pagina_equipos.py", title="Equipos", url_path="equipos"),
    st.Page("pagina_jugadores.py", title="Jugadores", url_path="jugadores"),
    st.Page("pagina_posiciones.py", title="Posiciones", url_path="posiciones"),
])
pagina.run()
