"""E13: botón «Actualizar datos» de la barra lateral (app/app.py), sin red."""
import sys
import threading
import types
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parent.parent
for ruta in (RAIZ / "app", RAIZ, Path(__file__).resolve().parent):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))

from test_app_equipos import _datos  # noqa: E402


@pytest.fixture
def fake_db(monkeypatch):
    tablas = {k: v.assign(liga="CHI") for k, v in _datos().items()}
    tablas["ligas"] = pd.DataFrame([{"codigo": "CHI", "nombre": "Primera División de Chile", "pais": "Chile",
                                     "orden": 1, "temporada_cruzada": False}])
    tablas["actualizaciones"] = pd.DataFrame([{"id": 1, "inicio": "2026-11-30T03:00:00+00:00", "estado": "ok",
                                               "origen": "rutina"}])
    m = types.ModuleType("db_supabase")
    m.escribe, m.corridas = False, []

    def leer(tabla, orden=None, columnas="*", **f):
        df = tablas[tabla].copy()
        for c, v in f.items():
            df = df[df[c] == v]
        return df

    m.leer = leer
    m.puede_escribir = lambda: m.escribe
    monkeypatch.setitem(sys.modules, "db_supabase", m)
    for nombre in ("datos", "estadisticas", "equipos_stats", "graficos", "escudos", "posiciones", "actualizar"):
        monkeypatch.delitem(sys.modules, nombre, raising=False)
    import actualizar
    monkeypatch.setattr(actualizar, "actualizar_todo",
                        lambda db, ligas=None, origen="manual", log=print, hoy=None:
                        m.corridas.append(origen) or [{"liga": "CHI", "temporada": 2026, "nuevos": 1, "malos": []}])
    st.cache_data.clear()
    st.cache_resource.clear()  # candado de la actualización (E14) nuevo en cada prueba
    yield m
    st.cache_data.clear()
    st.cache_resource.clear()


def _app():
    at = AppTest.from_file(str(RAIZ / "app" / "app.py"), default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    return at


def test_muestra_ultima_actualizacion_en_hora_de_chile(fake_db):
    at = _app()
    textos = " ".join(c.value for c in at.sidebar.caption)
    assert "Última actualización: 30-11-2026 00:00 (correcta)" in textos
    assert "lunes y jueves 00:00, sábado 20:00" in textos


def test_sin_clave_secreta_no_escribe(fake_db):
    at = _app()
    at.sidebar.button[0].click().run()
    assert any("SUPABASE_SECRET_KEY" in e.value for e in at.sidebar.error)
    assert fake_db.corridas == []


def test_con_clave_corre_desde_la_app(fake_db, monkeypatch):
    fake_db.escribe = True
    import actualizar
    monkeypatch.setattr(actualizar, "puede_correr", lambda db: (True, ""))
    at = _app()
    at.sidebar.button[0].click().run()
    assert fake_db.corridas == ["app"]


def test_rechazo_de_la_base_muestra_su_motivo(fake_db, monkeypatch):
    """E14 (S30): si la base no concede la reserva, se muestra su motivo (con la hora de Chile) y no se escribe nada."""
    fake_db.escribe = True
    import actualizar
    motivo = "Ya hay una actualización en curso. Empezó el 30-11-2026 08:55 (hora de Chile)."
    monkeypatch.setattr(actualizar, "actualizar_todo", lambda db, ligas=None, origen="manual", log=print, hoy=None:
                        fake_db.corridas.append(origen) or [{"rechazada": motivo}])
    monkeypatch.setattr(actualizar, "puede_correr", lambda *a, **k: pytest.fail("la app ya no pre-consulta"))
    at = _app()
    at.sidebar.button[0].click().run()
    assert not at.exception, at.exception
    assert fake_db.corridas == ["app"]
    assert [i.value for i in at.sidebar.info] == [motivo]
    assert at.sidebar.button[0].disabled is False


def test_segundo_clic_con_el_candado_tomado_responde_sin_consultar(fake_db, monkeypatch):
    """E14 (S30): mientras otra sesión actualiza, un clic responde enseguida y no llama a nada."""
    fake_db.escribe = True
    import actualizar
    dentro, soltar = threading.Event(), threading.Event()

    def lenta(db, ligas=None, origen="manual", log=print, hoy=None):
        fake_db.corridas.append(origen)
        dentro.set()
        soltar.wait(30)
        return [{"liga": "CHI", "temporada": 2026, "nuevos": 0, "malos": []}]

    monkeypatch.setattr(actualizar, "actualizar_todo", lenta)
    sesion_a, sesion_b = _app(), _app()
    hilo = threading.Thread(target=lambda: sesion_a.sidebar.button[0].click().run())
    hilo.start()
    try:
        assert dentro.wait(30)
        fake_db.escribe = None  # si la sesión B llega a preguntar por la clave, la prueba lo nota
        fake_db.puede_escribir = lambda: pytest.fail("con el candado tomado no se consulta nada")
        # AppTest deja un Runtime falso global y lo borra al terminar cada corrida: se repone el de la sesión A,
        # que sigue corriendo en su hilo.
        from streamlit.runtime import Runtime
        runtime_a = Runtime._instance
        try:
            sesion_b.sidebar.button[0].click().run()
        finally:
            Runtime._instance = runtime_a
        assert not sesion_b.exception, sesion_b.exception
        assert [i.value for i in sesion_b.sidebar.info] == [
            "Ya hay una actualización en curso; los datos se refrescan solos al terminar."]
        assert fake_db.corridas == ["app"]
    finally:
        soltar.set()
        hilo.join(60)
    assert not sesion_a.exception, sesion_a.exception
    fake_db.puede_escribir = lambda: True
    sesion_b.sidebar.button[0].click().run()  # con el candado libre vuelve a correr
    assert fake_db.corridas == ["app", "app"]


def test_boton_deshabilitado_mientras_corre_la_de_esta_sesion(fake_db, monkeypatch):
    """E14 (S30): el clic marca la sesión como «actualizando» antes de dibujar el botón, que sale deshabilitado."""
    fake_db.escribe = True
    import actualizar
    durante = []

    def registra(db, ligas=None, origen="manual", log=print, hoy=None):
        durante.append(st.session_state.get("actualizando_datos"))
        return [{"liga": "CHI", "temporada": 2026, "nuevos": 0, "malos": []}]

    monkeypatch.setattr(actualizar, "actualizar_todo", registra)
    at = _app()
    assert at.sidebar.button[0].disabled is False
    at.sidebar.button[0].click().run()
    assert durante == [True]
    assert at.session_state["actualizando_datos"] is False and at.sidebar.button[0].disabled is False
    at.session_state["actualizando_datos"] = True  # una corrida de esta sesión en marcha
    at.run()
    assert at.sidebar.button[0].disabled is True


def test_el_candado_se_suelta_aunque_la_actualizacion_falle(fake_db, monkeypatch):
    fake_db.escribe = True
    import actualizar
    monkeypatch.setattr(actualizar, "actualizar_todo", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("caída")))
    at = _app()
    at.sidebar.button[0].click().run()
    assert not at.exception, at.exception
    assert any("caída" in e.value for e in at.sidebar.error)
    monkeypatch.setattr(actualizar, "actualizar_todo", lambda db, ligas=None, origen="manual", log=print, hoy=None:
                        fake_db.corridas.append(origen) or [{"liga": "CHI", "temporada": 2026, "nuevos": 1}])
    at.sidebar.button[0].click().run()
    assert fake_db.corridas == ["app"] and not at.sidebar.info
