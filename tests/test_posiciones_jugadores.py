"""E11: tabla de posiciones, cálculos de jugadores y smoke AppTest de las páginas Jugadores y Posiciones."""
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

import jugadores_stats as js  # noqa: E402
import posiciones as pos  # noqa: E402
from test_app_equipos import _datos  # noqa: E402


def _partido(local, visita, gl, gv, fin="F", temporada=2026):
    return {"temporada": temporada, "fecha": "2026-03-01", "local": local, "visita": visita,
            "goles_local": gl, "goles_visita": gv, "neutral": 0, "fin_partido": fin}


def _cal(local, visita, wk, temporada=2026):
    return {"temporada": temporada, "local": local, "visita": visita, "wk": str(wk)}


@pytest.fixture
def mini():
    partidos = pd.DataFrame([
        _partido("A", "B", 2, 0), _partido("C", "D", 1, 1),
        _partido("B", "C", 3, 1), _partido("D", "A", 0, 0),
        _partido("A", "C", 3, 0, fin="ADJ"),
        _partido("A", "B", 9, 0, temporada=2025),
    ])
    calendario = pd.DataFrame([_cal("A", "B", 1), _cal("C", "D", 1), _cal("B", "C", 2), _cal("D", "A", 2),
                               _cal("A", "C", 3)])
    return partidos, calendario


# ---------- posiciones ----------
def test_tabla_puntos_orden_y_adj(mini):
    partidos, cal = mini
    t = pos.tabla(partidos, cal, 2026)
    assert list(t.columns) == pos.COLUMNAS
    fila = t.set_index("equipo").loc["A"]
    assert (fila["pj"], fila["g"], fila["e"], fila["p"], fila["gf"], fila["gc"], fila["pts"]) == (3, 2, 1, 0, 5, 0, 7)
    assert list(t["equipo"]) == ["A", "B", "D", "C"]  # B 3 pts dg 0 gf 3 > D 2 pts
    assert list(t["pos"]) == [1, 2, 3, 4]


def test_tabla_hasta_jornada_y_otra_temporada(mini):
    partidos, cal = mini
    t = pos.tabla(partidos, cal, 2026, hasta_jornada=1)
    assert t.set_index("equipo").loc["A", "pts"] == 3
    assert t["pj"].max() == 1
    assert pos.tabla(partidos, cal, 2024).empty


def test_desempate_por_dg_y_gf():
    partidos = pd.DataFrame([_partido("A", "X", 1, 0), _partido("B", "Y", 3, 2), _partido("C", "Z", 2, 0)])
    t = pos.tabla(partidos, None, 2026)
    assert list(t["equipo"][:3]) == ["C", "B", "A"]  # C dg 2; B y A dg 1, B más goles


def test_primeros(mini):
    partidos, cal = mini
    t = pos.tabla(partidos, cal, 2026)
    assert pos.primeros(t, 2) == ["A", "B"]
    assert pos.primeros(t, 10) == ["A", "B", "D", "C"]


# ---------- jugadores ----------
def _jug(local, visita, equipo, jugador, minutes=90, goals=0, assists=0, temporada=2026):
    return {"temporada": temporada, "local": local, "visita": visita, "equipo": equipo, "jugador": jugador,
            "minutes": minutes, "goals": goals, "assists": assists, "pens_made": 0, "pens_att": 0,
            "shots": 1, "shots_on_target": 0, "cards_yellow": 0, "cards_red": 0}


def test_preparar_excluye_adj_y_pone_jornada(mini):
    partidos, cal = mini
    jug = pd.DataFrame([_jug("A", "B", "A", "Pedro", goals=2), _jug("A", "C", "A", "Pedro", goals=3),
                        _jug("B", "C", "B", "Juan", goals="1")])
    p = js.preparar_jugadores(jug, partidos, cal)
    assert len(p) == 2 and p["goals"].sum() == 3
    assert set(p["jornada"].astype(int)) == {1, 2}


def test_ranking_y_top_con_empates(mini):
    partidos, cal = mini
    jug = pd.DataFrame([
        _jug("A", "B", "A", "Pedro", goals=2, assists=1), _jug("D", "A", "A", "Pedro", minutes=0),
        _jug("A", "B", "B", "Juan", goals=0, assists=2), _jug("B", "C", "B", "Juan", goals=2, minutes=45),
        _jug("B", "C", "C", "Luis", goals=1),
    ])
    p = js.preparar_jugadores(jug, partidos, cal)
    r = js.ranking(p)
    assert list(r["jugador"]) == ["Juan", "Pedro", "Luis"]  # empate a 2 goles: Juan tiene más asistencias
    pedro = r.set_index("jugador").loc["Pedro"]
    assert (pedro["pj"], pedro["minutos"], pedro["goles_asist"]) == (1, 90, 3)
    assert r.set_index("jugador").loc["Juan", "goles_90"] == pytest.approx(2 / 135 * 90)
    assert list(js.top(r, "goles", 1)["jugador"]) == ["Juan", "Pedro"]  # empate en el corte
    assert list(js.ranking(p, ["C"])["jugador"]) == ["Luis"]
    assert js.ranking(p.iloc[0:0]).empty


def _ev(equipo, jugador, tipo, minuto, extra=0):
    return {"temporada": 2026, "local": "A", "visita": "B", "equipo": equipo, "jugador": jugador,
            "tipo": tipo, "minuto": minuto, "minuto_extra": extra}


def test_tarjetas_por_jugador_y_tramo():
    ev = pd.DataFrame([
        _ev("A", "Pedro", "amarilla", 10), _ev("A", "Pedro", "segunda_amarilla", 80),
        _ev("A", "Pedro", "amarilla", 12), _ev("B", "Juan", "roja", 45, 2),
        _ev("B", "Juan", "gol", 30), _ev("B", None, "amarilla", 50),
    ])
    t = js.tarjetas(ev)
    assert list(t["jugador"]) == ["Pedro", "Juan"]
    pedro = t.set_index("jugador").loc["Pedro"]
    assert (pedro["amarillas"], pedro["segundas_amarillas"], pedro["rojas"], pedro["total"]) == (2, 1, 0, 3)
    assert (pedro["0-15"], pedro["76-90+"], pedro["tramo_frecuente"]) == (2, 1, "0-15")
    assert t.set_index("jugador").loc["Juan", "31-45+"] == 1
    assert list(js.tarjetas(ev, ["B"])["jugador"]) == ["Juan"]
    pct = js.minutos_tarjetas_jugador(ev, "Pedro", "A")
    assert pct["0-15"] == pytest.approx(200 / 3)


# ---------- páginas ----------
def _con_jugadores(tablas):
    filas = []
    for _, p in tablas["partidos"].iterrows():
        for equipo, goles in ((p["local"], p["goles_local"]), (p["visita"], p["goles_visita"])):
            filas.append(_jug(p["local"], p["visita"], equipo, f"Nueve {equipo}", goals=goles,
                              assists=int(goles > 0)))
            filas.append(_jug(p["local"], p["visita"], equipo, f"Cinco {equipo}"))
    tablas["jugadores_partido"] = pd.DataFrame(filas)
    return tablas


@pytest.fixture
def fake_db(monkeypatch):
    tablas = _con_jugadores(_datos())
    modulo = types.ModuleType("db_supabase")
    modulo.errores = None

    def leer(tabla, orden=None, **filtros):
        if modulo.errores is not None:
            raise modulo.errores
        df = tablas[tabla].copy()
        for c, v in filtros.items():
            df = df[df[c] == v]
        return df

    modulo.leer = leer
    monkeypatch.setitem(sys.modules, "db_supabase", modulo)
    for nombre in ("datos", "estadisticas", "equipos_stats", "graficos", "escudos", "posiciones",
                   "jugadores_stats"):
        monkeypatch.delitem(sys.modules, nombre, raising=False)
    st.cache_data.clear()
    yield modulo
    st.cache_data.clear()


def _correr(pagina):
    at = AppTest.from_file(str(RAIZ / "app" / pagina), default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    return at


def test_pagina_posiciones(fake_db):
    at = _correr("pagina_posiciones.py")
    assert at.title[0].value == "Posiciones"
    assert len(at.dataframe) == 1
    assert any("los 6 primeros" in c.value for c in at.caption)


def test_pagina_jugadores_todos_y_primeros(fake_db):
    at = _correr("pagina_jugadores.py")
    assert at.title[0].value == "Jugadores"
    assert [t.label for t in at.tabs] == ["Goles", "Asistencias", "Goles + asistencias", "Tiros",
                                          "Tiros al arco", "Tarjetas"]  # S25
    assert len(at.get("plotly_chart")) >= 4
    at.selectbox(key="ju_alcance").select("Los 6 primeros de la tabla").run()
    assert not at.exception
    assert any("6 primeros" in c.value for c in at.caption)


def test_pagina_equipos_seis_primeros(fake_db):
    at = AppTest.from_file(str(RAIZ / "app" / "pagina_equipos.py"), default_timeout=60)
    at.run()
    assert not at.exception
    at.segmented_control(key="eq_alcance").set_value("6 primeros").run()
    assert not at.exception
    assert any("Solo los 6 primeros" in c.value for c in at.caption)


def test_pagina_jugadores_error_supabase(fake_db):
    fake_db.errores = RuntimeError("sin conexión")
    at = AppTest.from_file(str(RAIZ / "app" / "pagina_jugadores.py"), default_timeout=60)
    at.run()
    assert "sin conexión" in at.error[0].value


def test_preparar_homologa_nombres_largos():
    partidos = pd.DataFrame([_partido("U. Católica", "Colo-Colo", 1, 0)])
    jug = pd.DataFrame([_jug("Universidad Católica", "Colo-Colo", "Universidad Católica", "Zeta", goals=1),
                        _jug("Club Inventado", "Colo-Colo", "Club Inventado", "Nadie")])
    cat = {"Universidad Católica": "U. Católica", "Colo-Colo": "Colo-Colo"}
    sin = js.preparar_jugadores(jug, partidos)
    assert len(sin) == 0 and sin.attrs["sin_cruce"] == 2
    con = js.preparar_jugadores(jug, partidos, equivalencias=cat)
    assert list(con["equipo"]) == ["U. Católica"] and con.attrs["sin_cruce"] == 1
