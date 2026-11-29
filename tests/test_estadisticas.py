"""E2a / S10 y S4 de odd/tasks/app-estadisticas.md: cálculos puros de app/estadisticas.py.

Sin red, sin Streamlit, sin Supabase. Datos pequeños con valores calculados a mano.
"""
import importlib
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ / "app") not in sys.path:
    sys.path.insert(0, str(RAIZ / "app"))
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))


@pytest.fixture
def est():
    return importlib.import_module("estadisticas")


def partido(temporada, local, visita, gl, gv, fin="F", fecha="2026-01-01", neutral=0):
    return {
        "temporada": temporada,
        "fecha": fecha,
        "local": local,
        "visita": visita,
        "goles_local": gl,
        "goles_visita": gv,
        "neutral": neutral,
        "fin_partido": fin,
        "total_goles": gl + gv,
    }


def cal(temporada, local, visita, wk):
    return {"temporada": temporada, "local": local, "visita": visita, "wk": wk}


# Temporada 2026, 4 partidos jugados (ningún ADJ):
#  A X 2-1 Y  total 3, ambos sí, L
#  B X 0-0 Z  total 0, ambos no, E
#  C Y 1-3 Z  total 4, ambos sí, V
#  D Z 0-2 X  total 2, ambos no, V
M26 = [
    partido(2026, "X", "Y", 2, 1),
    partido(2026, "X", "Z", 0, 0),
    partido(2026, "Y", "Z", 1, 3),
    partido(2026, "Z", "X", 0, 2),
]


@pytest.fixture
def prep26(est):
    return est.preparar(pd.DataFrame(M26))


# ---------- preparar ----------

def test_preparar_excluye_adjudicados(est):
    filas = M26 + [partido(2026, "X", "Z", 3, 0, fin="ADJ")]
    p = est.preparar(pd.DataFrame(filas))
    assert len(p) == 4
    assert "ADJ" not in set(p["fin_partido"])


def test_preparar_recalcula_total_goles(est):
    filas = [partido(2026, "X", "Y", 2, 1)]
    filas[0]["total_goles"] = 99  # valor viejo, incoherente
    p = est.preparar(pd.DataFrame(filas))
    assert p.loc[0, "total_goles"] == 3


def test_preparar_ambos_marcan_y_resultado(est, prep26):
    assert list(prep26["ambos_marcan"].astype(bool)) == [True, False, True, False]
    assert list(prep26["ambos_marcan"].map(type).unique()) == [bool]
    assert list(prep26["resultado"]) == ["L", "E", "V", "V"]


def test_preparar_sin_calendario_jornada_es_na_int64(est, prep26):
    assert str(prep26["jornada"].dtype) == "Int64"
    assert prep26["jornada"].isna().all()


def test_preparar_une_jornada_por_temporada_local_visita(est):
    calendario = pd.DataFrame([cal(2026, "X", "Y", "7"), cal(2026, "Z", "X", "12")])
    p = est.preparar(pd.DataFrame(M26), calendario)
    assert str(p["jornada"].dtype) == "Int64"
    por_par = {(r.local, r.visita): r.jornada for r in p.itertuples()}
    assert por_par[("X", "Y")] == 7
    assert por_par[("Z", "X")] == 12
    assert pd.isna(por_par[("X", "Z")])  # sin coincidencia -> <NA>
    assert pd.isna(por_par[("Y", "Z")])


def test_preparar_no_otra_temporada_en_calendario(est):
    calendario = pd.DataFrame([cal(2025, "X", "Y", "3")])
    p = est.preparar(pd.DataFrame(M26), calendario)
    assert p["jornada"].isna().all()


def test_preparar_no_muta_la_entrada(est):
    entrada = pd.DataFrame(M26 + [partido(2026, "X", "Z", 3, 0, fin="ADJ")])
    copia = entrada.copy(deep=True)
    est.preparar(entrada, pd.DataFrame([cal(2026, "X", "Y", "7")]))
    pd.testing.assert_frame_equal(entrada, copia)


def test_preparar_neutral_usa_marcador_con_local_nominal(est):
    p = est.preparar(pd.DataFrame([partido(2026, "X", "Y", 0, 1, neutral=1)]))
    assert p.loc[0, "resultado"] == "V"


# ---------- historico / filtrar ----------

def test_historico_solo_temporadas_anteriores(est):
    df = est.preparar(pd.DataFrame([
        partido(2024, "X", "Y", 1, 0),
        partido(2025, "X", "Y", 1, 1),
        partido(2026, "X", "Y", 2, 2),
        partido(2027, "X", "Y", 0, 0),
    ]))
    h = est.historico(df, 2026)
    assert sorted(h["temporada"].unique()) == [2024, 2025]
    assert len(h) == 2


def test_historico_vacio_para_primera_temporada(est):
    df = est.preparar(pd.DataFrame([partido(2020, "X", "Y", 1, 0)]))
    assert len(est.historico(df, 2020)) == 0


def test_filtrar_temporada(est):
    df = est.preparar(pd.DataFrame([
        partido(2025, "X", "Y", 1, 0),
        partido(2026, "X", "Y", 1, 0),
    ]))
    f = est.filtrar(df, 2026)
    assert list(f["temporada"]) == [2026]


def test_filtrar_jornadas_limites_inclusivos(est):
    # jornadas: X-Y=3, X-Z=5, Y-Z=7, Z-X=9
    calendario = pd.DataFrame([cal(2026, "X", "Y", "3"), cal(2026, "X", "Z", "5"),
                               cal(2026, "Y", "Z", "7"), cal(2026, "Z", "X", "9")])
    rows = [partido(2026, "X", "Y", 1, 0), partido(2026, "X", "Z", 1, 0),
            partido(2026, "Y", "Z", 1, 0), partido(2026, "Z", "X", 1, 0)]
    p = est.preparar(pd.DataFrame(rows), calendario)
    f = est.filtrar(p, 2026, jornada_desde=3, jornada_hasta=7)
    assert sorted(zip(f["local"], f["visita"])) == [("X", "Y"), ("X", "Z"), ("Y", "Z")]


def test_filtrar_con_limite_excluye_na_sin_limite_no(est):
    calendario = pd.DataFrame([cal(2026, "X", "Y", "4")])
    rows = [partido(2026, "X", "Y", 1, 0), partido(2026, "Y", "Z", 1, 0)]
    p = est.preparar(pd.DataFrame(rows), calendario)
    assert len(est.filtrar(p, 2026)) == 2
    assert len(est.filtrar(p, 2026, jornada_desde=1)) == 1  # el NA sale
    assert len(est.filtrar(p, 2026, jornada_hasta=10)) == 1
    assert list(est.filtrar(p, 2026, jornada_desde=4, jornada_hasta=4)["local"]) == ["X"]


# ---------- métricas de porcentaje ----------

def test_pct_mas_de(est, prep26):
    # totales 3, 0, 4, 2
    assert est.pct_mas_de(prep26, 1.5) == pytest.approx(75.0)  # 3, 4, 2 > 1.5
    assert est.pct_mas_de(prep26, 2.5) == pytest.approx(50.0)
    assert est.pct_mas_de(prep26, 3.5) == pytest.approx(25.0)


def test_pct_ambos_marcan(est, prep26):
    # A y C
    assert est.pct_ambos_marcan(prep26) == pytest.approx(50.0)


def test_goles_por_partido(est, prep26):
    # (3+0+4+2)/4
    assert est.goles_por_partido(prep26) == pytest.approx(2.25)


def test_pct_resultados(est, prep26):
    r = est.pct_resultados(prep26)
    assert set(r) == {"L", "E", "V"}
    assert r["L"] == pytest.approx(25.0)
    assert r["E"] == pytest.approx(25.0)
    assert r["V"] == pytest.approx(50.0)


def test_metricas_vacias_devuelven_none(est):
    vacio = est.preparar(pd.DataFrame(M26)).iloc[0:0]
    assert est.pct_mas_de(vacio, 2.5) is None
    assert est.pct_ambos_marcan(vacio) is None
    assert est.goles_por_partido(vacio) is None
    assert est.pct_resultados(vacio) == {"L": None, "E": None, "V": None}


def test_delta(est):
    assert est.delta(50.0, 25.0) == pytest.approx(25.0)
    assert est.delta(None, 25.0) is None
    assert est.delta(25.0, None) is None
    assert est.delta(None, None) is None


# ---------- por_temporada ----------

def test_por_temporada_columnas_y_orden(est):
    df = est.preparar(pd.DataFrame(M26 + [
        partido(2025, "X", "Y", 1, 0),
        partido(2025, "Y", "X", 2, 2),
    ]))
    t = est.por_temporada(df)
    assert list(t.columns) == [
        "temporada", "partidos", "goles_pp", "goles_local_pp", "goles_visita_pp",
        "pct_mas_1_5", "pct_mas_2_5", "pct_mas_3_5", "pct_ambos_marcan",
        "pct_local", "pct_empate", "pct_visita",
    ]
    assert list(t["temporada"]) == [2025, 2026]


def test_por_temporada_valores_2026(est):
    df = est.preparar(pd.DataFrame(M26))
    fila = est.por_temporada(df).set_index("temporada").loc[2026]
    assert fila["partidos"] == 4
    assert fila["goles_pp"] == pytest.approx(2.25)
    assert fila["goles_local_pp"] == pytest.approx(3 / 4)   # 2+0+1+0
    assert fila["goles_visita_pp"] == pytest.approx(6 / 4)  # 1+0+3+2
    assert fila["pct_mas_1_5"] == pytest.approx(75.0)  # 3, 4, 2 > 1.5
    assert fila["pct_mas_2_5"] == pytest.approx(50.0)
    assert fila["pct_mas_3_5"] == pytest.approx(25.0)
    assert fila["pct_ambos_marcan"] == pytest.approx(50.0)
    assert fila["pct_local"] == pytest.approx(25.0)
    assert fila["pct_empate"] == pytest.approx(25.0)
    assert fila["pct_visita"] == pytest.approx(50.0)


def test_por_temporada_valores_2025(est):
    # 1-0 (L, total 1, btts no) ; 2-2 (E, total 4, btts sí)
    df = est.preparar(pd.DataFrame([
        partido(2025, "X", "Y", 1, 0),
        partido(2025, "Y", "X", 2, 2),
    ]))
    fila = est.por_temporada(df).set_index("temporada").loc[2025]
    assert fila["partidos"] == 2
    assert fila["goles_pp"] == pytest.approx(2.5)
    assert fila["goles_local_pp"] == pytest.approx(1.5)   # (1+2)/2
    assert fila["goles_visita_pp"] == pytest.approx(1.0)  # (0+2)/2
    assert fila["pct_mas_1_5"] == pytest.approx(50.0)
    assert fila["pct_mas_2_5"] == pytest.approx(50.0)
    assert fila["pct_mas_3_5"] == pytest.approx(50.0)  # 4 > 3.5, 1 no
    assert fila["pct_ambos_marcan"] == pytest.approx(50.0)
    assert fila["pct_local"] == pytest.approx(50.0)
    assert fila["pct_empate"] == pytest.approx(50.0)
    assert fila["pct_visita"] == pytest.approx(0.0)


# ---------- por_jornada ----------

GOLES_J = [1, 3, 2, 4, 0, 6]  # jornadas 1..6, un partido por jornada


def serie_jornadas(goles=GOLES_J, con_na=True):
    rows, cals = [], []
    for k, g in enumerate(goles, start=1):
        rows.append(partido(2026, f"L{k}", f"V{k}", g, 0))
        cals.append(cal(2026, f"L{k}", f"V{k}", str(k)))
    if con_na:  # partido sin jornada: debe ignorarse
        rows.append(partido(2026, "LN", "VN", 9, 0))
    return rows, cals


def jornadas_df(est, goles=GOLES_J, con_na=True):
    rows, cals = serie_jornadas(goles, con_na)
    return est.preparar(pd.DataFrame(rows), pd.DataFrame(cals))


def ewm_ref(xs, halflife=3):
    """Referencia explícita de ewm(halflife, adjust=True) hacia atrás."""
    r = 0.5 ** (1 / halflife)
    num = den = 0.0
    salida = []
    for x in xs:
        num = num * r + x
        den = den * r + 1.0
        salida.append(num / den)
    return salida


def test_por_jornada_columnas_orden_y_na_ignorado(est):
    j = est.por_jornada(jornadas_df(est), "ultimos_5")
    assert list(j.columns) == ["jornada", "partidos", "goles_pp", "forma"]
    assert list(j["jornada"]) == [1, 2, 3, 4, 5, 6]
    assert list(j["partidos"]) == [1] * 6
    assert list(j["goles_pp"]) == pytest.approx([float(g) for g in GOLES_J])


def test_por_jornada_ultimos_5(est):
    j = est.por_jornada(jornadas_df(est), "ultimos_5")
    # medias de ventana 5 con min_periods=1: 1, 2, 2, 2.5, 2.0, (3+2+4+0+6)/5
    assert list(j["forma"]) == pytest.approx([1.0, 2.0, 2.0, 2.5, 2.0, 3.0])


def test_por_jornada_ultimos_10(est):
    j = est.por_jornada(jornadas_df(est), "ultimos_10")
    # acumulada (ventana 10 > 6 jornadas): 1, 2, 2, 2.5, 2.0, 16/6
    assert list(j["forma"]) == pytest.approx([1.0, 2.0, 2.0, 2.5, 2.0, 16 / 6])


def test_por_jornada_ponderada_ewm(est):
    j = est.por_jornada(jornadas_df(est), "ponderada")
    assert list(j["forma"]) == pytest.approx(ewm_ref(GOLES_J, 3))


def test_por_jornada_ventana_desconocida(est):
    with pytest.raises(ValueError):
        est.por_jornada(jornadas_df(est), "ultimos_7")


@pytest.mark.parametrize("ventana", ["ultimos_5", "ultimos_10", "ponderada"])
def test_por_jornada_no_usa_jornadas_posteriores(est, ventana):
    """S4: cambiar una jornada posterior no altera la forma de las anteriores."""
    base = est.por_jornada(jornadas_df(est), ventana).set_index("jornada")["forma"]

    cambiada = list(GOLES_J)
    cambiada[5] = 100  # jornada 6
    j2 = est.por_jornada(jornadas_df(est, cambiada), ventana).set_index("jornada")["forma"]
    assert list(j2.loc[1:5]) == pytest.approx(list(base.loc[1:5]))

    cambiada = list(GOLES_J)
    cambiada[3] = 50  # jornada 4
    j3 = est.por_jornada(jornadas_df(est, cambiada), ventana).set_index("jornada")["forma"]
    assert list(j3.loc[1:3]) == pytest.approx(list(base.loc[1:3]))


# ---------- ranking_equipos ----------

# X-Y 2-0 ; Y-Z 1-1 ; Z-X 3-1 ; X-Z 0-0 (local primero)
M_RANK = [
    partido(2026, "X", "Y", 2, 0),
    partido(2026, "Y", "Z", 1, 1),
    partido(2026, "Z", "X", 3, 1),
    partido(2026, "X", "Z", 0, 0),
]


@pytest.fixture
def ranking(est):
    return est.ranking_equipos(est.preparar(pd.DataFrame(M_RANK)), 1.5).set_index("equipo")


def test_ranking_columnas(est):
    r = est.ranking_equipos(est.preparar(pd.DataFrame(M_RANK)), 1.5)
    assert list(r.columns) == [
        "equipo", "pj", "gf_pp", "gc_pp", "pct_linea", "pct_linea_local",
        "pct_linea_visita", "pct_ambos_marcan", "pct_valla_invicta",
    ]


def test_ranking_equipo_x(ranking):
    # partidos: 2-0 (L, total 2), 3-1 (V, total 4), 0-0 (L, total 0)
    x = ranking.loc["X"]
    assert x["pj"] == 3
    assert x["gf_pp"] == pytest.approx(1.0)                  # (2+1+0)/3
    assert x["gc_pp"] == pytest.approx(1.0)                  # (0+3+0)/3
    assert x["pct_linea"] == pytest.approx(200 / 3)          # 2 de 3 > 1.5
    assert x["pct_linea_local"] == pytest.approx(50.0)       # 2-0 sí, 0-0 no
    assert x["pct_linea_visita"] == pytest.approx(100.0)     # 3-1 sí
    assert x["pct_ambos_marcan"] == pytest.approx(100 / 3)   # solo 3-1
    assert x["pct_valla_invicta"] == pytest.approx(200 / 3)  # 2-0 y 0-0


def test_ranking_equipo_y(ranking):
    # X-Y 2-0 (Y visita), Y-Z 1-1 (Y local)
    y = ranking.loc["Y"]
    assert y["pj"] == 2
    assert y["gf_pp"] == pytest.approx(0.5)                  # (0+1)/2
    assert y["gc_pp"] == pytest.approx(1.5)                  # (2+1)/2
    assert y["pct_linea"] == pytest.approx(100.0)
    assert y["pct_linea_local"] == pytest.approx(100.0)
    assert y["pct_linea_visita"] == pytest.approx(100.0)
    assert y["pct_ambos_marcan"] == pytest.approx(50.0)      # 1-1 sí, 2-0 no
    assert y["pct_valla_invicta"] == pytest.approx(0.0)


def test_ranking_equipo_z(ranking):
    # Y-Z 1-1 (Z visita), Z-X 3-1 (Z local), X-Z 0-0 (Z visita)
    z = ranking.loc["Z"]
    assert z["pj"] == 3
    assert z["gf_pp"] == pytest.approx(4 / 3)                # (1+3+0)/3
    assert z["gc_pp"] == pytest.approx(2 / 3)                # (1+1+0)/3
    assert z["pct_linea"] == pytest.approx(200 / 3)          # 1-1 sí (total 2), 3-1 sí, 0-0 no
    assert z["pct_linea_local"] == pytest.approx(100.0)      # 3-1 sí
    assert z["pct_linea_visita"] == pytest.approx(50.0)     # 1-1 sí, 0-0 no
    assert z["pct_ambos_marcan"] == pytest.approx(200 / 3)   # 1-1 y 3-1
    assert z["pct_valla_invicta"] == pytest.approx(100 / 3)  # solo X-Z 0-0


def test_ranking_orden_pct_desc_y_equipo_asc(est):
    # Empate en pct_linea entre dos equipos -> orden alfabético.
    rows = [partido(2026, "B", "A", 2, 0), partido(2026, "A", "B", 0, 0)]
    r = est.ranking_equipos(est.preparar(pd.DataFrame(rows)), 1.5)
    assert list(r["equipo"]) == ["A", "B"]  # ambos 50 % -> asc
    assert list(r["pct_linea"]) == pytest.approx([50.0, 50.0])


def test_ranking_equipo_sin_partidos_de_local(est):
    rows = [partido(2026, "X", "W", 2, 0)]
    r = est.ranking_equipos(est.preparar(pd.DataFrame(rows)), 1.5).set_index("equipo")
    assert r.loc["W", "pj"] == 1
    v = r.loc["W", "pct_linea_local"]
    assert v is None or pd.isna(v)


# ---------- distribucion_goles ----------

def test_distribucion_goles_siete_filas_y_colas(est):
    # totales 0,1,1,2,3,4,5,6,7,8
    totales = [(0, 0), (1, 0), (0, 1), (2, 0), (3, 0), (2, 2), (5, 0), (6, 0), (7, 0), (8, 0)]
    rows = [partido(2026, "X", "Y", a, b) for a, b in totales]
    d = est.distribucion_goles(est.preparar(pd.DataFrame(rows)))
    assert list(d["goles"]) == ["0", "1", "2", "3", "4", "5", "6+"]
    pct = dict(zip(d["goles"], d["pct"]))
    assert pct["0"] == pytest.approx(10.0)
    assert pct["1"] == pytest.approx(20.0)
    assert pct["2"] == pytest.approx(10.0)
    assert pct["3"] == pytest.approx(10.0)
    assert pct["4"] == pytest.approx(10.0)
    assert pct["5"] == pytest.approx(10.0)
    assert pct["6+"] == pytest.approx(30.0)  # 6, 7, 8


def test_distribucion_goles_rellena_faltantes_con_cero(est):
    rows = [partido(2026, "X", "Y", 0, 0), partido(2026, "X", "Y", 0, 0)]
    d = est.distribucion_goles(est.preparar(pd.DataFrame(rows)))
    assert list(d["goles"]) == ["0", "1", "2", "3", "4", "5", "6+"]
    pct = dict(zip(d["goles"], d["pct"]))
    assert pct["0"] == pytest.approx(100.0)
    assert all(pct[k] == 0.0 for k in ["1", "2", "3", "4", "5", "6+"])


# ---------- fmt_num ----------

def test_fmt_num_coma_decimal(est):
    assert est.fmt_num(54.4) == "54,4"
    assert est.fmt_num(2.857, 2) == "2,86"
    assert est.fmt_num(2.0) == "2,0"


def test_fmt_num_none(est):
    assert est.fmt_num(None) == "—"
    assert est.fmt_num(None, 2) == "—"


# ---------- cruce con datos reales (offline) ----------

RESULTADOS = RAIZ / "resultados_chile.csv"
FBREF_2026 = RAIZ / "fuentes" / "fbref_chile_2026.csv"


@pytest.fixture
def reales_2026_raw():
    d = pd.read_csv(RESULTADOS)
    return d[d["temporada"] == 2026]


def test_real_2026_tiene_adjudicados_y_se_excluyen(est, reales_2026_raw):
    # Hallazgo: resultados_chile.csv tiene 2 partidos ADJ en 2026 (206 filas, 204 jugados).
    assert (reales_2026_raw["fin_partido"] == "ADJ").sum() == 2
    p = est.preparar(pd.read_csv(RESULTADOS))
    assert (p["fin_partido"] == "ADJ").sum() == 0
    assert int((p["temporada"] == 2026).sum()) == 204


def test_real_2026_por_temporada_con_exclusion_adj(est):
    """Valores de 2026 sin ADJ. datos-reales.json (over25 54.4, btts 53.4) se calculó
    incluyendo los 2 ADJ; con la regla S10 los valores son los de abajo."""
    p = est.preparar(pd.read_csv(RESULTADOS))
    fila = est.por_temporada(p).set_index("temporada").loc[2026]
    assert fila["partidos"] == 204
    assert round(fila["goles_pp"], 2) == 2.86
    assert round(fila["pct_mas_2_5"], 1) == 53.9
    assert round(fila["pct_ambos_marcan"], 1) == 53.9
    assert round(fila["pct_local"], 1) == 47.1


def test_real_2026_coincide_con_datos_reales_si_se_incluyen_adj(est, reales_2026_raw):
    """Con todas las filas (incluidos ADJ) sí cuadra con design/tendencias-liga/datos-reales.json."""
    crudo = reales_2026_raw.copy()
    crudo["total_goles"] = crudo["goles_local"] + crudo["goles_visita"]
    crudo["ambos"] = (crudo["goles_local"] > 0) & (crudo["goles_visita"] > 0)
    assert len(crudo) == 206
    assert round(crudo["total_goles"].mean(), 2) == 2.86
    assert round((crudo["total_goles"] > 2.5).mean() * 100, 1) == 54.4
    assert round(crudo["ambos"].mean() * 100, 1) == 53.4
    assert round((crudo["goles_local"] > crudo["goles_visita"]).mean() * 100, 1) == 47.1


def test_real_2026_jornada_con_fbref(est, reales_2026_raw):
    equipos = importlib.import_module("equipos")
    eq = equipos.cargar_equivalencias("csv")
    fb = pd.read_csv(FBREF_2026).rename(columns={"Home": "local", "Away": "visita"})
    fb = equipos.homologar(fb, ["local", "visita"], eq)
    calendario = pd.DataFrame({
        "temporada": 2026,
        "local": fb["local"],
        "visita": fb["visita"],
        "wk": fb["Wk"].astype(str),
    })
    p = est.preparar(pd.read_csv(RESULTADOS), calendario)
    p26 = p[p["temporada"] == 2026]
    con_jornada = p26["jornada"].notna().sum()
    assert len(p26) == 204
    assert con_jornada / len(p26) >= 0.95
