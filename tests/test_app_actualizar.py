"""E13: botón «Actualizar datos» de la barra lateral (app/app.py), sin red."""
import sys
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
    yield m
    st.cache_data.clear()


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


def test_respeta_la_espera_entre_corridas(fake_db, monkeypatch):
    fake_db.escribe = True
    import actualizar
    monkeypatch.setattr(actualizar, "puede_correr", lambda db: (False, "Ya hay una actualización en curso."))
    at = _app()
    at.sidebar.button[0].click().run()
    assert fake_db.corridas == []
    assert any("en curso" in i.value for i in at.sidebar.info)
