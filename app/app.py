"""Punto de entrada de la app (E10, S21): navegación entre Tendencias, Previa del partido (E7), Equipos, Jugadores, Posiciones (E11), Pronósticos y Confiabilidad del modelo (M6).

E12: selector de liga en la barra lateral; todas las páginas leen la liga elegida (``datos.liga_actual``).
Se ejecuta con ``streamlit run app/app.py`` desde la raíz del repo.
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parent.parent))  # actualizar.py y bajar_espn.py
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



# ---------------------------------------------------------------- E13: botón «Actualizar datos»
def _hora_chile(valor) -> str:
    import pandas as pd  # noqa: PLC0415
    t = pd.to_datetime(valor, utc=True, errors="coerce")
    return "—" if pd.isna(t) else t.tz_convert("America/Santiago").strftime("%d-%m-%Y %H:%M")


def seccion_actualizar():
    """Última actualización y botón que trae de ESPN los partidos nuevos de todas las ligas."""
    import actualizar  # noqa: PLC0415 - módulo de la raíz del repo
    import db_supabase  # noqa: PLC0415
    st.sidebar.divider()
    try:
        ultima = actualizar.ultima_corrida(db_supabase)
    except Exception:  # noqa: BLE001
        ultima = None
    if ultima:
        estados = {"ok": "correcta", "error": "con errores", "en_curso": "en curso"}
        st.sidebar.caption(f"Última actualización: {_hora_chile(ultima.get('inicio'))} "
                           f"({estados.get(ultima.get('estado'), ultima.get('estado'))}). "
                           "Automáticas: lunes y jueves 00:00, sábado 20:00 (hora de Chile).")
    if not st.sidebar.button("Actualizar datos", width="stretch",
                             help="Trae de ESPN los partidos nuevos de todas las ligas (tarda cerca de 1 minuto)."):
        return
    if not db_supabase.puede_escribir():
        st.sidebar.error("Falta SUPABASE_SECRET_KEY en los secrets de la app: sin ella no se puede escribir.")
        return
    ok, motivo = actualizar.puede_correr(db_supabase)
    if not ok:
        st.sidebar.info(motivo)
        return
    with st.sidebar.status("Actualizando…", expanded=True) as estado:
        resultados = actualizar.actualizar_todo(db_supabase, origen="app", log=st.write)
        con_error = [r for r in resultados if "error" in r]
        estado.update(label="Actualización con errores" if con_error else "Datos actualizados",
                      state="error" if con_error else "complete", expanded=bool(con_error))
    st.cache_data.clear()
    if not con_error:
        st.rerun()


seccion_actualizar()

import redes  # noqa: E402

st.markdown(redes.html_redes(), unsafe_allow_html=True)  # X y LinkedIn, arriba de cada página

pagina = st.navigation([
    st.Page("pagina_tendencias.py", title="Tendencias", url_path="tendencias", default=True),
    st.Page("pagina_previa.py", title="Previa del partido", url_path="previa"),
    st.Page("pagina_equipos.py", title="Equipos", url_path="equipos"),
    st.Page("pagina_jugadores.py", title="Jugadores", url_path="jugadores"),
    st.Page("pagina_posiciones.py", title="Posiciones", url_path="posiciones"),
    st.Page("pagina_pronosticos.py", title="Pronósticos", url_path="pronosticos"),
    st.Page("pagina_confiabilidad.py", title="Confiabilidad del modelo", url_path="confiabilidad"),
])
pagina.run()
