"""E2c / S14, S17 (y S10, S4) de odd/tasks/app-estadisticas.md: funciones nuevas de app/estadisticas.py.

RED: las funciones aún no existen, así que estas pruebas deben fallar.
Sin red, sin Streamlit, sin Supabase. Datos pequeños con valores calculados a mano.
Las funciones se prueban por su interfaz pública; no se inspeccionan internals.
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parent.parent
TRAMOS_ESPERADOS = ["0-15", "16-30", "31-45+", "46-60", "61-75", "76-90+"]


@pytest.fixture(scope="module")
def est():
    spec = importlib.util.spec_from_file_location("estadisticas_e2c", RAIZ / "app" / "estadisticas.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _iso(serie):
    return pd.to_datetime(pd.Series(serie)).dt.strftime("%Y-%m-%d").tolist()


# ----------------------------------------------------------------- tramo (S14, S17)

def test_tramos_constante_en_orden(est):
    assert list(est.TRAMOS) == TRAMOS_ESPERADOS


@pytest.mark.parametrize("minuto, esperado", [
    (1, "0-15"),
    (15, "0-15"),
    (16, "16-30"),
    (30, "16-30"),
    (31, "31-45+"),
    (45, "31-45+"),
    (46, "46-60"),
    (60, "46-60"),
    (61, "61-75"),
    (75, "61-75"),
    (76, "76-90+"),
    (90, "76-90+"),
])
def test_tramo_limites_sin_descuento(est, minuto, esperado):
    assert est.tramo(minuto) == esperado


def test_tramo_default_minuto_extra_es_cero(est):
    assert est.tramo(20) == est.tramo(20, 0) == "16-30"


@pytest.mark.parametrize("minuto, extra, esperado", [
    (45, 1, "31-45+"),
    (45, 4, "31-45+"),
    (90, 1, "76-90+"),
    (90, 5, "76-90+"),
])
def test_tramo_descuento_va_al_tramo_con_plus(est, minuto, extra, esperado):
    assert est.tramo(minuto, extra) == esperado


@pytest.mark.parametrize("minuto", [0, -1])
def test_tramo_minuto_menor_que_1_es_error(est, minuto):
    with pytest.raises(ValueError):
        est.tramo(minuto)


@pytest.mark.parametrize("minuto", [91, 120])
def test_tramo_minuto_mayor_que_90_sin_descuento_es_error(est, minuto):
    with pytest.raises(ValueError):
        est.tramo(minuto)


# ----------------------------------------------------------------- goles_eventos (S17)

COLS_EVENTOS = ["temporada", "fecha", "match_id", "local", "visita", "equipo",
                "jugador", "tipo", "minuto", "minuto_extra"]


def _ev(tipo, minuto, extra=0, equipo="Alfa", fecha="2026-03-01"):
    return {"temporada": 2026, "fecha": fecha, "match_id": "m1", "local": "Alfa",
            "visita": "Beta", "equipo": equipo, "jugador": "J", "tipo": tipo,
            "minuto": minuto, "minuto_extra": extra}


def test_goles_eventos_conserva_solo_goles_penales_y_en_contra(est):
    ev = pd.DataFrame([
        _ev("gol", 10),
        _ev("amarilla", 20),
        _ev("penal", 47),
        _ev("segunda_amarilla", 55),
        _ev("gol_en_contra", 61, equipo="Beta"),
        _ev("roja", 70),
        _ev("gol", 90, 3),
    ], columns=COLS_EVENTOS)
    antes = ev.copy(deep=True)
    out = est.goles_eventos(ev)
    assert list(out["tipo"]) == ["gol", "penal", "gol_en_contra", "gol"]
    assert "tramo" in out.columns
    assert list(out["tramo"]) == ["0-15", "46-60", "61-75", "76-90+"]
    pd.testing.assert_frame_equal(ev, antes)  # no modifica el argumento


def test_goles_eventos_sin_goles_devuelve_vacio(est):
    ev = pd.DataFrame([_ev("amarilla", 12), _ev("roja", 33)], columns=COLS_EVENTOS)
    out = est.goles_eventos(ev)
    assert len(out) == 0
    assert "tramo" in out.columns


def test_goles_eventos_minuto_extra_nulo_cuenta_como_cero(est):
    # Un evento sin descuento viene de la base con minuto_extra nulo.
    ev = pd.DataFrame([_ev("gol", 30, extra=np.nan), _ev("gol", 45, extra=2)], columns=COLS_EVENTOS)
    out = est.goles_eventos(ev)
    assert list(out["tramo"]) == ["16-30", "31-45+"]


# ----------------------------------------------------------------- mapa_minutos (S14, S17)
#
# Temporada 2026, jornadas 1..3. Equipos: Alfa, Beta, Gamma, Delta.
#   P1 J1  Alfa 2-1 Beta    (2026-03-01)  eventos con fecha 2026-03-02 (un día distinto)
#   P2 J1  Gamma 2-0 Delta  (2026-03-01)
#   P3 J2  Beta 1-1 Gamma   (2026-03-08)  Beta marca en contra (gol_en_contra asignado a Beta)
#   P4 J2  Alfa 3-0 Delta   (2026-03-08)
#   P6 J3  Delta 0-1 Gamma  (2026-03-15)
#   P5 J3  Delta 0-1 Beta   ADJ: debe quedar fuera
# Ignorados: un gol de 2025 Alfa-Beta, y un gol de 2026 Gamma-Alfa que no está en partidos.

TRAMOS = TRAMOS_ESPERADOS


def _partido(temporada, local, visita, gl, gv, fecha, fin="F"):
    return {"temporada": temporada, "fecha": fecha, "local": local, "visita": visita,
            "goles_local": gl, "goles_visita": gv, "neutral": 0, "fin_partido": fin}


def _cal(temporada, local, visita, wk):
    return {"temporada": temporada, "local": local, "visita": visita, "wk": wk}


@pytest.fixture
def temporada_2026(est):
    partidos = pd.DataFrame([
        _partido(2025, "Alfa", "Beta", 1, 0, "2025-03-01"),
        _partido(2026, "Alfa", "Beta", 2, 1, "2026-03-01"),
        _partido(2026, "Gamma", "Delta", 2, 0, "2026-03-01"),
        _partido(2026, "Beta", "Gamma", 1, 1, "2026-03-08"),
        _partido(2026, "Alfa", "Delta", 3, 0, "2026-03-08"),
        _partido(2026, "Delta", "Beta", 0, 1, "2026-03-15", fin="ADJ"),
        _partido(2026, "Delta", "Gamma", 0, 1, "2026-03-15"),
    ])
    calendario = pd.DataFrame([
        _cal(2025, "Alfa", "Beta", 1),
        _cal(2026, "Alfa", "Beta", 1),
        _cal(2026, "Gamma", "Delta", 1),
        _cal(2026, "Beta", "Gamma", 2),
        _cal(2026, "Alfa", "Delta", 2),
        _cal(2026, "Delta", "Beta", 3),
        _cal(2026, "Delta", "Gamma", 3),
    ])
    prep = est.preparar(partidos, calendario)
    return est.filtrar(prep, 2026)


def _e(temporada, fecha, local, visita, equipo, tipo, minuto, extra=0):
    return {"temporada": temporada, "fecha": fecha, "match_id": f"{local}-{visita}",
            "local": local, "visita": visita, "equipo": equipo, "jugador": "J",
            "tipo": tipo, "minuto": minuto, "minuto_extra": extra}


@pytest.fixture
def eventos_2026():
    filas = [
        _e(2026, "2026-03-02", "Alfa", "Beta", "Alfa", "gol", 10),
        _e(2026, "2026-03-02", "Alfa", "Beta", "Alfa", "gol", 90, 3),
        _e(2026, "2026-03-02", "Alfa", "Beta", "Beta", "penal", 47),
        _e(2026, "2026-03-02", "Alfa", "Beta", "Alfa", "amarilla", 20),
        _e(2026, "2026-03-01", "Gamma", "Delta", "Gamma", "gol", 15),
        _e(2026, "2026-03-01", "Gamma", "Delta", "Gamma", "gol", 30),
        _e(2026, "2026-03-08", "Beta", "Gamma", "Beta", "gol_en_contra", 61),
        _e(2026, "2026-03-09", "Beta", "Gamma", "Gamma", "gol", 75),
        _e(2026, "2026-03-09", "Alfa", "Delta", "Alfa", "gol", 16),
        _e(2026, "2026-03-09", "Alfa", "Delta", "Alfa", "gol", 45, 1),
        _e(2026, "2026-03-09", "Alfa", "Delta", "Alfa", "gol", 60),
        _e(2026, "2026-03-16", "Delta", "Gamma", "Gamma", "gol", 50),
        _e(2026, "2026-03-16", "Delta", "Beta", "Beta", "gol", 5),      # ADJ: fuera
        _e(2026, "2026-03-01", "Gamma", "Alfa", "Gamma", "gol", 33),    # sin partido: fuera
        _e(2025, "2025-03-01", "Alfa", "Beta", "Alfa", "gol", 10),      # otra temporada: fuera
    ]
    return pd.DataFrame(filas, columns=COLS_EVENTOS)


def _esperado(filas):
    """filas: lista de 6 listas de 3 enteros (jornadas 1, 2, 3)."""
    return np.array(filas, dtype=int)


def _ver_mapa(mapa, matriz):
    assert list(mapa.index) == TRAMOS
    assert list(mapa.columns) == [1, 2, 3]
    assert all(pd.api.types.is_integer_dtype(t) for t in mapa.dtypes)
    np.testing.assert_array_equal(mapa.to_numpy(), _esperado(matriz))


def test_mapa_minutos_liga_completa(est, temporada_2026, eventos_2026):
    mapa = est.mapa_minutos(eventos_2026, temporada_2026)
    _ver_mapa(mapa, [
        [2, 0, 0],   # 0-15
        [1, 1, 0],   # 16-30
        [0, 1, 0],   # 31-45+
        [1, 1, 1],   # 46-60
        [0, 2, 0],   # 61-75
        [1, 0, 0],   # 76-90+
    ])


def test_mapa_minutos_equipo_a_favor(est, temporada_2026, eventos_2026):
    mapa = est.mapa_minutos(eventos_2026, temporada_2026, equipo="Alfa", lado="a_favor")
    _ver_mapa(mapa, [
        [1, 0, 0],
        [0, 1, 0],
        [0, 1, 0],
        [0, 1, 0],
        [0, 0, 0],
        [1, 0, 0],
    ])


def test_mapa_minutos_equipo_en_contra_cuenta_goles_de_rivales(est, temporada_2026, eventos_2026):
    mapa = est.mapa_minutos(eventos_2026, temporada_2026, equipo="Alfa", lado="en_contra")
    _ver_mapa(mapa, [
        [0, 0, 0],
        [0, 0, 0],
        [0, 0, 0],
        [1, 0, 0],   # penal de Beta a los 47, en P1
        [0, 0, 0],
        [0, 0, 0],
    ])


def test_mapa_minutos_gol_en_contra_cuenta_a_favor_del_equipo_que_suma(est, temporada_2026, eventos_2026):
    # El gol en contra de Beta (min 61) suma para Gamma (rival en P3), no para Beta.
    favor_beta = est.mapa_minutos(eventos_2026, temporada_2026, equipo="Beta", lado="a_favor")
    _ver_mapa(favor_beta, [
        [0, 0, 0],
        [0, 0, 0],
        [0, 0, 0],
        [1, 0, 0],   # penal de Beta, min 47, P1
        [0, 1, 0],   # gol en contra de Beta, min 61, P3 (suma a Beta)
        [0, 0, 0],
    ])
    en_contra_gamma = est.mapa_minutos(eventos_2026, temporada_2026, equipo="Gamma", lado="en_contra")
    _ver_mapa(en_contra_gamma, [
        [0, 0, 0],
        [0, 0, 0],
        [0, 0, 0],
        [0, 0, 0],
        [0, 1, 0],   # el gol en contra de Beta cuenta contra Gamma
        [0, 0, 0],
    ])


def test_mapa_minutos_equipo_que_es_visita(est, temporada_2026, eventos_2026):
    mapa = est.mapa_minutos(eventos_2026, temporada_2026, equipo="Gamma", lado="a_favor")
    _ver_mapa(mapa, [
        [1, 0, 0],   # Gamma 15 (P2, local)
        [1, 0, 0],   # Gamma 30 (P2, local)
        [0, 0, 0],
        [0, 0, 1],   # Gamma 50 (P6, visita)
        [0, 1, 0],   # Gamma 75 (P3, visita)
        [0, 0, 0],
    ])


def test_mapa_minutos_equipo_sin_goles_da_ceros(est, temporada_2026, eventos_2026):
    mapa = est.mapa_minutos(eventos_2026, temporada_2026, equipo="Delta", lado="a_favor")
    _ver_mapa(mapa, np.zeros((6, 3), dtype=int))


def test_mapa_minutos_columna_de_jornada_sin_partidos_del_equipo_queda_en_cero(est, temporada_2026, eventos_2026):
    # Alfa no juega en J3 (P6), pero la columna existe porque la jornada está en partidos.
    mapa = est.mapa_minutos(eventos_2026, temporada_2026, equipo="Alfa", lado="a_favor")
    assert 3 in list(mapa.columns)
    assert int(mapa[3].sum()) == 0


def test_mapa_minutos_suma_total_de_goles_de_la_liga(est, temporada_2026, eventos_2026):
    mapa = est.mapa_minutos(eventos_2026, temporada_2026)
    # 2026: P1 (3) + P2 (2) + P3 (2) + P4 (3) + P6 (1) = 11 goles; ADJ, 2025 y el partido ajeno quedan fuera.
    assert int(mapa.to_numpy().sum()) == 11


def test_mapa_minutos_no_modifica_argumentos(est, temporada_2026, eventos_2026):
    antes_ev = eventos_2026.copy(deep=True)
    antes_p = temporada_2026.copy(deep=True)
    est.mapa_minutos(eventos_2026, temporada_2026, equipo="Alfa", lado="en_contra")
    pd.testing.assert_frame_equal(eventos_2026, antes_ev)
    pd.testing.assert_frame_equal(temporada_2026, antes_p)


@pytest.mark.parametrize("equipo", [None, "Alfa"])
def test_mapa_minutos_lado_invalido_es_error(est, temporada_2026, eventos_2026, equipo):
    with pytest.raises(ValueError):
        est.mapa_minutos(eventos_2026, temporada_2026, equipo=equipo, lado="ambos")


# ----------------------------------------------------------------- pct_por_tramo (S17)

def test_pct_por_tramo_reparte_el_total_de_la_liga(est, temporada_2026, eventos_2026):
    mapa = est.mapa_minutos(eventos_2026, temporada_2026)
    pct = est.pct_por_tramo(mapa)
    assert isinstance(pct, pd.Series)
    assert list(pct.index) == TRAMOS
    # Totales por tramo: 2, 2, 1, 3, 2, 1 sobre 11 goles.
    esperado = np.array([2, 2, 1, 3, 2, 1]) / 11 * 100
    np.testing.assert_allclose(pct.to_numpy(dtype=float), esperado)
    assert pct.sum() == pytest.approx(100)


def test_pct_por_tramo_total_cero_devuelve_none_por_tramo(est):
    mapa = pd.DataFrame(0, index=TRAMOS, columns=[1, 2])
    pct = est.pct_por_tramo(mapa)
    assert list(pct.index) == TRAMOS
    assert all(pd.isna(v) for v in pct)


# ----------------------------------------------------------------- forma_equipo (S14, S4)
#
# Alfa, temporada 2026:
#   F1 2026-02-01 Alfa 2-1 Beta    (local, G, total 3, ambos sí)
#   F2 2026-02-08 Gamma 0-2 Alfa   (visita, G, total 2, ambos no)
#   F3 2026-02-15 Alfa 1-1 Delta   (local, E, total 2, ambos sí)
#   F4 2026-02-22 Beta 3-1 Alfa    (visita, P, total 4, ambos sí)
#   F5 2026-03-01 Alfa 4-0 Delta   (local, G, total 4, ambos no)
#   F6 2026-02-25 Beta 1-0 Gamma   (no juega Alfa)

@pytest.fixture
def df_forma(est):
    partidos = pd.DataFrame([
        _partido(2026, "Alfa", "Beta", 2, 1, "2026-02-01"),
        _partido(2026, "Gamma", "Alfa", 0, 2, "2026-02-08"),
        _partido(2026, "Alfa", "Delta", 1, 1, "2026-02-15"),
        _partido(2026, "Beta", "Alfa", 3, 1, "2026-02-22"),
        _partido(2026, "Alfa", "Delta", 4, 0, "2026-03-01"),
        _partido(2026, "Beta", "Gamma", 1, 0, "2026-02-25"),
    ])
    return est.preparar(partidos)


COLS_FORMA = ["fecha", "rival", "condicion", "goles_favor", "goles_contra",
              "marcador", "resultado", "sobre_linea", "ambos_marcan"]


def test_forma_equipo_ultimos_5_orden_desc_y_valores(est, df_forma):
    out = est.forma_equipo(df_forma, "Alfa", 5, 2.5)
    assert list(out.columns) == COLS_FORMA
    assert _iso(out["fecha"]) == ["2026-03-01", "2026-02-22", "2026-02-15", "2026-02-08", "2026-02-01"]
    assert list(out["rival"]) == ["Delta", "Beta", "Delta", "Gamma", "Beta"]
    assert list(out["condicion"]) == ["Local", "Visita", "Local", "Visita", "Local"]
    assert list(out["goles_favor"]) == [4, 1, 1, 2, 2]
    assert list(out["goles_contra"]) == [0, 3, 1, 0, 1]
    assert list(out["marcador"]) == ["4-0", "1-3", "1-1", "2-0", "2-1"]
    assert list(out["resultado"]) == ["G", "P", "E", "G", "G"]
    assert [bool(x) for x in out["sobre_linea"]] == [True, True, False, False, True]
    assert [bool(x) for x in out["ambos_marcan"]] == [False, True, True, False, True]


def test_forma_equipo_linea_es_estricta(est, df_forma):
    # Con línea 3: F1 (total 3) no pasa la línea; F5 y F4 (total 4) sí.
    out = est.forma_equipo(df_forma, "Alfa", 5, 3)
    assert [bool(x) for x in out["sobre_linea"]] == [True, True, False, False, False]


def test_forma_equipo_toma_solo_n_partidos_mas_recientes(est, df_forma):
    out = est.forma_equipo(df_forma, "Alfa", 2, 2.5)
    assert _iso(out["fecha"]) == ["2026-03-01", "2026-02-22"]


def test_forma_equipo_menos_partidos_que_n_devuelve_los_que_hay(est, df_forma):
    out = est.forma_equipo(df_forma, "Delta", 5, 2.5)
    assert len(out) == 2
    assert _iso(out["fecha"]) == ["2026-03-01", "2026-02-15"]
    assert list(out["rival"]) == ["Alfa", "Alfa"]


def test_forma_equipo_sin_partidos_devuelve_vacio_con_columnas(est, df_forma):
    out = est.forma_equipo(df_forma, "Equipo Inexistente", 5, 2.5)
    assert len(out) == 0
    assert list(out.columns) == COLS_FORMA


def test_forma_equipo_no_usa_partidos_posteriores_al_corte(est, df_forma):
    # S4: si el df se corta en una fecha, el resultado sale solo de lo que quedó antes.
    corte = "2026-02-15"
    cortado = df_forma[df_forma["fecha"] <= corte].reset_index(drop=True)
    con_corte = est.forma_equipo(cortado, "Alfa", 5, 2.5)
    assert len(con_corte) == 3
    assert all(f <= corte for f in _iso(con_corte["fecha"]))
    assert _iso(con_corte["fecha"]) == ["2026-02-15", "2026-02-08", "2026-02-01"]
    assert list(con_corte["resultado"]) == ["E", "G", "G"]
    # Y coincide con lo que da el df completo recortado a mano hasta esa fecha.
    completo = est.forma_equipo(df_forma, "Alfa", 5, 2.5)
    recortado_a_mano = completo[completo["fecha"] <= corte].reset_index(drop=True)
    pd.testing.assert_frame_equal(con_corte.reset_index(drop=True), recortado_a_mano)


def test_forma_equipo_no_modifica_df(est, df_forma):
    antes = df_forma.copy(deep=True)
    est.forma_equipo(df_forma, "Alfa", 5, 2.5)
    pd.testing.assert_frame_equal(df_forma, antes)


# ----------------------------------------------------------------- localia_por_equipo (S17)
#
#   M1 2026-02-01 Alfa 2-0 Beta
#   M2 2026-02-08 Beta 1-3 Gamma
#   M3 2026-02-15 Gamma 0-0 Alfa
#   M4 2026-02-22 Alfa 1-1 Gamma
#   M5 2026-03-01 Delta 2-1 Alfa

@pytest.fixture
def df_localia(est):
    partidos = pd.DataFrame([
        _partido(2026, "Alfa", "Beta", 2, 0, "2026-02-01"),
        _partido(2026, "Beta", "Gamma", 1, 3, "2026-02-08"),
        _partido(2026, "Gamma", "Alfa", 0, 0, "2026-02-15"),
        _partido(2026, "Alfa", "Gamma", 1, 1, "2026-02-22"),
        _partido(2026, "Delta", "Alfa", 2, 1, "2026-03-01"),
    ])
    return est.preparar(partidos)


COLS_LOCALIA = ["equipo", "pj_local", "gf_local_pp", "gc_local_pp",
                "pj_visita", "gf_visita_pp", "gc_visita_pp"]


def test_localia_por_equipo_valores_y_orden(est, df_localia):
    out = est.localia_por_equipo(df_localia)
    assert list(out.columns) == COLS_LOCALIA
    assert list(out["equipo"]) == ["Alfa", "Beta", "Delta", "Gamma"]
    fila = {r["equipo"]: r for _, r in out.iterrows()}

    assert fila["Alfa"]["pj_local"] == 2
    assert fila["Alfa"]["gf_local_pp"] == pytest.approx(1.5)
    assert fila["Alfa"]["gc_local_pp"] == pytest.approx(0.5)
    assert fila["Alfa"]["pj_visita"] == 2
    assert fila["Alfa"]["gf_visita_pp"] == pytest.approx(0.5)
    assert fila["Alfa"]["gc_visita_pp"] == pytest.approx(1.0)

    assert fila["Beta"]["pj_local"] == 1
    assert fila["Beta"]["gf_local_pp"] == pytest.approx(1.0)
    assert fila["Beta"]["gc_local_pp"] == pytest.approx(3.0)
    assert fila["Beta"]["pj_visita"] == 1
    assert fila["Beta"]["gf_visita_pp"] == pytest.approx(0.0)
    assert fila["Beta"]["gc_visita_pp"] == pytest.approx(2.0)

    assert fila["Gamma"]["pj_local"] == 1
    assert fila["Gamma"]["gf_local_pp"] == pytest.approx(0.0)
    assert fila["Gamma"]["gc_local_pp"] == pytest.approx(0.0)
    assert fila["Gamma"]["pj_visita"] == 2
    assert fila["Gamma"]["gf_visita_pp"] == pytest.approx(2.0)
    assert fila["Gamma"]["gc_visita_pp"] == pytest.approx(1.0)


def test_localia_por_equipo_sin_partidos_de_visita_queda_nan(est, df_localia):
    out = est.localia_por_equipo(df_localia)
    delta = out[out["equipo"] == "Delta"].iloc[0]
    assert delta["pj_local"] == 1
    assert delta["gf_local_pp"] == pytest.approx(2.0)
    assert delta["gc_local_pp"] == pytest.approx(1.0)
    assert delta["pj_visita"] == 0
    assert pd.isna(delta["gf_visita_pp"])
    assert pd.isna(delta["gc_visita_pp"])


def test_localia_por_equipo_no_modifica_df(est, df_localia):
    antes = df_localia.copy(deep=True)
    est.localia_por_equipo(df_localia)
    pd.testing.assert_frame_equal(df_localia, antes)
