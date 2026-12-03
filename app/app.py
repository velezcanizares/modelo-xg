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


EN_CURSO_APP = "Ya hay una actualización en curso; los datos se refrescan solos al terminar."


@st.cache_resource
def _candado_actualizar():
    """E14 (S30): candado único por servidor de Streamlit, compartido por todas las sesiones."""
    import threading  # noqa: PLC0415
    return threading.Lock()


def _marcar_actualizando():
    # Corre antes de volver a dibujar: el botón sale deshabilitado. Un botón deshabilitado devuelve False, así
    # que el pedido queda en su propia clave.
    st.session_state["actualizando_datos"] = True
    st.session_state["actualizar_pedido"] = True


def _correr_actualizacion(actualizar, db_supabase) -> tuple[str, str]:
    """Corre la actualización de esta sesión y devuelve el aviso (tipo, texto) a mostrar después."""
    candado = _candado_actualizar()
    if not candado.acquire(blocking=False):  # otra sesión de este servidor ya está actualizando
        return "info", EN_CURSO_APP
    try:
        if not db_supabase.puede_escribir():
            return "error", "Falta SUPABASE_SECRET_KEY en los secrets de la app: sin ella no se puede escribir."
        with st.sidebar.status("Actualizando…", expanded=True) as estado:
            try:
                resultados = actualizar.actualizar_todo(db_supabase, origen="app", log=st.write)
            except Exception as e:  # noqa: BLE001 - sin traceback en la app (S12)
                estado.update(label="Actualización con errores", state="error")
                return "error", f"No se pudo actualizar: {e}"
            rechazada = next((r["rechazada"] for r in resultados if "rechazada" in r), None)
            if rechazada:  # la base no concedió la reserva: no se escribió nada
                estado.update(label="Sin actualizar", state="complete", expanded=False)
                return "info", rechazada
            con_error = [r for r in resultados if "error" in r]
            estado.update(label="Actualización con errores" if con_error else "Datos actualizados",
                          state="error" if con_error else "complete", expanded=bool(con_error))
        st.cache_data.clear()
        if con_error:
            return "warning", f"Actualización con errores: {actualizar.resumen_texto(con_error)}"
        return "success", "Datos actualizados."
    finally:
        candado.release()


def seccion_actualizar():
    """Última actualización y botón que trae de ESPN los partidos nuevos de todas las ligas.

    E14 (S30): un candado por servidor responde enseguida a un segundo clic de cualquier sesión; el botón queda
    deshabilitado mientras corre la actualización de esta sesión, y la base (``reservar_actualizacion``) decide
    entre servidores y frente a las rutinas.
    """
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
    corriendo = bool(st.session_state.get("actualizando_datos"))
    st.sidebar.button("Actualizar datos", width="stretch", key="boton_actualizar", disabled=corriendo,
                      on_click=_marcar_actualizando,
                      help="Trae de ESPN los partidos nuevos de todas las ligas (tarda cerca de 1 minuto).")
    pulsado = st.session_state.pop("actualizar_pedido", False)
    aviso = st.session_state.pop("aviso_actualizar", None)
    if aviso:
        getattr(st.sidebar, aviso[0])(aviso[1])
    if not pulsado:
        if corriendo:  # no queda ninguna corrida de esta sesión en marcha (p. ej. se interrumpió)
            st.session_state["actualizando_datos"] = False
        return
    try:
        st.session_state["aviso_actualizar"] = _correr_actualizacion(actualizar, db_supabase)
    finally:
        st.session_state["actualizando_datos"] = False
    st.rerun()  # vuelve a dibujar el botón habilitado, con el aviso debajo


seccion_actualizar()

import juego_responsable  # noqa: E402
import redes  # noqa: E402

juego_responsable.aviso(st.sidebar)  # aviso de juego responsable, al pie de la barra lateral en cada página
st.markdown(redes.html_redes(), unsafe_allow_html=True)  # X y LinkedIn, arriba de cada página

pagina = st.navigation([
    st.Page("pagina_tendencias.py", title="Tendencias", url_path="tendencias", default=True),
    st.Page("pagina_previa.py", title="Previa del partido", url_path="previa"),
    st.Page("pagina_equipos.py", title="Equipos", url_path="equipos"),
    st.Page("pagina_jugadores.py", title="Jugadores", url_path="jugadores"),
    st.Page("pagina_posiciones.py", title="Posiciones", url_path="posiciones"),
    st.Page("pagina_pronosticos.py", title="Pronósticos", url_path="pronosticos"),
    st.Page("pagina_confiabilidad.py", title="¿Qué tan bueno es el modelo?", url_path="confiabilidad"),
])
pagina.run()
