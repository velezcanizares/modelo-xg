"""S25 de odd/tasks/app-estadisticas.md (RED): página Jugadores completa.

Contratos nuevos (los nombres son propuestos aquí; el implementador los sigue):

- ``filtrar_condicion(df, condicion)``: condicion ∈ {"todos", "local", "visita"}, según la columna
  ``condicion`` de ``jugadores_partido``. Otro valor → ``ValueError``.
- ``ranking_metrica(df, metrica, modo="totales", minutos_minimos=0, equipos=None)``: una fila por
  jugador y equipo, con ``valor`` = la métrica (``goles``, ``asistencias``, ``goles_asist``, ``tiros``,
  ``tiros_al_arco``), en totales o por 90'. Por 90' = valor ÷ minutos × 90, solo con minutos > 0
  (los jugadores con 0 minutos no entran en el ranking por 90'). ``minutos_minimos`` filtra por el total
  de minutos del jugador en la selección. Orden: valor desc, luego jugador asc. Métrica o modo
  desconocidos → ``ValueError``.
- ``tarjetas_jugadores(sel, eventos, equipos=None)``: por jugador y equipo, ``amarillas`` (solo tipo
  «amarilla»), ``amarillas_90`` (amarillas ÷ minutos × 90, None sin minutos), ``partidos_con_tarjeta``
  (partidos con al menos una amarilla, segunda amarilla o roja, emparejados por jugador, equipo y
  partido), ``pj`` (partidos con minutos > 0) y ``pct_con_tarjeta`` = partidos con tarjeta ÷ pj × 100
  (None sin pj).
- ``ficha_jugador(sel, eventos, jugador, equipo) -> (DataFrame, dict)``: una fila por partido jugado
  (minutos > 0), ordenadas por ``fecha``, con ``fecha, rival, condicion, minutos, titular, goles,
  asistencias, tiros, tiros_al_arco, tarjetas``. El dict resumen tiene ``pj, titularidades, minutos,
  goles_90, pct_con_tarjeta``.
- ``dependencia_goleadora(sel, equipo) -> (DataFrame, int)``: goles de cada jugador del equipo sobre el
  total de goles del equipo en la selección (la suma de ``goles`` de sus jugadores; los goles en contra
  no cuentan para el equipo). DataFrame ``jugador, goles, pct_goles`` con los que anotaron, ordenado por
  goles desc. Segundo valor: el total.
- ``equipos_disponibles(partidos, temporada) -> list[str]``: equipos con partidos válidos (fin_partido
  distinto de ADJ) de esa temporada, ordenados.

Los cálculos se hacen sobre frames chicos a mano; las pruebas AppTest usan un ``db_supabase`` falso.
"""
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
from test_app_equipos import _datos  # noqa: E402


# ---------------------------------------------------------------- fixture a mano
# Partidos (2026):  M1 01-03 A-B · M2 08-03 A-C · M3 15-03 C-B
#   Jugadores (minutos, goles, asistencias, tiros, tiros al arco, titular):
#     M1  A Pedro 90, 2 g, 0 a, 4 t, 2 ta, titular   · B Juan 45, 1 g, 1 a, 3 t, 1 ta, titular
#     M2  A Pedro 45, 0 g, 1 a, 2 t, 0 ta, suplente  · C Luis 90, 1 g, 0 a, 5 t, 3 ta, titular
#         A Ana   0 min (no juega)
#     M3  B Juan 90, 0 g, 0 a, 2 t, 1 ta, titular   · C Luis 90, 0 g, 2 a, 1 t, 0 ta, titular
#         B Nico 90, 3 g, 0 a, 6 t, 4 ta, titular
#   Eventos (tarjetas):
#     M1: Pedro amarilla · Juan amarilla x2 (una sola partida con tarjeta)
#     M2: Pedro segunda amarilla
#     M3: Luis roja
# Totales: Pedro 135 min, 2 g, 1 a · Juan 135 min, 1 g, 1 a · Luis 180 min, 1 g, 2 a · Nico 90 min, 3 g.
# Goles por equipo: A 2 · B 4 (Juan 1 + Nico 3) · C 1 (Luis).

def _j(fecha, local, visita, equipo, jugador, minutes, goals=0, assists=0, shots=0, sot=0, titular=0):
    return {"temporada": 2026, "fecha": fecha, "local": local, "visita": visita, "equipo": equipo,
            "jugador": jugador, "condicion": "local" if equipo == local else "visita", "titular": titular,
            "minutes": minutes, "goals": goals, "assists": assists, "pens_made": 0, "pens_att": 0,
            "shots": shots, "shots_on_target": sot, "cards_yellow": 0, "cards_red": 0}


def _e(fecha, local, visita, equipo, jugador, tipo, minuto=10):
    return {"temporada": 2026, "fecha": fecha, "local": local, "visita": visita, "equipo": equipo,
            "jugador": jugador, "tipo": tipo, "minuto": minuto, "minuto_extra": 0}


M1, M2, M3 = ("2026-03-01", "A", "B"), ("2026-03-08", "A", "C"), ("2026-03-15", "C", "B")


@pytest.fixture
def sel():
    f1, f2, f3 = M1, M2, M3
    return pd.DataFrame([
        _j(*f1, "A", "Pedro", 90, goals=2, shots=4, sot=2, titular=1),
        _j(*f1, "B", "Juan", 45, goals=1, assists=1, shots=3, sot=1, titular=1),
        _j(*f2, "A", "Pedro", 45, assists=1, shots=2, sot=0, titular=0),
        _j(*f2, "C", "Luis", 90, goals=1, shots=5, sot=3, titular=1),
        _j(*f2, "A", "Ana", 0),
        _j(*f3, "B", "Juan", 90, shots=2, sot=1, titular=1),
        _j(*f3, "C", "Luis", 90, assists=2, shots=1, sot=0, titular=1),
        _j(*f3, "B", "Nico", 90, goals=3, shots=6, sot=4, titular=1),
    ])


@pytest.fixture
def eventos():
    return pd.DataFrame([
        _e(*M1, "A", "Pedro", "amarilla", 10),
        _e(*M1, "B", "Juan", "amarilla", 30),
        _e(*M1, "B", "Juan", "amarilla", 60),
        _e(*M2, "A", "Pedro", "segunda_amarilla", 80),
        _e(*M3, "C", "Luis", "roja", 70),
    ])


def _fila(df, jugador, equipo=None):
    m = df[df["jugador"] == jugador]
    if equipo is not None:
        m = m[m["equipo"] == equipo]
    assert len(m) == 1, (jugador, equipo, list(df["jugador"]))
    return m.iloc[0]


# ---------------------------------------------------------------- filtrar_condicion
def test_filtrar_condicion_local(sel):
    out = js.filtrar_condicion(sel, "local")
    assert set(out["condicion"]) == {"local"}
    assert sorted(out["jugador"]) == ["Ana", "Luis", "Pedro", "Pedro"]  # A local (M1, M2) y C local (M3)


def test_filtrar_condicion_visita(sel):
    out = js.filtrar_condicion(sel, "visita")
    assert set(out["condicion"]) == {"visita"}
    assert sorted(out["jugador"]) == ["Juan", "Juan", "Luis", "Nico"]


def test_filtrar_condicion_todos_y_desconocida(sel):
    assert len(js.filtrar_condicion(sel, "todos")) == len(sel)
    with pytest.raises(ValueError):
        js.filtrar_condicion(sel, "neutral")


# ---------------------------------------------------------------- ranking_metrica
def test_ranking_goles_totales(sel):
    r = js.ranking_metrica(sel, "goles", "totales")
    assert list(r["jugador"])[:4] == ["Nico", "Pedro", "Juan", "Luis"]  # 3; 2; 1 y 1 (desempate: nombre)
    assert _fila(r, "Nico")["valor"] == 3
    assert _fila(r, "Pedro")["valor"] == 2
    assert _fila(r, "Juan")["minutos"] == 135 and _fila(r, "Juan")["pj"] == 2


def test_ranking_goles_por_90(sel):
    r = js.ranking_metrica(sel, "goles", "por90")
    assert _fila(r, "Nico")["valor"] == pytest.approx(3.0)           # 3 ÷ 90 × 90
    assert _fila(r, "Pedro")["valor"] == pytest.approx(2 / 135 * 90)  # 1,3333
    assert _fila(r, "Juan")["valor"] == pytest.approx(1 / 135 * 90)   # 0,6667
    assert _fila(r, "Luis")["valor"] == pytest.approx(1 / 180 * 90)   # 0,5
    assert "Ana" not in set(r["jugador"])                             # 0 minutos: fuera del por 90'


def test_ranking_asistencias_y_goles_mas_asistencias(sel):
    a = js.ranking_metrica(sel, "asistencias", "totales")
    assert list(a["jugador"])[:3] == ["Luis", "Juan", "Pedro"]        # 2; 1 y 1 (desempate: nombre)
    ga = js.ranking_metrica(sel, "goles_asist", "totales")
    assert _fila(ga, "Juan")["valor"] == 2                            # 1 + 1
    assert _fila(ga, "Pedro")["valor"] == 3                           # 2 + 1
    assert _fila(ga, "Luis")["valor"] == 3                            # 1 + 2


def test_ranking_tiros_y_tiros_al_arco(sel):
    t = js.ranking_metrica(sel, "tiros", "totales")
    assert _fila(t, "Pedro")["valor"] == 6                            # 4 + 2 + 0
    assert _fila(t, "Juan")["valor"] == 5                             # 3 + 2
    ta = js.ranking_metrica(sel, "tiros_al_arco", "totales")
    assert list(ta["jugador"])[:3] == ["Nico", "Luis", "Juan"]        # 4; 3; Juan 2 y Pedro 2 (nombre)
    assert _fila(ta, "Pedro")["valor"] == 2


def test_ranking_minutos_minimos_aplica_al_total(sel):
    r = js.ranking_metrica(sel, "goles", "totales", minutos_minimos=150)
    assert list(r["jugador"]) == ["Luis"]                              # solo Luis tiene 180 min


def test_ranking_filtra_equipos(sel):
    r = js.ranking_metrica(sel, "goles", "totales", equipos=["C"])
    assert list(r["jugador"]) == ["Luis"]


def test_ranking_metrica_o_modo_desconocidos(sel):
    with pytest.raises(ValueError):
        js.ranking_metrica(sel, "pases", "totales")
    with pytest.raises(ValueError):
        js.ranking_metrica(sel, "goles", "mensual")


def test_top_mantiene_empates_en_el_corte(sel):
    r = js.ranking_metrica(sel, "asistencias", "totales")
    t = js.top(r, "valor", 2)  # el 2.º puesto es 1 asistencia: Juan y Pedro empatan y ambos entran
    assert set(t["jugador"]) == {"Luis", "Juan", "Pedro"}


# ---------------------------------------------------------------- tarjetas_jugadores (S25)
def test_tarjetas_jugadores_amarillas_y_partidos_con_tarjeta(sel, eventos):
    t = js.tarjetas_jugadores(sel, eventos)
    pedro = _fila(t, "Pedro")
    assert pedro["pj"] == 2 and pedro["minutos"] == 135
    assert pedro["amarillas"] == 1                                    # solo la amarilla, no la segunda
    assert pedro["amarillas_90"] == pytest.approx(1 / 135 * 90)
    assert pedro["partidos_con_tarjeta"] == 2                         # M1 amarilla y M2 segunda amarilla
    assert pedro["pct_con_tarjeta"] == pytest.approx(100.0)


def test_tarjetas_jugadores_cuenta_partidos_no_tarjetas(sel, eventos):
    juan = _fila(js.tarjetas_jugadores(sel, eventos), "Juan")
    assert juan["amarillas"] == 2                                     # dos amarillas en M1
    assert juan["partidos_con_tarjeta"] == 1                          # pero es un solo partido
    assert juan["pct_con_tarjeta"] == pytest.approx(50.0)             # 1 de 2 partidos
    assert juan["amarillas_90"] == pytest.approx(2 / 135 * 90)


def test_tarjetas_jugadores_roja_cuenta_como_tarjeta(sel, eventos):
    luis = _fila(js.tarjetas_jugadores(sel, eventos), "Luis")
    assert luis["amarillas"] == 0 and luis["amarillas_90"] == pytest.approx(0.0)
    assert luis["partidos_con_tarjeta"] == 1                          # la roja de M3
    assert luis["pct_con_tarjeta"] == pytest.approx(50.0)


def test_tarjetas_jugadores_sin_minutos_no_divide(sel, eventos):
    ana = _fila(js.tarjetas_jugadores(sel, eventos), "Ana")
    assert ana["amarillas_90"] is None or pd.isna(ana["amarillas_90"])
    assert ana["pct_con_tarjeta"] is None or pd.isna(ana["pct_con_tarjeta"])


def test_tarjetas_jugadores_filtra_equipos(sel, eventos):
    t = js.tarjetas_jugadores(sel, eventos, equipos=["A"])
    assert set(t["jugador"]) == {"Pedro", "Ana"}


# ---------------------------------------------------------------- ficha_jugador (S25)
def test_ficha_jugador_filas_por_partido_en_orden(sel, eventos):
    tabla, resumen = js.ficha_jugador(sel, eventos, "Pedro", "A")
    assert {"fecha", "rival", "condicion", "minutos", "titular", "goles", "asistencias", "tiros",
            "tiros_al_arco", "tarjetas"} <= set(tabla.columns)
    assert len(tabla) == 2                                            # Ana no aparece
    assert list(tabla["fecha"].astype(str).str[:10]) == ["2026-03-01", "2026-03-08"]
    m1, m2 = tabla.iloc[0], tabla.iloc[1]
    assert (m1["rival"], m1["condicion"], m1["minutos"], m1["titular"]) == ("B", "local", 90, 1)
    assert (m1["goles"], m1["asistencias"], m1["tiros"], m1["tiros_al_arco"], m1["tarjetas"]) == (2, 0, 4, 2, 1)
    assert (m2["rival"], m2["condicion"], m2["minutos"], m2["titular"]) == ("C", "local", 45, 0)
    assert (m2["goles"], m2["asistencias"], m2["tarjetas"]) == (0, 1, 1)


def test_ficha_jugador_resumen(sel, eventos):
    _, resumen = js.ficha_jugador(sel, eventos, "Pedro", "A")
    assert resumen["pj"] == 2
    assert resumen["titularidades"] == 1
    assert resumen["minutos"] == 135
    assert resumen["goles_90"] == pytest.approx(2 / 135 * 90)
    assert resumen["pct_con_tarjeta"] == pytest.approx(100.0)


def test_ficha_jugador_resumen_sin_minutos_es_nulo(sel, eventos):
    _, resumen = js.ficha_jugador(sel, eventos, "Ana", "A")
    assert resumen["pj"] == 0
    assert resumen["goles_90"] is None
    assert resumen["pct_con_tarjeta"] is None


# ---------------------------------------------------------------- dependencia_goleadora (S25)
def test_dependencia_goleadora_equipo_b(sel):
    df, total = js.dependencia_goleadora(sel, "B")
    assert total == 4                                                 # Juan 1 + Nico 3
    assert {"jugador", "goles", "pct_goles"} <= set(df.columns)
    assert list(df["jugador"]) == ["Nico", "Juan"]                    # orden por goles desc
    assert _fila(df, "Nico")["pct_goles"] == pytest.approx(75.0)
    assert _fila(df, "Juan")["pct_goles"] == pytest.approx(25.0)


def test_dependencia_goleadora_un_solo_anotador(sel):
    df, total = js.dependencia_goleadora(sel, "C")
    assert total == 1
    assert _fila(df, "Luis")["pct_goles"] == pytest.approx(100.0)


def test_dependencia_goleadora_no_suma_goles_de_otros_equipos(sel):
    df, _ = js.dependencia_goleadora(sel, "A")
    assert set(df["jugador"]) == {"Pedro"}                            # Pedro 2; Ana 0 no aparece
    assert _fila(df, "Pedro")["pct_goles"] == pytest.approx(100.0)


# ---------------------------------------------------------------- equipos_disponibles (S25)
def test_equipos_disponibles_solo_partidos_validos_de_la_temporada():
    partidos = pd.DataFrame([
        {"temporada": 2026, "fecha": "2026-03-01", "local": "A", "visita": "B", "goles_local": 1,
         "goles_visita": 0, "neutral": 0, "fin_partido": "F"},
        {"temporada": 2026, "fecha": "2026-03-08", "local": "C", "visita": "B", "goles_local": 0,
         "goles_visita": 0, "neutral": 0, "fin_partido": "F"},
        {"temporada": 2026, "fecha": "2026-03-22", "local": "Z", "visita": "Y", "goles_local": 3,
         "goles_visita": 0, "neutral": 0, "fin_partido": "ADJ"},
        {"temporada": 2025, "fecha": "2025-03-01", "local": "W", "visita": "V", "goles_local": 1,
         "goles_visita": 1, "neutral": 0, "fin_partido": "F"},
    ])
    assert js.equipos_disponibles(partidos, 2026) == ["A", "B", "C"]  # sin ADJ (Z, Y) ni 2025 (W, V)
    assert js.equipos_disponibles(partidos, 2024) == []


# ---------------------------------------------------------------- AppTest: página Jugadores (S25)
def _jugadores_de(tablas):
    filas = []
    for _, p in tablas["partidos"].iterrows():
        for equipo, goles, rival in ((p["local"], p["goles_local"], p["visita"]),
                                     (p["visita"], p["goles_visita"], p["local"])):
            base = dict(temporada=int(p["temporada"]), fecha=p["fecha"], local=p["local"], visita=p["visita"],
                        match_id=f"{p['local']}-{p['visita']}", marcador="", equipo=equipo,
                        condicion="local" if equipo == p["local"] else "visita", posicion="DL", edad="25",
                        pens_made=0, pens_att=0, cards_red=0, xg=0, npxg=0, xg_assist=0)
            filas.append({**base, "jugador": f"Nueve {equipo}", "jugador_id": "1", "titular": 1,
                          "minutes": 90, "goals": goles, "assists": 0, "shots": 3, "shots_on_target": 1,
                          "cards_yellow": 0})
            filas.append({**base, "jugador": f"Cinco {equipo}", "jugador_id": "2", "titular": 0,
                          "minutes": 90, "goals": 0, "assists": 0, "shots": 1, "shots_on_target": 0,
                          "cards_yellow": 0})
    return pd.DataFrame(filas)


@pytest.fixture
def fake_db(monkeypatch):
    tablas = _datos()
    # Temporada 2020 sin calendario (sin jornadas): un partido, sin planillas de jugadores.
    tablas["partidos"] = pd.concat([tablas["partidos"], pd.DataFrame([
        {"temporada": 2020, "fecha": "2020-03-01", "local": "Equipo 01", "visita": "Equipo 02",
         "goles_local": 1, "goles_visita": 0, "neutral": 0, "fin_partido": "F"}])], ignore_index=True)
    tablas["jugadores_partido"] = _jugadores_de(tablas)
    modulo = types.ModuleType("db_supabase")
    modulo.errores = None
    modulo.errores_eventos = None

    def leer(tabla, orden=None, **filtros):
        if modulo.errores is not None:
            raise modulo.errores
        if tabla == "eventos_partido" and modulo.errores_eventos is not None:
            raise modulo.errores_eventos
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


def _pagina():
    at = AppTest.from_file(str(RAIZ / "app" / "pagina_jugadores.py"), default_timeout=120)
    at.run()
    return at


def _textos(at):
    fuentes = [at.title, at.subheader, at.markdown, at.caption, at.info, at.warning, at.error]
    return [str(w.value) for grupo in fuentes for w in grupo]


def _contiene(at, fragmento):
    return any(fragmento in t for t in _textos(at))


def _control(at, *opciones):
    for grupo in (at.radio, at.segmented_control, at.selectbox):
        for w in grupo:
            ops = [str(o).strip() for o in (getattr(w, "options", None) or [])]
            if all(o in ops for o in opciones):
                return w
    pytest.fail(f"no hay control con opciones {opciones}")


def test_pagina_tiene_totales_por_90_y_tabs_nuevas(fake_db):
    at = _pagina()
    assert not at.exception
    _control(at, "Totales", "Por 90'")
    etiquetas = [t.label for t in at.tabs]
    for nombre in ("Goles", "Asistencias", "Goles + asistencias", "Tiros", "Tiros al arco", "Tarjetas"):
        assert nombre in etiquetas, etiquetas


def test_totales_por_90_cambia_el_primer_ranking(fake_db):
    at = _pagina()
    antes = at.dataframe[0].value.to_dict("list")
    _control(at, "Totales", "Por 90'").set_value("Por 90'").run()
    assert not at.exception
    despues = at.dataframe[0].value.to_dict("list")
    assert antes != despues


def test_existen_condicion_y_minimo_de_minutos(fake_db):
    at = _pagina()
    _control(at, "Todos", "Local", "Visita").set_value("Local").run()
    assert not at.exception
    numeros = [n for n in at.number_input if "minutos" in n.label.lower()]
    assert numeros, [n.label for n in at.number_input]
    assert numeros[0].value == 270


def test_ficha_del_jugador_con_selector(fake_db):
    at = _pagina()
    assert not at.exception
    assert "Ficha del jugador" in [s.value for s in at.subheader]
    # la ficha tiene su propio selector de jugador (además del de la pestaña Tarjetas)
    assert len([s for s in at.selectbox if s.label == "Jugador"]) >= 2
    assert _contiene(at, "Ficha del jugador")


def test_dependencia_goleadora_invita_sin_equipo_y_muestra_barras_con_equipo(fake_db):
    at = _pagina()
    assert "Dependencia goleadora" in [s.value for s in at.subheader]
    assert _contiene(at, "Elige un equipo")
    graficos_antes = len(at.get("plotly_chart"))
    # selector de equipo de la dependencia: no es el de alcance («Todos los equipos»)
    equipo = next(s for s in at.selectbox if "Equipo 05" in [str(o) for o in s.options]
                  and "Todos los equipos" not in [str(o) for o in s.options])
    equipo.set_value("Equipo 05").run()
    assert not at.exception
    assert not _contiene(at, "Elige un equipo")
    assert len(at.get("plotly_chart")) > graficos_antes


def test_filtros_vacios_muestran_el_mensaje_nuevo(fake_db):
    at = _pagina()
    numeros = [n for n in at.number_input if "minutos" in n.label.lower()]
    assert numeros, "falta el control «Mínimo de minutos»"
    numeros[0].set_value(100000).run()
    assert not at.exception
    assert _contiene(at, "No hay datos de jugadores con estos filtros")
    assert not _contiene(at, "Todavía no hay planillas")


def test_temporada_sin_jornadas_avisa(fake_db):
    at = _pagina()
    temporada = next(s for s in at.selectbox if s.key == "ju_temporada")
    temporada.set_value(2020).run()
    assert not at.exception
    assert _contiene(at, "Jornadas disponibles desde 2024")


def test_error_de_eventos_se_muestra_como_error_de_supabase(fake_db):
    fake_db.errores_eventos = RuntimeError("permiso denegado por la base")
    at = _pagina()
    assert not at.exception
    assert _contiene(at, "No se pudieron leer los datos de Supabase")
