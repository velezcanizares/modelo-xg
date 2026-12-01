"""E10 / S10, S12, S17, S19, S20, S21 de odd/tasks/app-estadisticas.md: módulo puro app/equipos_stats.py.

Fixture pequeña hecha a mano (3 partidos jugados + 1 ADJ, 2026). Valores esperados calculados a mano
y comentados junto a cada prueba. Sin Streamlit, sin red y sin Supabase.

Partidos (temporada 2026):
  M1 01-03  Alfa (L) 2-1 Beta   jornada 1, árbitro Pérez
  M2 08-03  Beta (L) 0-0 Gama   jornada 2, árbitro Silva
  M3 15-03  Gama (L) 1-3 Alfa   jornada 3, árbitro NA
  M4 22-03  Alfa (L) 3-0 Gama   ADJ: debe quedar fuera de todo
Eventos de M2 llevan fecha 09-03 (un día distinto): el cruce debe ser por temporada+local+visita.
"""
import importlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parent.parent
for ruta in (RAIZ / "app", RAIZ):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))


@pytest.fixture
def eqs():
    return importlib.import_module("equipos_stats")


@pytest.fixture
def est():
    return importlib.import_module("estadisticas")


# ---------------------------------------------------------------- datos de prueba
def _partidos():
    def p(fecha, local, visita, gl, gv, fin="F"):
        return {"temporada": 2026, "fecha": fecha, "local": local, "visita": visita,
                "goles_local": gl, "goles_visita": gv, "neutral": 0, "fin_partido": fin}
    return pd.DataFrame([
        p("2026-03-01", "Alfa", "Beta", 2, 1),
        p("2026-03-08", "Beta", "Gama", 0, 0),
        p("2026-03-15", "Gama", "Alfa", 1, 3),
        p("2026-03-22", "Alfa", "Gama", 3, 0, fin="ADJ"),
    ])


def _calendario():
    return pd.DataFrame([
        {"temporada": 2026, "local": "Alfa", "visita": "Beta", "wk": "1", "arbitro": "Pérez"},
        {"temporada": 2026, "local": "Beta", "visita": "Gama", "wk": "2", "arbitro": "Silva"},
        {"temporada": 2026, "local": "Gama", "visita": "Alfa", "wk": "3", "arbitro": None},
        {"temporada": 2026, "local": "Alfa", "visita": "Gama", "wk": "4", "arbitro": "Pérez"},
    ])


def _ev(fecha, local, visita, equipo, tipo, minuto, extra=0):
    return {"temporada": 2026, "fecha": fecha, "match_id": f"{local}-{visita}", "local": local,
            "visita": visita, "equipo": equipo, "jugador": "J", "tipo": tipo,
            "minuto": minuto, "minuto_extra": extra}


def _eventos():
    return pd.DataFrame([
        _ev("2026-03-01", "Alfa", "Beta", "Alfa", "gol", 10),
        _ev("2026-03-01", "Alfa", "Beta", "Beta", "gol", 50),
        _ev("2026-03-01", "Alfa", "Beta", "Alfa", "amarilla", 20),
        _ev("2026-03-01", "Alfa", "Beta", "Beta", "amarilla", 30),
        _ev("2026-03-01", "Alfa", "Beta", "Beta", "roja", 70),
        # M2 con fecha desplazada a propósito: el cruce no debe usar fecha.
        _ev("2026-03-09", "Beta", "Gama", "Beta", "amarilla", 15),
        _ev("2026-03-09", "Beta", "Gama", "Beta", "segunda_amarilla", 88),
        # M3: solo 1 gol en eventos, pero el marcador es 1-3 (goles salen de partidos).
        _ev("2026-03-15", "Gama", "Alfa", "Alfa", "gol", 33),
        _ev("2026-03-15", "Gama", "Alfa", "Alfa", "amarilla", 60),
        # M4 ADJ: no debe contar.
        _ev("2026-03-22", "Alfa", "Gama", "Alfa", "roja", 5),
    ])


def _st(fecha, local, visita, equipo, condicion, posesion, faltas, corners, tiros, ta):
    return {"temporada": 2026, "fecha": fecha, "match_id": f"{local}-{visita}", "local": local,
            "visita": visita, "equipo": equipo, "condicion": condicion, "posesion": posesion,
            "faltas": faltas, "corners": corners, "tiros": tiros, "tiros_al_arco": ta}


def _stats():
    return pd.DataFrame([
        _st("2026-03-01", "Alfa", "Beta", "Alfa", "local", 55, 10, 6, 12, 5),
        _st("2026-03-01", "Alfa", "Beta", "Beta", "visita", 45, 14, 4, 8, 3),
        _st("2026-03-08", "Beta", "Gama", "Beta", "local", 50, 12, 5, 10, 4),
        _st("2026-03-08", "Beta", "Gama", "Gama", "visita", 50, 9, 7, 9, 2),
        _st("2026-03-15", "Gama", "Alfa", "Gama", "local", 48, 11, 3, 7, 3),
        _st("2026-03-15", "Gama", "Alfa", "Alfa", "visita", 52, 13, 8, 15, 6),
        _st("2026-03-22", "Alfa", "Gama", "Alfa", "local", 50, 10, 5, 10, 4),
        _st("2026-03-22", "Alfa", "Gama", "Gama", "visita", 50, 10, 5, 10, 4),
    ])


@pytest.fixture
def filas(eqs, est):
    return eqs.preparar_equipos(_stats(), _eventos(), _partidos(), _calendario())


def _fila(df, fecha, equipo):
    m = df[(df["fecha"].astype(str).str[:10] == fecha) & (df["equipo"] == equipo)]
    assert len(m) == 1, f"se esperaba una fila para {equipo} el {fecha}, hay {len(m)}"
    return m.iloc[0]


def _tablero(eqs, est, filas_df, linea_c=9.5, linea_t=2.5):
    return eqs.tablero(filas_df, linea_c, linea_t)


def _fila_t(t, equipo):
    return t.set_index("equipo").loc[equipo]


# ---------------------------------------------------------------- preparar_equipos (S10, S21)
def test_una_fila_por_equipo_y_partido_sin_adj(filas):
    assert len(filas) == 6
    pares = set(zip(filas["fecha"].astype(str).str[:10], filas["equipo"]))
    assert pares == {("2026-03-01", "Alfa"), ("2026-03-01", "Beta"),
                     ("2026-03-08", "Beta"), ("2026-03-08", "Gama"),
                     ("2026-03-15", "Gama"), ("2026-03-15", "Alfa")}
    assert "2026-03-22" not in set(filas["fecha"].astype(str).str[:10])


def test_columnas_y_condicion(filas):
    requeridas = {"temporada", "fecha", "local", "visita", "equipo", "rival", "condicion", "jornada",
                  "arbitro", "corners", "corners_rival", "tiros", "tiros_al_arco",
                  "tiros_al_arco_rival", "faltas", "faltas_recibidas", "posesion", "tarjetas",
                  "tarjetas_rival", "goles", "goles_rival"}
    assert requeridas <= set(filas.columns)
    assert set(filas["condicion"]) == {"local", "visita"}
    assert (filas["condicion"] == "local").sum() == 3


def test_fila_local_de_alfa_en_m1(filas):
    f = _fila(filas, "2026-03-01", "Alfa")
    assert f["rival"] == "Beta"
    assert f["condicion"] == "local"
    assert f["jornada"] == 1
    assert f["arbitro"] == "Pérez"
    assert f["corners"] == 6 and f["corners_rival"] == 4
    assert f["tiros"] == 12 and f["tiros_al_arco"] == 5 and f["tiros_al_arco_rival"] == 3
    assert f["faltas"] == 10 and f["faltas_recibidas"] == 14
    assert f["posesion"] == 55
    assert f["tarjetas"] == 1 and f["tarjetas_rival"] == 2
    assert f["goles"] == 2 and f["goles_rival"] == 1


def test_fila_visita_de_beta_en_m1(filas):
    f = _fila(filas, "2026-03-01", "Beta")
    assert f["rival"] == "Alfa"
    assert f["condicion"] == "visita"
    assert f["corners"] == 4 and f["corners_rival"] == 6
    assert f["tarjetas"] == 2 and f["tarjetas_rival"] == 1
    assert f["goles"] == 1 and f["goles_rival"] == 2
    assert f["faltas"] == 14 and f["faltas_recibidas"] == 10


def test_goles_salen_del_marcador_no_de_eventos(filas):
    # Eventos de M3 traen 1 gol de Alfa; el marcador es 3-1 para Alfa.
    a = _fila(filas, "2026-03-15", "Alfa")
    g = _fila(filas, "2026-03-15", "Gama")
    assert a["goles"] == 3 and a["goles_rival"] == 1
    assert g["goles"] == 1 and g["goles_rival"] == 3


def test_tarjetas_cero_cuando_no_hay_eventos(filas):
    g = _fila(filas, "2026-03-08", "Gama")  # sin eventos de tarjeta
    assert g["tarjetas"] == 0
    assert g["tarjetas_rival"] == 2  # Beta: amarilla 15' + segunda amarilla 88'
    assert not pd.isna(g["tarjetas"])


def test_cruce_por_clave_y_no_por_fecha(filas):
    # Los eventos de M2 tienen fecha 09-03; por fecha no cruzarían y Beta quedaría en 0.
    b = _fila(filas, "2026-03-08", "Beta")
    assert b["tarjetas"] == 2
    assert b["tarjetas_rival"] == 0


def test_tarjetas_ignoran_adj_y_tipos_que_no_son_tarjeta(filas):
    # Alfa tiene una roja en el ADJ (5'); no cuenta. Alfa en M1 tiene 1 amarilla; en M3 1 amarilla.
    alfa = filas[filas["equipo"] == "Alfa"]
    assert sorted(alfa["tarjetas"].tolist()) == [1, 1]


def test_jornada_y_arbitro_desde_calendario(filas):
    assert str(filas["jornada"].dtype) == "Int64"
    assert _fila(filas, "2026-03-08", "Beta")["arbitro"] == "Silva"
    assert _fila(filas, "2026-03-01", "Alfa")["jornada"] == 1
    assert pd.isna(_fila(filas, "2026-03-15", "Gama")["arbitro"])


def test_no_muta_insumos(eqs, est):
    ev, pa, ca = _eventos(), _partidos(), _calendario()
    copias = (ev.copy(deep=True), pa.copy(deep=True), ca.copy(deep=True))
    eqs.preparar_equipos(_stats(), ev, pa, ca)
    pd.testing.assert_frame_equal(ev, copias[0])
    pd.testing.assert_frame_equal(pa, copias[1])
    pd.testing.assert_frame_equal(ca, copias[2])


# ---------------------------------------------------------------- filtrar_equipos (S21)
def test_filtrar_temporada_todos(eqs, filas):
    assert len(eqs.filtrar_equipos(filas, 2026)) == 6


def test_filtrar_temporada_sin_datos(eqs, filas):
    assert len(eqs.filtrar_equipos(filas, 2025)) == 0


def test_filtrar_jornada_desde(eqs, filas):
    out = eqs.filtrar_equipos(filas, 2026, jornada_desde=2)
    assert len(out) == 4
    assert out["jornada"].min() >= 2


def test_filtrar_rango_de_jornadas_inclusivo(eqs, filas):
    out = eqs.filtrar_equipos(filas, 2026, jornada_desde=2, jornada_hasta=2)
    assert set(out["equipo"]) == {"Beta", "Gama"}
    assert set(out["fecha"].astype(str).str[:10]) == {"2026-03-08"}


def test_filtrar_condicion_local_y_visita(eqs, filas):
    loc = eqs.filtrar_equipos(filas, 2026, condicion="local")
    assert len(loc) == 3 and set(loc["condicion"]) == {"local"}
    assert set(loc["equipo"]) == {"Alfa", "Beta", "Gama"}
    vis = eqs.filtrar_equipos(filas, 2026, condicion="visita")
    assert len(vis) == 3 and set(vis["condicion"]) == {"visita"}
    alfa_v = vis[vis["equipo"] == "Alfa"]
    assert list(alfa_v["fecha"].astype(str).str[:10]) == ["2026-03-15"]


def test_filtrar_condicion_invalida(eqs, filas):
    with pytest.raises(ValueError):
        eqs.filtrar_equipos(filas, 2026, condicion="neutral")


# ---------------------------------------------------------------- partidos_unicos (S21)
def test_partidos_unicos_una_fila_por_partido(eqs, filas):
    u = eqs.partidos_unicos(filas).sort_values("fecha").reset_index(drop=True)
    assert len(u) == 3
    assert list(u["corners_total"]) == [10, 12, 11]   # 6+4, 5+7, 3+8
    assert list(u["tarjetas_total"]) == [3, 2, 1]     # 1+2, 2+0, 0+1


# ---------------------------------------------------------------- kpis_liga (S21)
def test_kpis_liga_valores_a_mano(eqs, filas):
    k = eqs.kpis_liga(filas, 9.5, 2.5)
    assert k["corners_pp"] == pytest.approx(11.0)          # (10+12+11)/3
    assert k["pct_corners"] == pytest.approx(100.0)        # 10, 12 y 11 > 9.5
    assert k["tarjetas_pp"] == pytest.approx(2.0)          # (3+2+1)/3 por partido
    assert k["pct_tarjetas"] == pytest.approx(100 / 3)     # solo 3 > 2.5
    assert k["goles_por_tiro_arco"] == pytest.approx(7 / 23)  # goles 7 / tiros al arco 23


def test_kpis_liga_linea_de_corners_10_5(eqs, filas):
    k = eqs.kpis_liga(filas, 10.5, 1.5)
    assert k["pct_corners"] == pytest.approx(200 / 3)      # 12 y 11 > 10.5; 10 no
    assert k["pct_tarjetas"] == pytest.approx(200 / 3)     # 3 y 2 > 1.5; 1 no


def test_kpis_liga_vacio_devuelve_none(eqs, filas):
    k = eqs.kpis_liga(filas.iloc[0:0], 9.5, 2.5)
    for clave in ("corners_pp", "pct_corners", "tarjetas_pp", "pct_tarjetas", "goles_por_tiro_arco"):
        assert k[clave] is None, clave


# ---------------------------------------------------------------- tablero (S21, S20)
COLUMNAS_TABLERO = ["equipo", "pj", "corners_favor_pp", "corners_contra_pp", "pct_corners_partido",
                    "pct_corners_propio", "tarjetas_pp", "tarjetas_rival_pp", "pct_tarjetas_partido",
                    "pct_tarjetas_propio", "arco_favor_pp", "arco_contra_pp", "goles_por_tiro_arco",
                    "faltas_pp", "faltas_recibidas_pp"]


def test_tablero_columnas_y_orden_por_corners_a_favor(eqs, est, filas):
    t = _tablero(eqs, est, filas)
    assert set(COLUMNAS_TABLERO) <= set(t.columns)
    assert list(t["equipo"]) == ["Alfa", "Gama", "Beta"]   # 7.0, 5.0, 4.5
    assert list(t["corners_favor_pp"]) == pytest.approx([7.0, 5.0, 4.5])


def test_tablero_fila_alfa_a_mano(eqs, est, filas):
    r = _fila_t(_tablero(eqs, est, filas), "Alfa")
    assert r["pj"] == 2
    assert r["corners_favor_pp"] == pytest.approx(7.0)     # (6+8)/2
    assert r["corners_contra_pp"] == pytest.approx(3.5)    # (4+3)/2
    assert r["pct_corners_partido"] == pytest.approx(100.0)  # 10 y 11 > 9.5
    assert r["pct_corners_propio"] == pytest.approx(100.0)   # 6 y 8 > 4.5
    assert r["tarjetas_pp"] == pytest.approx(1.0)
    assert r["tarjetas_rival_pp"] == pytest.approx(1.0)      # (2+0)/2
    assert r["pct_tarjetas_partido"] == pytest.approx(50.0)  # 3 sí, 1 no (línea 2.5)
    assert r["pct_tarjetas_propio"] == pytest.approx(0.0)    # 1 y 1 no > 1.5
    assert r["arco_favor_pp"] == pytest.approx(5.5)          # (5+6)/2
    assert r["arco_contra_pp"] == pytest.approx(3.0)         # (3+3)/2
    assert r["goles_por_tiro_arco"] == pytest.approx(5 / 11)
    assert r["faltas_pp"] == pytest.approx(11.5)             # (10+13)/2
    assert r["faltas_recibidas_pp"] == pytest.approx(12.5)   # (14+11)/2


def test_tablero_fila_beta_a_mano(eqs, est, filas):
    r = _fila_t(_tablero(eqs, est, filas), "Beta")
    assert r["pj"] == 2
    assert r["corners_favor_pp"] == pytest.approx(4.5)
    assert r["corners_contra_pp"] == pytest.approx(6.5)
    assert r["pct_corners_partido"] == pytest.approx(100.0)
    assert r["pct_corners_propio"] == pytest.approx(50.0)    # 4 no, 5 sí
    assert r["tarjetas_pp"] == pytest.approx(2.0)
    assert r["tarjetas_rival_pp"] == pytest.approx(0.5)      # (1+0)/2
    assert r["pct_tarjetas_partido"] == pytest.approx(50.0)  # 3 sí, 2 no
    assert r["pct_tarjetas_propio"] == pytest.approx(100.0)  # 2 y 2 > 1.5
    assert r["arco_favor_pp"] == pytest.approx(3.5)
    assert r["arco_contra_pp"] == pytest.approx(3.5)         # (5+2)/2
    assert r["goles_por_tiro_arco"] == pytest.approx(1 / 7)
    assert r["faltas_pp"] == pytest.approx(13.0)
    assert r["faltas_recibidas_pp"] == pytest.approx(9.5)


def test_tablero_fila_gama_a_mano(eqs, est, filas):
    r = _fila_t(_tablero(eqs, est, filas), "Gama")
    assert r["pj"] == 2
    assert r["corners_favor_pp"] == pytest.approx(5.0)
    assert r["corners_contra_pp"] == pytest.approx(6.5)
    assert r["pct_corners_partido"] == pytest.approx(100.0)
    assert r["pct_corners_propio"] == pytest.approx(50.0)    # 7 sí, 3 no
    assert r["tarjetas_pp"] == pytest.approx(0.0)
    assert r["tarjetas_rival_pp"] == pytest.approx(1.5)      # (2+1)/2
    assert r["pct_tarjetas_partido"] == pytest.approx(0.0)   # 2 y 1 no > 2.5
    assert r["pct_tarjetas_propio"] == pytest.approx(0.0)
    assert r["arco_favor_pp"] == pytest.approx(2.5)
    assert r["arco_contra_pp"] == pytest.approx(5.0)         # (4+6)/2
    assert r["goles_por_tiro_arco"] == pytest.approx(0.2)    # 1 / 5
    assert r["faltas_pp"] == pytest.approx(10.0)
    assert r["faltas_recibidas_pp"] == pytest.approx(12.5)


def test_tablero_condicion_local_usa_solo_partidos_de_local(eqs, est, filas):
    t = _tablero(eqs, est, eqs.filtrar_equipos(filas, 2026, condicion="local"))
    assert list(t["equipo"]) == ["Alfa", "Beta", "Gama"]   # 6.0, 5.0, 3.0
    assert list(t["pj"]) == [1, 1, 1]
    alfa = _fila_t(t, "Alfa")
    assert alfa["corners_favor_pp"] == pytest.approx(6.0)  # solo M1 como local
    assert alfa["arco_favor_pp"] == pytest.approx(5.0)     # M1: 5 tiros al arco
    assert alfa["tarjetas_rival_pp"] == pytest.approx(2.0)  # Beta en M1


def test_tablero_condicion_visita_usa_solo_partidos_de_visita(eqs, est, filas):
    t = _tablero(eqs, est, eqs.filtrar_equipos(filas, 2026, condicion="visita"))
    alfa = _fila_t(t, "Alfa")
    assert alfa["pj"] == 1
    assert alfa["corners_favor_pp"] == pytest.approx(8.0)  # solo M3 como visita


# ---------------------------------------------------------------- promedio_equipos (S21)
def test_promedio_equipos_media_simple(eqs, est, filas):
    t = _tablero(eqs, est, filas)
    p = eqs.promedio_equipos(t)
    assert p["corners_favor_pp"] == pytest.approx((7.0 + 4.5 + 5.0) / 3)  # 5.5
    assert p["pj"] == pytest.approx(2.0)
    esperado_gta = (5 / 11 + 1 / 7 + 0.2) / 3
    assert p["goles_por_tiro_arco"] == pytest.approx(esperado_gta)


# ---------------------------------------------------------------- marcas_extremos (S21)
def test_marcas_extremos_sin_empates(eqs):
    serie = pd.Series([10, 1, 8, 3, 7, 2, 6, 4],
                      index=["A", "B", "C", "D", "E", "F", "G", "H"])
    out = eqs.marcas_extremos(serie, n=3)
    assert isinstance(out, pd.Series)
    assert list(out.index) == list(serie.index)
    assert list(out) == ["▲", "▼", "▲", "▼", "▲", "▼", "", ""]


def test_marcas_extremos_n_por_defecto_es_3(eqs):
    serie = pd.Series([10, 1, 8, 3, 7, 2, 6, 4])
    out = eqs.marcas_extremos(serie)
    assert (out == "▲").sum() == 3 and (out == "▼").sum() == 3


# ---------------------------------------------------------------- arbitros (S21)
def test_arbitros_ranking_y_nulos_fuera(eqs, est, filas):
    a = eqs.arbitros(filas, 2.5)
    assert list(a["arbitro"]) == ["Pérez", "Silva"]        # 3.0 y 2.0 tarjetas por partido
    assert not a["arbitro"].isna().any()
    pe = a.set_index("arbitro").loc["Pérez"]
    assert pe["partidos"] == 1                             # cuenta partidos únicos, no filas
    assert pe["tarjetas_pp"] == pytest.approx(3.0)
    assert pe["pct_sobre_linea"] == pytest.approx(100.0)   # 3 > 2.5
    assert bool(pe["muestra_baja"]) is True                # 1 < 8
    si = a.set_index("arbitro").loc["Silva"]
    assert si["tarjetas_pp"] == pytest.approx(2.0)
    assert si["pct_sobre_linea"] == pytest.approx(0.0)     # 2 no > 2.5


def test_arbitros_promedio_de_varios_partidos_y_muestra_minima(eqs, est, filas):
    # Silva pasa a ser Pérez en M2: Pérez tiene M1 (3 tarjetas) y M2 (2 tarjetas).
    df2 = filas.copy()
    df2.loc[df2["fecha"].astype(str).str[:10] == "2026-03-08", "arbitro"] = "Pérez"
    a = eqs.arbitros(df2, 2.5, minimo_muestra=2)
    assert list(a["arbitro"]) == ["Pérez"]
    pe = a.iloc[0]
    assert pe["partidos"] == 2
    assert pe["tarjetas_pp"] == pytest.approx(2.5)         # (3+2)/2
    assert pe["pct_sobre_linea"] == pytest.approx(50.0)    # 3 sí, 2 no
    assert bool(pe["muestra_baja"]) is False               # 2 < 2 es falso
    assert bool(eqs.arbitros(df2, 2.5)["muestra_baja"].iloc[0]) is True  # minimo por defecto 8


# ---------------------------------------------------------------- minutos_tarjetas (S21, S17)
def test_minutos_tarjetas_porcentaje_por_tramo(eqs, est):
    ev = pd.DataFrame({
        "tipo": ["amarilla", "amarilla", "gol", "roja", "segunda_amarilla"],
        "minuto": [5, 12, 30, 47, 90],
        "minuto_extra": [0, 0, 0, 0, 4],
    })
    out = eqs.minutos_tarjetas(ev)
    assert list(out.index) == est.TRAMOS
    # 4 tarjetas: 5' y 12' (0-15), 47' (46-60), 90+4' (76-90+). El gol de 30' no cuenta.
    assert out.tolist() == pytest.approx([50.0, 0.0, 0.0, 25.0, 0.0, 25.0])
    assert out.sum() == pytest.approx(100.0)


def test_minutos_tarjetas_vacio_es_nulo(eqs, est):
    ev = pd.DataFrame({"tipo": ["gol"], "minuto": [20], "minuto_extra": [0]})
    out = eqs.minutos_tarjetas(ev)
    assert list(out.index) == est.TRAMOS
    assert out.isna().all()


# ---------------------------------------------------------------- ordenar_tablero (S22)
def _tab_orden():
    return pd.DataFrame({"equipo": ["C", "A", "B", "D"], "x": [2.0, np.nan, 2.0, 5.0]})


def test_ordenar_tablero_descendente_con_nulos_al_final_y_empate_por_equipo(eqs):
    out = eqs.ordenar_tablero(_tab_orden(), "x", ascendente=False)
    assert list(out["equipo"]) == ["D", "B", "C", "A"]     # 5; empate 2 → B antes que C; NaN al final
    assert list(out.index) == [0, 1, 2, 3]


def test_ordenar_tablero_ascendente_con_nulos_al_final(eqs):
    out = eqs.ordenar_tablero(_tab_orden(), "x", ascendente=True)
    assert list(out["equipo"]) == ["B", "C", "D", "A"]     # 2 (B, C), 5, NaN al final
    assert out["x"].iloc[-1] != out["x"].iloc[-1]          # la última es NaN


def test_ordenar_tablero_por_defecto_es_descendente(eqs):
    out = eqs.ordenar_tablero(_tab_orden(), "x")
    assert list(out["equipo"])[0] == "D"


def test_ordenar_tablero_no_muta_la_entrada(eqs):
    tab = _tab_orden()
    copia = tab.copy(deep=True)
    eqs.ordenar_tablero(tab, "x", ascendente=True)
    pd.testing.assert_frame_equal(tab, copia)


def test_ordenar_tablero_columna_desconocida(eqs):
    with pytest.raises(ValueError):
        eqs.ordenar_tablero(_tab_orden(), "no_existe")


# ---------------------------------------------------------------- ficha de equipo (S23)
# Valores a mano sobre la fixture de arriba (2026, M1 Alfa-Beta, M2 Beta-Gama, M3 Gama-Alfa):
#   tablero (selección completa): córners a favor Alfa 7,0 / Beta 4,5 / Gama 5,0;
#   tarjetas propias Alfa 1,0 / Beta 2,0 / Gama 0,0; tiros al arco a favor 5,5 / 3,5 / 2,5;
#   faltas cometidas 11,5 / 13,0 / 10,0. Liga = promedio de esos tres: 5,5 · 1,0 · 3,8333 · 11,5.
HIST_M1 = "2026-03-01"


def _hist(filas_df):
    return filas_df[filas_df["fecha"].astype(str).str[:10] == HIST_M1]


def _kpi(lista, clave):
    return next(k for k in lista if k["clave"] == clave)


def test_ficha_kpis_orden_y_valores_de_alfa(eqs, filas):
    k = eqs.ficha_kpis(filas, "Alfa")
    assert [x["clave"] for x in k] == ["corners_favor_pp", "tarjetas_pp", "arco_favor_pp", "faltas_pp"]
    c = _kpi(k, "corners_favor_pp")
    assert c["valor"] == pytest.approx(7.0)
    assert c["liga"] == pytest.approx(5.5)
    assert c["dif"] == pytest.approx(1.5)
    assert c["dif_pct"] == pytest.approx(100 * 1.5 / 5.5)  # 27,27 %
    assert c["puesto"] == 1 and c["total"] == 3
    t = _kpi(k, "tarjetas_pp")
    assert t["valor"] == pytest.approx(1.0) and t["liga"] == pytest.approx(1.0)
    assert t["dif"] == pytest.approx(0.0) and t["dif_pct"] == pytest.approx(0.0)
    assert t["puesto"] == 2  # Beta 2,0 primero
    a = _kpi(k, "arco_favor_pp")
    assert a["valor"] == pytest.approx(5.5)
    assert a["liga"] == pytest.approx(11.5 / 3)            # 3,8333
    assert a["dif"] == pytest.approx(5.5 - 11.5 / 3)
    assert a["dif_pct"] == pytest.approx(100 * (5.5 - 11.5 / 3) / (11.5 / 3))
    assert a["puesto"] == 1
    f = _kpi(k, "faltas_pp")
    assert f["valor"] == pytest.approx(11.5) and f["liga"] == pytest.approx(11.5)
    assert f["puesto"] == 2  # Beta 13,0 primero


def test_ficha_kpis_gama_tarjetas_bajo_la_liga(eqs, filas):
    t = _kpi(eqs.ficha_kpis(filas, "Gama"), "tarjetas_pp")
    assert t["valor"] == pytest.approx(0.0)
    assert t["liga"] == pytest.approx(1.0)
    assert t["dif"] == pytest.approx(-1.0)
    assert t["dif_pct"] == pytest.approx(-100.0)
    assert t["puesto"] == 3 and t["total"] == 3


def test_ficha_kpis_liga_cero_da_dif_pct_nulo(eqs, filas):
    ceros = filas.assign(tarjetas=0, tarjetas_rival=0)  # liga de tarjetas = 0
    t = _kpi(eqs.ficha_kpis(ceros, "Alfa"), "tarjetas_pp")
    assert t["liga"] == pytest.approx(0.0)
    assert t["dif_pct"] is None


def test_ficha_kpis_respeta_la_condicion(eqs, filas):
    local = eqs.filtrar_equipos(filas, 2026, condicion="local")
    c = _kpi(eqs.ficha_kpis(local, "Alfa"), "corners_favor_pp")
    assert c["valor"] == pytest.approx(6.0)                # solo M1 como local
    assert c["liga"] == pytest.approx((6.0 + 5.0 + 3.0) / 3)  # Alfa 6, Beta 5, Gama 3 de local


def test_ficha_kpis_equipo_desconocido(eqs, filas):
    with pytest.raises(ValueError):
        eqs.ficha_kpis(filas, "Inexistente")


def test_ficha_lineas_columnas_y_filas(eqs, filas):
    out = eqs.ficha_lineas(filas, "Beta")
    assert list(out.columns) == ["seccion", "linea_txt", "clave", "equipo_pct", "liga_pct", "historico_pct"]
    assert len(out) == 11  # 3 córners partido + 3 córners propios + 3 tarjetas partido + 2 tarjetas propias
    assert list(out["linea_txt"][out["seccion"].str.contains("Córners")]) == \
        ["8,5", "9,5", "10,5", "3,5", "4,5", "5,5"]
    assert list(out["linea_txt"][out["seccion"].str.contains("Tarjetas")]) == \
        ["3,5", "4,5", "5,5", "1,5", "2,5"]
    assert out["clave"].is_unique


def _linea(out, seccion, linea):
    m = out[out["seccion"].str.contains(seccion) & (out["linea_txt"] == linea)]
    assert len(m) == 1, (seccion, linea)
    return m.iloc[0]


def test_ficha_lineas_valores_de_beta_sin_historico(eqs, filas):
    out = eqs.ficha_lineas(filas, "Beta")
    # Córners del partido (totales 10, 12, 11 en M1, M2, M3; Beta juega M1 y M2 → 10 y 12):
    assert _linea(out, "Córners", "8,5")["equipo_pct"] == pytest.approx(100.0)
    assert _linea(out, "Córners", "10,5")["equipo_pct"] == pytest.approx(50.0)  # 12 sí, 10 no
    assert _linea(out, "Córners", "10,5")["liga_pct"] == pytest.approx(200 / 3)  # 12 y 11 de 3 partidos
    # Córners propios de Beta (4 y 5) y liga = media de cada equipo (Alfa 100, Beta 0... ver abajo):
    assert _linea(out, "Córners", "4,5")["equipo_pct"] == pytest.approx(50.0)
    assert _linea(out, "Córners", "4,5")["liga_pct"] == pytest.approx(200 / 3)  # (100 + 50 + 50) / 3
    assert _linea(out, "Córners", "3,5")["liga_pct"] == pytest.approx(250 / 3)  # (100 + 100 + 50) / 3
    # Tarjetas del partido (3 y 2 de M1, M2): ninguno supera 3,5
    assert _linea(out, "Tarjetas", "3,5")["equipo_pct"] == pytest.approx(0.0)
    assert _linea(out, "Tarjetas", "3,5")["liga_pct"] == pytest.approx(0.0)
    # Tarjetas propias de Beta (2 y 2) frente a la liga (Alfa 1, Beta 2, Gama 0)
    assert _linea(out, "Tarjetas", "1,5")["equipo_pct"] == pytest.approx(100.0)
    assert _linea(out, "Tarjetas", "1,5")["liga_pct"] == pytest.approx(100 / 3)
    assert _linea(out, "Tarjetas", "2,5")["equipo_pct"] == pytest.approx(0.0)


def test_ficha_lineas_historico_de_la_liga(eqs, filas):
    out = eqs.ficha_lineas(filas, "Beta", historico_df=_hist(filas))
    # Histórico = solo el partido Alfa-Beta de M1 (córners totales 10; Alfa 6, Beta 4; tarjetas 3; Alfa 1, Beta 2)
    assert _linea(out, "Córners", "10,5")["historico_pct"] == pytest.approx(0.0)   # 10 no > 10,5
    assert _linea(out, "Córners", "8,5")["historico_pct"] == pytest.approx(100.0)
    assert _linea(out, "Córners", "4,5")["historico_pct"] == pytest.approx(50.0)   # (100 + 0) / 2
    assert _linea(out, "Tarjetas", "1,5")["historico_pct"] == pytest.approx(50.0)  # (0 + 100) / 2
    assert _linea(out, "Tarjetas", "3,5")["historico_pct"] == pytest.approx(0.0)


def test_ficha_lineas_sin_historico_es_nulo(eqs, filas):
    out = eqs.ficha_lineas(filas, "Beta")
    assert out["historico_pct"].isna().all()
    vacio = eqs.ficha_lineas(filas, "Beta", historico_df=filas.iloc[0:0])
    assert vacio["historico_pct"].isna().all()


def test_ficha_lineas_equipo_desconocido(eqs, filas):
    with pytest.raises(ValueError):
        eqs.ficha_lineas(filas, "Inexistente")


VALORES_CLAVES = ["tiros_pp", "tiros_contra_pp", "arco_favor_pp", "arco_contra_pp", "goles_por_tiro_arco",
                  "faltas_pp", "faltas_recibidas_pp"]


def _valor(out, clave):
    m = out[out["clave"] == clave]
    assert len(m) == 1, clave
    return m.iloc[0]


def test_ficha_valores_columnas_y_claves(eqs, filas):
    out = eqs.ficha_valores(filas, "Beta")
    assert list(out.columns) == ["seccion", "clave", "etiqueta", "equipo", "liga", "historico"]
    assert list(out["clave"]) == VALORES_CLAVES
    assert list(out["seccion"][:5]) == ["Tiros y eficacia"] * 5
    assert list(out["seccion"][5:]) == ["Faltas"] * 2


def test_ficha_valores_beta_sin_historico(eqs, filas):
    out = eqs.ficha_valores(filas, "Beta")
    # Beta: tiros 8 y 10 → 9,0; liga = media de equipos (13,5 · 9,0 · 8,0) = 10,1667
    t = _valor(out, "tiros_pp")
    assert t["equipo"] == pytest.approx(9.0) and t["liga"] == pytest.approx(61 / 6)
    # Tiros en contra de Beta: rival Alfa 12 (M1) y Gama 9 (M2) → 10,5
    tc = _valor(out, "tiros_contra_pp")
    assert tc["equipo"] == pytest.approx(10.5)
    assert tc["liga"] == pytest.approx((7.5 + 10.5 + 12.5) / 3)
    assert _valor(out, "arco_favor_pp")["equipo"] == pytest.approx(3.5)
    assert _valor(out, "arco_favor_pp")["liga"] == pytest.approx(11.5 / 3)
    assert _valor(out, "arco_contra_pp")["equipo"] == pytest.approx(3.5)
    assert _valor(out, "arco_contra_pp")["liga"] == pytest.approx(11.5 / 3)
    g = _valor(out, "goles_por_tiro_arco")
    assert g["equipo"] == pytest.approx(1 / 7)
    assert g["liga"] == pytest.approx((5 / 11 + 1 / 7 + 0.2) / 3)
    f = _valor(out, "faltas_pp")
    assert f["equipo"] == pytest.approx(13.0) and f["liga"] == pytest.approx(11.5)
    r = _valor(out, "faltas_recibidas_pp")
    assert r["equipo"] == pytest.approx(9.5) and r["liga"] == pytest.approx(11.5)
    assert out["historico"].isna().all()


def test_ficha_valores_con_historico(eqs, filas):
    out = eqs.ficha_valores(filas, "Beta", historico_df=_hist(filas))
    # Histórico = partido M1: tiros Alfa 12, Beta 8 → 10,0; tiros en contra de cada equipo 8 y 12 → 10,0
    assert _valor(out, "tiros_pp")["historico"] == pytest.approx(10.0)
    assert _valor(out, "tiros_contra_pp")["historico"] == pytest.approx(10.0)
    assert _valor(out, "arco_favor_pp")["historico"] == pytest.approx(4.0)   # Alfa 5, Beta 3
    assert _valor(out, "arco_contra_pp")["historico"] == pytest.approx(4.0)  # Alfa 3, Beta 5
    assert _valor(out, "faltas_pp")["historico"] == pytest.approx(12.0)      # Alfa 10, Beta 14
    assert _valor(out, "faltas_recibidas_pp")["historico"] == pytest.approx(12.0)


def test_ficha_valores_equipo_desconocido(eqs, filas):
    with pytest.raises(ValueError):
        eqs.ficha_valores(filas, "Inexistente")


# ---------------------------------------------------------------- por mercado (S24)
# Fixture: M1 Alfa-Beta (jornada 1), M2 Beta-Gama (2), M3 Gama-Alfa (3).
# Totales por partido: córners 10, 12, 11; tarjetas 3, 2, 1.


def test_por_jornada_liga_corners(eqs, filas):
    out = eqs.por_jornada_liga(filas, "corners_total")
    assert list(out.columns) == ["jornada", "partidos", "valor_pp"]
    assert list(out["jornada"]) == [1, 2, 3]
    assert list(out["partidos"]) == [1, 1, 1]
    assert list(out["valor_pp"]) == pytest.approx([10.0, 12.0, 11.0])


def test_por_jornada_liga_tarjetas(eqs, filas):
    out = eqs.por_jornada_liga(filas, "tarjetas_total")
    assert list(out["valor_pp"]) == pytest.approx([3.0, 2.0, 1.0])


def test_por_jornada_liga_ignora_jornada_nula(eqs, filas):
    sin = filas.copy()
    sin.loc[sin["fecha"].astype(str).str[:10] == "2026-03-01", "jornada"] = pd.NA
    out = eqs.por_jornada_liga(sin, "corners_total")
    assert list(out["jornada"]) == [2, 3]


def test_por_jornada_liga_columna_desconocida(eqs, filas):
    with pytest.raises(ValueError):
        eqs.por_jornada_liga(filas, "goles_total")


def _rank(out):
    return out.set_index("equipo")


def test_ranking_mercado_corners_partido(eqs, filas):
    out = eqs.ranking_mercado(filas, "corners", 9.5)
    assert set(["equipo", "pj", "favor_pp", "contra_pp", "pct_linea"]) <= set(out.columns)
    assert list(out["equipo"]) == ["Alfa", "Gama", "Beta"]        # favor 7,0 · 5,0 · 4,5
    r = _rank(out)
    assert r.loc["Alfa", "favor_pp"] == pytest.approx(7.0)
    assert r.loc["Alfa", "contra_pp"] == pytest.approx(3.5)
    assert r["pct_linea"].tolist() == pytest.approx([100.0] * 3)  # 10, 12 y 11 > 9,5


def test_ranking_mercado_corners_partido_linea_10_5(eqs, filas):
    r = _rank(eqs.ranking_mercado(filas, "corners", 10.5))
    assert r.loc["Alfa", "pct_linea"] == pytest.approx(50.0)     # 10 no, 11 sí
    assert r.loc["Beta", "pct_linea"] == pytest.approx(50.0)     # 10 no, 12 sí
    assert r.loc["Gama", "pct_linea"] == pytest.approx(100.0)    # 12 y 11 sí


def test_ranking_mercado_corners_propios(eqs, filas):
    r = _rank(eqs.ranking_mercado(filas, "corners_propios", 4.5))
    assert r.loc["Alfa", "pct_linea"] == pytest.approx(100.0)    # 6 y 8 > 4,5
    assert r.loc["Beta", "pct_linea"] == pytest.approx(50.0)     # 4 no, 5 sí
    assert r.loc["Gama", "pct_linea"] == pytest.approx(50.0)     # 7 sí, 3 no
    assert r.loc["Beta", "favor_pp"] == pytest.approx(4.5)


def test_ranking_mercado_tarjetas(eqs, filas):
    out = eqs.ranking_mercado(filas, "tarjetas", 1.5)
    assert list(out["equipo"]) == ["Beta", "Alfa", "Gama"]       # propias 2,0 · 1,0 · 0,0
    r = _rank(out)
    assert r.loc["Beta", "favor_pp"] == pytest.approx(2.0)
    assert r.loc["Beta", "contra_pp"] == pytest.approx(0.5)      # rival: (1 + 0) / 2
    assert r.loc["Alfa", "contra_pp"] == pytest.approx(1.0)      # rival: (2 + 0) / 2
    assert r.loc["Gama", "contra_pp"] == pytest.approx(1.5)      # rival: (2 + 1) / 2
    assert r.loc["Beta", "pct_linea"] == pytest.approx(100.0)    # 2 y 2 > 1,5
    assert r.loc["Alfa", "pct_linea"] == pytest.approx(0.0)      # 1 y 1 no
    assert r.loc["Gama", "pct_linea"] == pytest.approx(0.0)


def test_ranking_mercado_mercado_desconocido(eqs, filas):
    with pytest.raises(ValueError):
        eqs.ranking_mercado(filas, "goles", 1.5)


def test_eficacia_a_favor(eqs, filas):
    out = eqs.eficacia(filas, "a_favor")
    assert set(["equipo", "arco_pp", "goles_por_tiro_arco"]) <= set(out.columns)
    r = _rank(out)
    assert r.loc["Alfa", "arco_pp"] == pytest.approx(5.5)
    assert r.loc["Alfa", "goles_por_tiro_arco"] == pytest.approx(5 / 11)  # goles 5 / tiros al arco 11
    assert r.loc["Beta", "goles_por_tiro_arco"] == pytest.approx(1 / 7)
    assert r.loc["Gama", "goles_por_tiro_arco"] == pytest.approx(0.2)     # 1 / 5


def test_eficacia_en_contra(eqs, filas):
    r = _rank(eqs.eficacia(filas, "en_contra"))
    assert r.loc["Alfa", "arco_pp"] == pytest.approx(3.0)        # tiros al arco del rival: 3 y 3
    assert r.loc["Alfa", "goles_por_tiro_arco"] == pytest.approx(2 / 6)  # goles recibidos 2 / 6
    assert r.loc["Beta", "goles_por_tiro_arco"] == pytest.approx(2 / 7)
    assert r.loc["Gama", "goles_por_tiro_arco"] == pytest.approx(3 / 10)


def test_eficacia_lado_invalido(eqs, filas):
    with pytest.raises(ValueError):
        eqs.eficacia(filas, "neutral")


def test_eficacia_liga(eqs, filas):
    fav = eqs.eficacia_liga(filas, "a_favor")
    assert fav["arco_pp"] == pytest.approx(23 / 6)               # 3,8333: media de tiros al arco
    assert fav["goles_por_tiro_arco"] == pytest.approx(7 / 23)   # goles 7 / tiros al arco 23
    con = eqs.eficacia_liga(filas, "en_contra")
    assert con["goles_por_tiro_arco"] == pytest.approx(7 / 23)
    with pytest.raises(ValueError):
        eqs.eficacia_liga(filas, "neutral")


def test_faltas_equipos(eqs, filas):
    out = eqs.faltas_equipos(filas)
    assert set(["equipo", "cometidas_pp", "recibidas_pp", "tarjetas_pp"]) <= set(out.columns)
    assert list(out["equipo"]) == ["Beta", "Alfa", "Gama"]       # cometidas 13,0 · 11,5 · 10,0
    r = _rank(out)
    assert r.loc["Alfa", "cometidas_pp"] == pytest.approx(11.5)
    assert r.loc["Alfa", "recibidas_pp"] == pytest.approx(12.5)  # (14 + 11) / 2
    assert r.loc["Beta", "recibidas_pp"] == pytest.approx(9.5)   # (10 + 9) / 2
    assert r.loc["Gama", "tarjetas_pp"] == pytest.approx(0.0)


def test_correlacion_faltas_tarjetas(eqs, filas):
    # x = faltas cometidas (11,5 · 13,0 · 10,0), y = tarjetas propias (1,0 · 2,0 · 0,0): r = 3 / √(4,5·2) = 1
    assert eqs.correlacion_faltas_tarjetas(filas) == pytest.approx(1.0)


def test_correlacion_con_menos_de_tres_equipos_es_nula(eqs, filas):
    dos = filas[filas["equipo"].isin(["Alfa", "Beta"])]
    assert eqs.correlacion_faltas_tarjetas(dos) is None


# ---------------------------------------------------------------- ficha: goles y forma reciente (S26)
# Goles del marcador (sin ADJ): M1 Alfa 2-1 Beta (3), M2 Beta 0-0 Gama (0), M3 Gama 1-3 Alfa (4).
#   Alfa (M1, M3): >1,5 100 · >2,5 100 · >3,5 50 · ambos 100 · invicta 0 · marca 100 · propios >1,5 100;
#                  a favor 2,5 · en contra 1,0.
#   Beta (M1, M2): 50 · 50 · 0 · 50 · 50 · 50 · 0; a favor 0,5 · en contra 1,0.
#   Gama (M2, M3): 50 · 50 · 50 · 50 · 50 · 50 · 0; a favor 0,5 · en contra 1,5.
#   Liga = promedio de los tres equipos.
GOLES_CLAVES = ["partido_1,5", "partido_2,5", "partido_3,5", "ambos_marcan", "valla_invicta", "marca",
                "propios_1,5", "goles_favor_pp", "goles_contra_pp"]


def test_ficha_goles_columnas_claves_y_etiquetas(eqs, filas):
    out = eqs.ficha_goles(filas, "Alfa")
    assert list(out.columns) == ["seccion", "clave", "etiqueta", "equipo", "liga", "historico"]
    assert list(out["clave"]) == GOLES_CLAVES
    assert list(out["etiqueta"]) == ["Partido >1,5", "Partido >2,5", "Partido >3,5", "Ambos marcan",
                                     "Valla invicta", "Marca (>0,5 propios)", "Propios >1,5",
                                     "Goles a favor", "Goles en contra"]
    assert list(out["seccion"]) == ["Goles %"] * 7 + ["Goles por partido"] * 2


def test_ficha_goles_valores_de_alfa_y_liga(eqs, filas):
    out = eqs.ficha_goles(filas, "Alfa")
    esperado = {  # clave: (equipo, liga)
        "partido_1,5": (100.0, 200 / 3), "partido_2,5": (100.0, 200 / 3), "partido_3,5": (50.0, 100 / 3),
        "ambos_marcan": (100.0, 200 / 3), "valla_invicta": (0.0, 100 / 3), "marca": (100.0, 200 / 3),
        "propios_1,5": (100.0, 100 / 3), "goles_favor_pp": (2.5, 3.5 / 3), "goles_contra_pp": (1.0, 3.5 / 3),
    }
    for clave, (equipo, liga) in esperado.items():
        fila = _valor(out, clave)
        assert fila["equipo"] == pytest.approx(equipo), clave
        assert fila["liga"] == pytest.approx(liga), clave
    assert out["historico"].isna().all()


def test_ficha_goles_beta_valla_invicta_y_sin_gol(eqs, filas):
    out = eqs.ficha_goles(filas, "Beta")
    assert _valor(out, "valla_invicta")["equipo"] == pytest.approx(50.0)   # 0-0 con Gama
    assert _valor(out, "marca")["equipo"] == pytest.approx(50.0)           # marca en M1, no en M2
    assert _valor(out, "propios_1,5")["equipo"] == pytest.approx(0.0)
    assert _valor(out, "partido_3,5")["equipo"] == pytest.approx(0.0)
    assert _valor(out, "goles_favor_pp")["equipo"] == pytest.approx(0.5)


def test_ficha_goles_historico_de_la_liga(eqs, filas):
    out = eqs.ficha_goles(filas, "Beta", historico_df=_hist(filas))
    # Histórico = M1 (Alfa 2-1 Beta): Alfa y Beta con total 3, ambos marcan, ninguno invicto.
    h = {c: _valor(out, c)["historico"] for c in GOLES_CLAVES}
    assert h["partido_1,5"] == pytest.approx(100.0)
    assert h["partido_2,5"] == pytest.approx(100.0)
    assert h["partido_3,5"] == pytest.approx(0.0)
    assert h["ambos_marcan"] == pytest.approx(100.0)
    assert h["valla_invicta"] == pytest.approx(0.0)
    assert h["marca"] == pytest.approx(100.0)
    assert h["propios_1,5"] == pytest.approx(50.0)     # Alfa 100, Beta 0
    assert h["goles_favor_pp"] == pytest.approx(1.5)   # (2 + 1) / 2
    assert h["goles_contra_pp"] == pytest.approx(1.5)
    vacio = eqs.ficha_goles(filas, "Beta", historico_df=filas.iloc[0:0])
    assert vacio["historico"].isna().all()


def test_ficha_goles_respeta_la_condicion(eqs, filas):
    local = eqs.filtrar_equipos(filas, 2026, condicion="local")
    out = eqs.ficha_goles(local, "Alfa")
    # Solo M1 de local (2-1): >3,5 pasa de 50 a 0 y los goles a favor de 2,5 a 2,0.
    assert _valor(out, "partido_3,5")["equipo"] == pytest.approx(0.0)
    assert _valor(out, "goles_favor_pp")["equipo"] == pytest.approx(2.0)
    # Liga de local: Alfa 0, Beta 0 (0-0), Gama 100 (1-3) en >3,5; goles a favor 2, 0 y 1.
    assert _valor(out, "partido_3,5")["liga"] == pytest.approx(100 / 3)
    assert _valor(out, "goles_favor_pp")["liga"] == pytest.approx(1.0)


def test_ficha_goles_equipo_desconocido(eqs, filas):
    with pytest.raises(ValueError):
        eqs.ficha_goles(filas, "Inexistente")


def test_ficha_goles_no_modifica_la_entrada(eqs, filas):
    copia = filas.copy(deep=True)
    eqs.ficha_goles(filas, "Alfa", historico_df=filas)
    eqs.forma_reciente(filas, "Alfa", 5)
    pd.testing.assert_frame_equal(filas, copia)


FORMA_COLUMNAS = ["fecha", "rival", "condicion", "goles", "goles_rival", "marcador", "resultado",
                  "goles_total", "mas_2_5", "ambos_marcan", "corners_total", "tarjetas_total"]


def test_forma_reciente_alfa_del_mas_reciente_al_mas_antiguo(eqs, filas):
    f = eqs.forma_reciente(filas, "Alfa", 5)
    assert list(f.columns) == FORMA_COLUMNAS
    assert len(f) == 2  # menos partidos que la ventana: se muestran los que haya
    assert [str(d)[:10] for d in f["fecha"]] == ["2026-03-15", "2026-03-01"]
    assert list(f["rival"]) == ["Gama", "Beta"]
    assert list(f["condicion"]) == ["V", "L"]
    assert list(f["marcador"]) == ["3-1", "2-1"]
    assert list(f["resultado"]) == ["G", "G"]
    assert list(f["goles_total"]) == [4, 3]
    assert list(f["mas_2_5"]) == [True, True]
    assert list(f["ambos_marcan"]) == [True, True]
    assert list(f["corners_total"]) == [11, 10]
    assert list(f["tarjetas_total"]) == [1, 3]


def test_forma_reciente_beta_empate_y_derrota(eqs, filas):
    f = eqs.forma_reciente(filas, "Beta", 10)
    assert list(f["rival"]) == ["Gama", "Alfa"]
    assert list(f["marcador"]) == ["0-0", "1-2"]
    assert list(f["resultado"]) == ["E", "P"]
    assert list(f["goles_total"]) == [0, 3]
    assert list(f["mas_2_5"]) == [False, True]
    assert list(f["ambos_marcan"]) == [False, True]
    assert list(f["corners_total"]) == [12, 10]
    assert list(f["tarjetas_total"]) == [2, 3]


def test_forma_reciente_corta_en_la_ventana(eqs, filas):
    f = eqs.forma_reciente(filas, "Alfa", 1)
    assert len(f) == 1
    assert list(f["rival"]) == ["Gama"]  # el más reciente


def test_forma_reciente_ventana_invalida(eqs, filas):
    with pytest.raises(ValueError):
        eqs.forma_reciente(filas, "Alfa", 0)


def test_forma_reciente_equipo_desconocido(eqs, filas):
    with pytest.raises(ValueError):
        eqs.forma_reciente(filas, "Inexistente", 5)


def test_forma_reciente_respeta_la_condicion(eqs, filas):
    f = eqs.forma_reciente(eqs.filtrar_equipos(filas, 2026, condicion="visita"), "Alfa", 5)
    assert list(f["rival"]) == ["Gama"]
    assert list(f["condicion"]) == ["V"]


def test_forma_reciente_corners_y_tarjetas_sin_dato_quedan_vacios(eqs, filas):
    sin = filas.copy()
    m3 = sin["fecha"].astype(str).str[:10] == "2026-03-15"
    sin.loc[m3 & (sin["equipo"] == "Gama"), "corners"] = float("nan")
    sin.loc[m3 & (sin["equipo"] == "Alfa"), "corners_rival"] = float("nan")
    sin["tarjetas"] = sin["tarjetas"].astype(float)
    sin.loc[m3 & (sin["equipo"] == "Alfa"), "tarjetas"] = float("nan")
    f = eqs.forma_reciente(sin, "Alfa", 5)
    assert pd.isna(f["corners_total"].iloc[0])
    assert pd.isna(f["tarjetas_total"].iloc[0])
    assert f["corners_total"].iloc[1] == 10 and f["tarjetas_total"].iloc[1] == 3


def test_frase_forma_texto_exacto(eqs, filas):
    assert eqs.frase_forma(eqs.forma_reciente(filas, "Alfa", 5)) == \
        "En los últimos 2: 2G 0E 0P · más de 2,5 en 2 · ambos marcan en 2"
    assert eqs.frase_forma(eqs.forma_reciente(filas, "Beta", 5)) == \
        "En los últimos 2: 0G 1E 1P · más de 2,5 en 1 · ambos marcan en 1"


def test_partidos_unicos_agrega_goles_total_sin_cambiar_lo_demas(eqs, filas):
    u = eqs.partidos_unicos(filas)
    assert list(u["goles_total"]) == [3, 0, 4]
    assert list(u["corners_total"]) == [10, 12, 11]
    assert list(u["tarjetas_total"]) == [3, 2, 1]
