"""E2b / S11-S13 de odd/tasks/app-estadisticas.md: pantalla Tendencias (app/app.py) y gráficos.

Sin red ni Supabase: ``db_supabase`` se reemplaza por un módulo falso en ``sys.modules``
con datos pequeños construidos aquí. ``st.cache_data`` se limpia en cada prueba.
"""
import importlib
import sys
import types
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parent.parent
APP = str(RAIZ / "app" / "app.py")
for ruta in (RAIZ / "app", RAIZ):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))

EQUIPOS = ["Alfa", "Beta", "Gama", "Delta"]


def _temporada(s, con_jornada=True):
    """12 partidos por temporada; jornadas 1..6 (dos partidos por jornada) si ``con_jornada``."""
    partidos, calendario = [], []
    for i in range(12):
        k = i // 4
        local = EQUIPOS[i % 4]
        visita = EQUIPOS[(i % 4 + 1 + k) % 4]
        partidos.append({
            "temporada": s, "fecha": f"{s}-03-{i + 1:02d}", "local": local, "visita": visita,
            "goles_local": (i * 7 + s) % 5, "goles_visita": (i * 3 + s) % 4,
            "neutral": 0, "fin_partido": "F"})
        if con_jornada:
            calendario.append({"temporada": s, "local": local, "visita": visita, "wk": i // 2 + 1})
    return partidos, calendario


def _datos():
    """Temporadas 2020 (sin jornadas), 2024, 2025 y 2026, más un ADJ en 2026 que no debe contar."""
    partidos, calendario = [], []
    for s, con in ((2020, False), (2024, True), (2025, True), (2026, True)):
        p, c = _temporada(s, con)
        partidos += p
        calendario += c
    partidos.append({"temporada": 2026, "fecha": "2026-03-20", "local": "Alfa", "visita": "Beta",
                     "goles_local": 3, "goles_visita": 0, "neutral": 0, "fin_partido": "ADJ"})
    return pd.DataFrame(partidos), pd.DataFrame(calendario)


@pytest.fixture
def fake_db(monkeypatch):
    """Instala db_supabase falso y fuerza a que app/datos.py lo vuelva a importar."""
    partidos, calendario = _datos()
    modulo = types.ModuleType("db_supabase")
    modulo.errores = None
    tablas = {"partidos": partidos, "fbref_calendario": calendario}

    def leer(tabla, orden=None, **filtros):
        if modulo.errores is not None:
            raise modulo.errores
        return tablas[tabla].copy()

    modulo.leer = leer
    monkeypatch.setitem(sys.modules, "db_supabase", modulo)
    for nombre in ("datos", "estadisticas", "graficos"):
        monkeypatch.delitem(sys.modules, nombre, raising=False)
    st.cache_data.clear()
    yield modulo
    st.cache_data.clear()


@pytest.fixture
def est(fake_db):
    return importlib.import_module("estadisticas")


def _app():
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    return at


def _selectbox(at, etiqueta):
    return next(s for s in at.selectbox if s.label == etiqueta)


def _textos(at):
    return [c.value for c in at.caption] + [m.value for m in at.markdown] + [i.value for i in at.info] \
        + [w.value for w in at.warning] + [e.value for e in at.error]


def _contiene(at, fragmento):
    return any(fragmento in t for t in _textos(at))


def _esperado_pct(est, temporada, linea, desde=None, hasta=None):
    partidos, calendario = _datos()
    prep = est.preparar(partidos, calendario)
    return est.fmt_num(est.pct_mas_de(est.filtrar(prep, temporada, desde, hasta), linea))


# ---------- pantalla por defecto (S11, S12) ----------
def test_carga_por_defecto_sin_excepcion(fake_db):
    at = _app()
    assert not at.exception
    assert not at.error
    assert [t.label for t in at.tabs] == ["Más/menos goles", "Ambos marcan", "Localía"]
    assert any(t.value == "Tendencias de la liga" for t in at.title)


def test_encabezado_fecha_y_n_de_la_ultima_temporada(fake_db):
    at = _app()
    # 2026: último partido jugado 12-03-2026; el ADJ (20-03) no cuenta; 12 partidos.
    assert _contiene(at, "Datos hasta el 12-03-2026 · 12 partidos")


def test_metrica_mas_de_2_5_con_coma_y_caption(fake_db, est):
    at = _app()
    esperado = _esperado_pct(est, 2026, 2.5)
    assert at.metric[0].label == "% de partidos con más de 2,5 goles"
    assert at.metric[0].value == f"{esperado}%"
    cap = [c.value for c in at.caption if "frente al histórico" in c.value]
    assert cap, "falta el caption de la métrica"
    assert "frente al histórico 2020–2025" in cap[0]
    assert "2026" in cap[0] and "n = 12 partidos" in cap[0]


def test_cambiar_linea_a_3_5_cambia_la_metrica(fake_db, est):
    at = _app()
    _selectbox(at, "Temporada")  # existe
    at.segmented_control(key="Línea de goles").set_value("Más de 3,5").run()
    assert not at.exception
    assert at.metric[0].label == "% de partidos con más de 3,5 goles"
    assert at.metric[0].value == f"{_esperado_pct(est, 2026, 3.5)}%"


def test_temporada_sin_jornadas_avisa_y_no_compara(fake_db):
    at = _app()
    _selectbox(at, "Temporada").set_value(2020).run()
    assert not at.exception
    assert _contiene(at, "Jornadas disponibles desde 2024")
    assert _contiene(at, "sin histórico para comparar")


def test_rango_de_jornadas_sin_partidos(fake_db):
    at = _app()
    numeros = {n.label: n for n in at.number_input}
    numeros["Desde"].set_value(2).run()
    numeros["Hasta"].set_value(1).run()
    assert not at.exception
    assert _contiene(at, "No hay partidos jugados en esta selección")


def test_error_de_supabase_se_explica_sin_traceback(fake_db):
    fake_db.errores = RuntimeError("credenciales no configuradas")
    at = _app()
    assert not at.exception
    assert _contiene(at, "No se pudieron leer los datos de Supabase")
    assert _contiene(at, "SUPABASE_KEY")
    assert _contiene(at, "secrets.toml")


def test_pie_menciona_supabase_y_no_csv(fake_db):
    at = _app()
    pie = [c.value for c in at.caption if "Fuente" in c.value]
    assert pie, "falta el pie con la fuente"
    assert "Supabase" in pie[0]
    assert ".csv" not in pie[0].lower()


# ---------- gráficos puros (app/graficos.py) ----------
@pytest.fixture
def graf(fake_db):
    return importlib.import_module("graficos")


def test_builders_devuelven_figura(graf, est):
    import plotly.graph_objects as go
    partidos, calendario = _datos()
    prep = est.preparar(partidos, calendario)
    tab = est.por_temporada(prep)
    jor = est.por_jornada(est.filtrar(prep, 2026), "ultimos_5")
    rank = est.ranking_equipos(est.filtrar(prep, 2026), 2.5)
    dist = est.distribucion_goles(est.filtrar(prep, 2026))
    figuras = [
        graf.evolucion_temporada(tab, "pct_mas_2_5", 50.0, "Más de 2,5"),
        graf.goles_jornada(jor, 2.4, "Últimos 5"),
        graf.ranking_equipos(rank, "pct_linea", 50.0, "% más de 2,5",
                             [("pct_linea_local", "circle", "Como local")], "Alfa", "Liga"),
        graf.localia_apilada(tab, {"L": 40.0, "E": 20.0, "V": 40.0}),
        graf.goles_local_visita(tab),
        graf.distribucion_goles(dist, dist, "2026"),
    ]
    for fig in figuras:
        assert isinstance(fig, go.Figure)


def test_ranking_eje_0_100_y_resaltado_con_estrella(graf, est):
    partidos, calendario = _datos()
    rank = est.ranking_equipos(est.filtrar(est.preparar(partidos, calendario), 2026), 2.5)
    fig = graf.ranking_equipos(rank, "pct_linea", 50.0, "% más de 2,5", [], "Beta", "Liga")
    assert tuple(fig.layout.xaxis.range) == (0, 100)
    etiquetas = list(fig.layout.yaxis.ticktext)
    assert any(e.startswith("<b>★ Beta") for e in etiquetas)
    assert sum("★" in e for e in etiquetas) == 1


def test_separadores_con_coma_decimal(graf, est):
    partidos, calendario = _datos()
    prep = est.preparar(partidos, calendario)
    fig = graf.evolucion_temporada(est.por_temporada(prep), "pct_mas_2_5", None, "Más de 2,5")
    assert fig.layout.separators == ",."
