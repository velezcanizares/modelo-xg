"""E12: la app lee solo la liga elegida y nombra bien sus temporadas."""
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

LIGAS = pd.DataFrame([
    {"codigo": "CHI", "nombre": "Primera División de Chile", "pais": "Chile", "orden": 1, "temporada_cruzada": False},
    {"codigo": "ENG", "nombre": "Premier League", "pais": "Inglaterra", "orden": 4, "temporada_cruzada": True},
    {"codigo": "ARG", "nombre": "Liga Profesional Argentina", "pais": "Argentina", "orden": 2,
     "temporada_cruzada": False},
])


@pytest.fixture
def fake_db(monkeypatch):
    chi = _datos()
    eng = {k: v.copy() for k, v in _datos().items()}
    for t in eng.values():  # la Premier de prueba: otros nombres y temporada 2025 (2025-26)
        for c in ("local", "visita", "equipo"):
            if c in t:
                t[c] = "ENG " + t[c].astype(str)
        t["temporada"] = 2025
    tablas = {k: pd.concat([chi[k].assign(liga="CHI"), eng[k].assign(liga="ENG")], ignore_index=True)
              for k in chi}
    tablas["ligas"] = LIGAS
    modulo = types.ModuleType("db_supabase")
    modulo.llamadas = []

    def leer(tabla, orden=None, **filtros):
        modulo.llamadas.append((tabla, dict(filtros)))
        df = tablas[tabla].copy()
        for c, v in filtros.items():
            df = df[df[c] == v]
        return df

    modulo.leer = leer
    monkeypatch.setitem(sys.modules, "db_supabase", modulo)
    for nombre in ("datos", "estadisticas", "equipos_stats", "graficos", "escudos", "posiciones", "jugadores_stats"):
        monkeypatch.delitem(sys.modules, nombre, raising=False)
    st.cache_data.clear()
    yield modulo
    st.cache_data.clear()


def _correr(pagina, liga=None):
    at = AppTest.from_file(str(RAIZ / "app" / pagina), default_timeout=60)
    if liga:
        at.session_state["liga"] = liga
    at.run()
    assert not at.exception, at.exception
    return at


def test_posiciones_de_la_liga_elegida(fake_db):
    at = _correr("pagina_posiciones.py", "ENG")
    assert any("Premier League" in c.value for c in at.caption)
    assert at.selectbox(key="pos_temporada").value == 2025
    assert "2025-26" in at.selectbox(key="pos_temporada").options
    lecturas = [f for t, f in fake_db.llamadas if t == "partidos"]
    assert lecturas and all(f.get("liga") == "ENG" for f in lecturas)


def test_chile_por_defecto(fake_db):
    at = _correr("pagina_posiciones.py")
    assert any("Primera División de Chile" in c.value for c in at.caption)
    assert all(f.get("liga") == "CHI" for t, f in fake_db.llamadas if t == "partidos")


def test_equipos_y_jugadores_en_otra_liga(fake_db):
    at = _correr("pagina_equipos.py", "ENG")
    assert any("Premier League" in c.value for c in at.caption)
    leidas = {t for t, f in fake_db.llamadas if f.get("liga") == "ENG"}
    assert {"partidos", "estadisticas_equipo_partido", "eventos_partido"} <= leidas
    assert not any(f.get("liga") == "CHI" for t, f in fake_db.llamadas if t != "ligas")


def test_app_con_selector(fake_db):
    at = AppTest.from_file(str(RAIZ / "app" / "app.py"), default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    sel = at.sidebar.selectbox(key="liga")
    assert sel.value == "CHI" and set(sel.options) >= {"Chile · Primera División de Chile",
                                                       "Inglaterra · Premier League"}


def test_etiquetas_de_temporada(fake_db):
    import datos
    assert datos.etiqueta_temporada(2025, "ENG") == "2025-26"
    assert datos.etiqueta_temporada(2025, "CHI") == "2025"
    assert datos.etiqueta_temporada(20251, "ARG") == "2025 Apertura"
    assert datos.etiqueta_temporada(20254, "ARG") == "2025 Clausura (playoffs)"
    assert datos.nombre_liga("ARG") == "Liga Profesional Argentina"


def test_temporada_por_defecto_evita_playoffs(fake_db):
    import datos
    assert datos.indice_temporada([2024, 20251, 20252, 20253, 20254]) == 3
    assert datos.indice_temporada([2024, 2025]) == 1
    assert datos.indice_temporada([]) == 0
