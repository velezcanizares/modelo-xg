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


def _eventos(partidos):
    """Goles sintéticos de 2025 y 2026 (no ADJ), uno por cada gol del marcador. Sin datos de 2024."""
    filas, n = [], 0
    for _, p in partidos.iterrows():
        if p["fin_partido"] == "ADJ" or p["temporada"] < 2025:
            continue
        for equipo, goles in ((p["local"], p["goles_local"]), (p["visita"], p["goles_visita"])):
            for _ in range(int(goles)):
                n += 1
                filas.append({"temporada": int(p["temporada"]), "fecha": p["fecha"],
                              "match_id": f"{p['temporada']}-{n}", "local": p["local"],
                              "visita": p["visita"], "equipo": equipo, "jugador": f"J{n}",
                              "tipo": "gol", "minuto": (n * 17) % 90 + 1, "minuto_extra": 0})
    return pd.DataFrame(filas, columns=["temporada", "fecha", "match_id", "local", "visita", "equipo",
                                        "jugador", "tipo", "minuto", "minuto_extra"])


@pytest.fixture
def fake_db(monkeypatch):
    """Instala db_supabase falso y fuerza a que app/datos.py lo vuelva a importar."""
    partidos, calendario = _datos()
    modulo = types.ModuleType("db_supabase")
    modulo.errores = None
    modulo.errores_eventos = None
    tablas = {"partidos": partidos, "fbref_calendario": calendario,
              "eventos_partido": _eventos(partidos)}
    modulo.tablas = tablas

    def leer(tabla, orden=None, **filtros):
        if modulo.errores is not None:
            raise modulo.errores
        if tabla == "eventos_partido" and modulo.errores_eventos is not None:
            raise modulo.errores_eventos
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


# ---------- E2c: temporada actual, mapa de calor, forma, localía por equipo, escudos (S14, S15, S17) ----------
import json  # noqa: E402

import numpy as np  # noqa: E402

AVISO_MINUTOS = "Minutos de gol disponibles desde 2024"
AVISO_SIN_EVENTOS = "Todavía no hay minutos de gol cargados en Supabase (tabla eventos_partido)."
SERIES_RETIRADAS = ["Evolución por temporada", "Resultado por temporada", "Goles por partido: local vs visita"]


def _subs(at):
    return [s.value for s in at.subheader]


def _specs(at):
    return [json.loads(p.proto.spec) for p in at.get("plotly_chart")]


def _heatmap(at):
    hm = [s for s in _specs(at) if any(t.get("type") == "heatmap" for t in s["data"])]
    assert len(hm) == 1, "debe haber exactamente un mapa de calor"
    return hm[0]


def _z(at):
    """Valores z del mapa de calor; plotly los serializa como bdata (dtype + shape) o como listas."""
    traza = next(t for t in _heatmap(at)["data"] if t.get("type") == "heatmap")
    z = traza["z"]
    if isinstance(z, dict):
        import base64
        forma = tuple(int(x) for x in z["shape"].split(","))
        return np.frombuffer(base64.b64decode(z["bdata"]), dtype=z["dtype"]).reshape(forma).astype(float)
    return np.array(z, dtype=float)


def _segmentado(at, etiqueta):
    return next(s for s in at.get("segmented_control") if s.label == etiqueta)


def _tabla_con(at, columna):
    return [d.value for d in at.dataframe if columna in list(d.value.columns)]


def _mapa_esperado(est, equipo=None, lado="a_favor"):
    partidos, calendario = _datos()
    prep = est.filtrar(est.preparar(partidos, calendario), 2026)
    return est.mapa_minutos(_eventos(partidos), prep, equipo, lado).to_numpy(dtype=float)


def test_series_retiradas_no_aparecen_en_ningun_tab(fake_db):
    at = _app()
    for temp in (2026, 2025):
        if temp != 2026:
            _selectbox(at, "Temporada").set_value(temp).run()
        textos = _subs(at) + [m.value for m in at.markdown] + [c.value for c in at.caption] \
            + [json.dumps(s) for s in _specs(at)]
        for titulo in SERIES_RETIRADAS:
            assert not any(titulo in t for t in textos), f"sigue apareciendo «{titulo}» ({temp})"
    assert not at.exception


def test_mapa_calor_con_eventos_se_muestra(fake_db):
    at = _app()
    assert "Mapa de calor de goles por minuto" in _subs(at)
    assert not _contiene(at, AVISO_SIN_EVENTOS)
    assert not _contiene(at, AVISO_MINUTOS)
    _heatmap(at)  # exactamente uno


def test_mapa_calor_liga_no_tiene_selector_de_lado(fake_db, est):
    at = _app()
    assert not any(s.label == "Lado del mapa" for s in at.get("segmented_control"))
    np.testing.assert_array_equal(_z(at), _mapa_esperado(est, None))
    assert _heatmap(at)["layout"]["title"]["text"] == "Liga · 2026"


def test_mapa_calor_a_favor_y_en_contra_cambian_los_valores(fake_db, est):
    at = _app()
    _selectbox(at, "Equipo a resaltar").set_value("Alfa").run()
    lado = _segmentado(at, "Lado del mapa")
    assert list(lado.options) == ["A favor", "En contra"]
    z_favor = _z(at)
    np.testing.assert_array_equal(z_favor, _mapa_esperado(est, "Alfa", "a_favor"))
    lado.set_value("En contra").run()
    assert not at.exception
    z_contra = _z(at)
    np.testing.assert_array_equal(z_contra, _mapa_esperado(est, "Alfa", "en_contra"))
    assert not np.array_equal(z_favor, z_contra)
    assert _heatmap(at)["layout"]["title"]["text"] == "Alfa · en contra · 2026"


def test_temporada_sin_eventos_avisa_y_sigue_renderizando(fake_db):
    at = _app()
    _selectbox(at, "Temporada").set_value(2024).run()   # 2024 no tiene eventos en el fake
    assert not at.exception
    assert _contiene(at, AVISO_SIN_EVENTOS)
    assert "Mapa de calor de goles por minuto" in _subs(at)
    assert "Distribución de goles por partido" in _subs(at)


def test_temporada_anterior_a_2024_avisa_minutos_desde_2024(fake_db):
    at = _app()
    _selectbox(at, "Temporada").set_value(2020).run()
    assert not at.exception
    assert _contiene(at, AVISO_MINUTOS)
    assert not _contiene(at, AVISO_SIN_EVENTOS)
    assert "Distribución de goles por partido" in _subs(at)


def test_error_al_leer_eventos_avisa_y_la_pagina_sigue(fake_db):
    fake_db.errores_eventos = RuntimeError("relation eventos_partido does not exist")
    at = _app()
    assert not at.exception
    assert _contiene(at, AVISO_SIN_EVENTOS)
    assert len(at.metric) >= 1
    assert "Distribución de goles por partido" in _subs(at)
    assert len(at.tabs) == 3


def test_tabla_de_eventos_vacia_avisa_y_la_pagina_sigue(fake_db):
    fake_db.tablas["eventos_partido"] = pd.DataFrame(columns=[
        "temporada", "fecha", "match_id", "local", "visita", "equipo", "jugador", "tipo", "minuto", "minuto_extra"])
    at = _app()
    assert not at.exception
    assert _contiene(at, AVISO_SIN_EVENTOS)
    assert len(at.metric) >= 1
    assert "Distribución de goles por partido" in _subs(at)


def test_forma_solo_aparece_con_equipo_elegido(fake_db):
    at = _app()
    assert "Forma del equipo" in _subs(at)
    assert not any(s.startswith("Forma de ") for s in _subs(at))
    _selectbox(at, "Equipo a resaltar").set_value("Alfa").run()
    assert "Forma de Alfa" in _subs(at)
    assert "Forma del equipo" not in _subs(at)


def test_forma_ultimos_5_muestra_5_filas(fake_db, est):
    at = _app()
    _selectbox(at, "Equipo a resaltar").set_value("Alfa").run()
    assert _segmentado(at, "Ventana de forma").value == "Últimos 5"
    partidos, calendario = _datos()
    prep = est.preparar(partidos, calendario)
    jugados = int(((prep["temporada"] == 2026) & ((prep["local"] == "Alfa") | (prep["visita"] == "Alfa"))).sum())
    filas = _tabla_con(at, "Marcador")
    assert len(filas) == 1
    assert len(filas[0]) == min(5, jugados)


def _partidos_extra_alfa(fake_db, n=12):
    """Agrega n partidos de Alfa en 2026 para que tenga al menos 10 jugados."""
    extra = pd.DataFrame([{"temporada": 2026, "fecha": f"2026-04-{d:02d}", "local": "Alfa", "visita": "Beta",
                           "goles_local": 1, "goles_visita": 0, "neutral": 0, "fin_partido": "F"}
                          for d in range(1, n + 1)])
    fake_db.tablas["partidos"] = pd.concat([fake_db.tablas["partidos"], extra], ignore_index=True)


@pytest.mark.parametrize("ventana, esperadas", [("Últimos 5", 5), ("Últimos 10", 10), ("Ponderada por recencia", 10)])
def test_forma_filas_segun_ventana(fake_db, ventana, esperadas):
    _partidos_extra_alfa(fake_db)
    at = _app()
    _selectbox(at, "Equipo a resaltar").set_value("Alfa").run()
    _segmentado(at, "Ventana de forma").set_value(ventana).run()
    assert not at.exception
    filas = _tabla_con(at, "Marcador")
    assert len(filas) == 1
    assert len(filas[0]) == esperadas


def test_forma_resumen_con_pasaron_y_ambos_marcaron(fake_db, est):
    at = _app()
    _selectbox(at, "Equipo a resaltar").set_value("Alfa").run()
    partidos, calendario = _datos()
    sel = est.filtrar(est.preparar(partidos, calendario), 2026)
    f = est.forma_equipo(sel, "Alfa", 5, 2.5)
    texto = (f"{int(f['sobre_linea'].sum())} de los últimos {len(f)} pasaron 2,5 · "
             f"ambos marcaron en {int(f['ambos_marcan'].sum())}")
    assert _contiene(at, texto)


def test_localia_por_equipo_en_la_pestana_localia(fake_db):
    at = _app()
    assert _contiene(at, "Localía por equipo · 2026")
    assert _tabla_con(at, "GF local")
    assert any('"localia_eq"' in json.dumps(s) or "Goles a favor por partido" in json.dumps(s)
               for s in _specs(at))


def test_sin_escudos_la_pagina_renderiza(fake_db, monkeypatch, tmp_path):
    escudos_mod = importlib.import_module("escudos")
    monkeypatch.setattr(escudos_mod, "CARPETA", tmp_path)  # carpeta vacía: no hay escudos
    assert escudos_mod.data_uri("Alfa") is None
    at = _app()
    _selectbox(at, "Equipo a resaltar").set_value("Alfa").run()
    assert not at.exception
    assert not at.error
    assert "Forma de Alfa" in _subs(at)
    assert _contiene(at, "Ranking por equipo · más de 2,5")
    assert "Mapa de calor de goles por minuto" in _subs(at)
