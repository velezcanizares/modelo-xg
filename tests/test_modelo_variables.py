"""Pruebas RED de ``modelo/variables.py`` (M1, specs S3-S5, S12).

Contrato que debe cumplir ``modelo/variables.py`` (pandas puro, sin Streamlit ni red):

- ``IDENTIFICADORES``: temporada, fecha, local, visita, equipo, rival, arbitro.
- ``OBJETIVOS``: goles, goles_rival, tarjetas, tarjetas_rival, corners, corners_rival,
  tiros_arco, tiros_arco_rival, faltas, faltas_rival.
- ``DICCIONARIO: dict[str, dict]``: una entrada por columna de variable generada, con
  las claves ``definicion``, ``fuente``, ``momento`` (= "antes del partido") y ``faltantes``.
- ``EXCLUIDAS: dict[str, str]``: claves ``clima``, ``alineaciones``, ``historial directo``
  con el motivo como valor.

- ``filas_equipo_partido(partidos, estadisticas=None, eventos=None, calendario=None)``:
  * ``partidos``: temporada, fecha, local, visita, goles_local, goles_visita, neutral,
    fin_partido. Los ADJ no generan filas.
  * ``estadisticas``: temporada, local, visita, equipo, corners, tiros_al_arco, faltas
    (una fila por equipo y partido). Sin estadísticas, los objetivos quedan NaN.
  * ``eventos``: temporada, local, visita, equipo, tipo. Cuentan como tarjeta
    "amarilla", "segunda_amarilla" y "roja"; otros tipos se ignoran. Un partido sin
    eventos da NaN (no cero).
  * ``calendario``: temporada, local, visita, arbitro.
  * Salida: una fila por (partido no ADJ, equipo), ordenada por fecha, local, equipo,
    con temporada, fecha, local, visita, equipo, rival, es_local (1/0), neutral, arbitro
    y los objetivos.

- ``construir_variables(filas, vida_media=5, k_shrink=5)``: las mismas filas más las
  variables. Cada variable usa solo filas previas (fecha estrictamente anterior):
  * ewm: peso w = 0.5 ** (edad / vida_media), edad 0 = partido previo más reciente.
    Solo cuentan filas previas con valor no NaN.
  * shrinkage: (sum(w*x) + k_shrink*liga) / (sum(w) + k_shrink), donde liga es el
    promedio de la columna objetivo en filas con fecha < d. Sin historial: liga.
  * gf_cond_ewm / gc_cond_ewm: igual, usando solo partidos previos con la misma es_local.
  * riv_<variable>: la misma variable del rival, calculada sobre su propio historial.
  * dias_descanso: días desde el último partido previo (NaN si no hay).
  * n_previos_temporada: partidos previos del equipo en la misma temporada.
  * liga_goles_pp, liga_tarjetas_pp, liga_corners_pp: promedio previo por fila.
  * arbitro_tarjetas: (sum(tarjetas de filas previas del mismo árbitro) + k*liga_tarjetas_pp)
    / (n_previos_arbitro + k). Sin árbitro: liga_tarjetas_pp.
  * sin_historial: 1 si el equipo no tiene partidos previos (y la variable toma el valor de liga).

Casos cubiertos: S5.1 (perturbación anti-fuga), S5.2 (diccionario ↔ columnas), S5.3 (sin
historial), árbitro (solo previos, NaN-safe), ADJ fuera de filas e historial, no mutación,
orden de salida, sin eventos pre-2024 como NaN, fórmula con dos partidos previos y smoke
sobre ``resultados_chile.csv``. No hay red ni Supabase.
"""

import copy
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from modelo.variables import (
    DICCIONARIO,
    EXCLUIDAS,
    IDENTIFICADORES,
    OBJETIVOS,
    construir_variables,
    filas_equipo_partido,
)

RAIZ = Path(__file__).resolve().parent.parent
VIDA = 5
K = 5

BASE12 = [
    "gf_ewm", "gc_ewm", "gf_cond_ewm", "gc_cond_ewm",
    "tarj_ewm", "tarj_rival_ewm", "corners_ewm", "corners_rival_ewm",
    "arco_ewm", "arco_rival_ewm", "faltas_ewm", "faltas_rival_ewm",
]
RIV12 = ["riv_" + c for c in BASE12]
CONTEXTO = [
    "es_local", "neutral", "dias_descanso", "n_previos_temporada",
    "liga_goles_pp", "liga_tarjetas_pp", "liga_corners_pp",
    "arbitro_tarjetas", "sin_historial",
]
FEATURES = BASE12 + RIV12 + CONTEXTO
OBJETIVO_DE = {
    "gf_ewm": "goles", "gc_ewm": "goles_rival",
    "gf_cond_ewm": "goles", "gc_cond_ewm": "goles_rival",
    "tarj_ewm": "tarjetas", "tarj_rival_ewm": "tarjetas_rival",
    "corners_ewm": "corners", "corners_rival_ewm": "corners_rival",
    "arco_ewm": "tiros_arco", "arco_rival_ewm": "tiros_arco_rival",
    "faltas_ewm": "faltas", "faltas_rival_ewm": "faltas_rival",
}
CLAVE = ["fecha", "local", "visita", "equipo"]

# temporada, fecha, local, visita, goles_local, goles_visita, neutral, fin_partido, arbitro
PARTIDOS = [
    (2025, "2025-03-01", "A", "B", 2, 0, 0, "F", "R1"),   # 0
    (2025, "2025-03-01", "C", "D", 1, 1, 0, "F", "R2"),   # 1 mismo día que 0
    (2025, "2025-03-08", "B", "C", 0, 1, 0, "F", "R1"),   # 2
    (2025, "2025-03-08", "A", "D", 3, 1, 0, "F", None),   # 3 sin árbitro; mismo día que 2
    (2025, "2025-03-15", "D", "B", 2, 2, 0, "F", "R1"),   # 4
    (2025, "2025-03-22", "B", "A", 1, 1, 0, "F", "R2"),   # 5
    (2025, "2025-03-22", "A", "C", 3, 0, 0, "ADJ", "R2"), # 6 adjudicado: se excluye
    (2025, "2025-03-29", "D", "C", 0, 3, 0, "F", "R1"),   # 7
    (2025, "2025-03-29", "E", "A", 0, 4, 1, "F", "R3"),   # 8 E sin historial
]


def F(texto):
    return pd.Timestamp(texto)


def _entrada(eventos_desde=0):
    """Entrada completa. ``eventos_desde``: índice del primer partido con eventos (antes = NaN)."""
    p = pd.DataFrame(
        PARTIDOS,
        columns=["temporada", "fecha", "local", "visita", "goles_local",
                 "goles_visita", "neutral", "fin_partido", "arbitro"],
    ).drop(columns="arbitro")
    p["fecha"] = pd.to_datetime(p["fecha"])
    est, ev, cal = [], [], []
    for i, (t, _f, l, v, _gl, _gv, _n, _fin, arb) in enumerate(PARTIDOS):
        cal.append((t, l, v, arb))
        est.append((t, l, v, l, 3 + i % 4, 4 + i % 2, 10 + i % 3))
        est.append((t, l, v, v, 5 - i % 3, 3 + i % 3, 11 - i % 2))
        if i >= eventos_desde:
            ev += [(t, l, v, l, "gol")]
            ev += [(t, l, v, l, "amarilla")] * (i % 3)
            ev += [(t, l, v, v, "amarilla")] * ((i + 1) % 3)
            if i == 4:
                ev.append((t, l, v, l, "roja"))
            if i == 2:
                ev.append((t, l, v, v, "segunda_amarilla"))
    return {
        "partidos": p,
        "estadisticas": pd.DataFrame(
            est, columns=["temporada", "local", "visita", "equipo",
                          "corners", "tiros_al_arco", "faltas"]),  # nombre real de la tabla
        "eventos": pd.DataFrame(ev, columns=["temporada", "local", "visita", "equipo", "tipo"]),
        "calendario": pd.DataFrame(cal, columns=["temporada", "local", "visita", "arbitro"]),
    }


def _construir(entrada=None):
    entrada = entrada if entrada is not None else _entrada()
    return construir_variables(filas_equipo_partido(**entrada))


def _fila(df, fecha, local, equipo):
    s = df[(df["fecha"] == F(fecha)) & (df["local"] == local) & (df["equipo"] == equipo)]
    assert len(s) == 1, f"se esperaba una fila para {fecha} {local} {equipo}, hay {len(s)}"
    return s.iloc[0]


def _mismo(a, b):
    return np.allclose(np.asarray(a, dtype=float), np.asarray(b, dtype=float), equal_nan=True)


def _liga(filas, d, objetivo):
    previas = filas.loc[filas["fecha"] < d, objetivo].dropna()
    return previas.mean() if len(previas) else np.nan


def _ewm(valores, liga):
    x = pd.Series(valores).dropna().to_numpy(dtype=float)
    n = len(x)
    w = 0.5 ** (np.arange(n)[::-1] / VIDA)  # la última fila previa tiene edad 0
    return (np.sum(w * x) + K * liga) / (np.sum(w) + K)


def _esperado_ewm(filas, equipo, d, objetivo, cond=None):
    previas = filas[(filas["equipo"] == equipo) & (filas["fecha"] < d)].sort_values("fecha")
    if cond is not None:
        previas = previas[previas["es_local"] == cond]
    return _ewm(previas[objetivo], _liga(filas, d, objetivo))


def _tarjetas_evento(entrada, local, visita, equipo):
    ev = entrada["eventos"]
    s = ev[(ev["local"] == local) & (ev["visita"] == visita) & (ev["equipo"] == equipo)]
    return int(s["tipo"].isin(["amarilla", "segunda_amarilla", "roja"]).sum())


# ---------------------------------------------------------------- filas_equipo_partido


def test_filas_una_por_equipo_y_partido_sin_adj():
    entrada = _entrada()
    filas = filas_equipo_partido(**entrada)
    assert len(filas) == 2 * 8  # 9 partidos, 1 ADJ
    assert not ((filas["local"] == "A") & (filas["visita"] == "C")).any()

    loc = _fila(filas, "2025-03-01", "A", "A")
    vis = _fila(filas, "2025-03-01", "A", "B")
    assert loc["rival"] == "B" and loc["es_local"] == 1 and loc["neutral"] == 0
    assert vis["rival"] == "A" and vis["es_local"] == 0
    assert loc["goles"] == 2 and loc["goles_rival"] == 0
    assert vis["goles"] == 0 and vis["goles_rival"] == 2
    assert loc["arbitro"] == "R1"
    assert _fila(filas, "2025-03-29", "E", "E")["neutral"] == 1


def test_filas_objetivos_desde_estadisticas_y_eventos():
    entrada = _entrada()
    filas = filas_equipo_partido(**entrada)
    est = entrada["estadisticas"]
    st_a = est[(est["local"] == "A") & (est["visita"] == "B") & (est["equipo"] == "A")].iloc[0]
    st_b = est[(est["local"] == "A") & (est["visita"] == "B") & (est["equipo"] == "B")].iloc[0]
    loc = _fila(filas, "2025-03-01", "A", "A")
    vis = _fila(filas, "2025-03-01", "A", "B")
    assert loc["corners"] == st_a["corners"] and loc["corners_rival"] == st_b["corners"]
    assert loc["tiros_arco"] == st_a["tiros_al_arco"] and vis["tiros_arco_rival"] == st_a["tiros_al_arco"]
    assert loc["faltas"] == st_a["faltas"] and loc["faltas_rival"] == st_b["faltas"]
    assert loc["tarjetas"] == _tarjetas_evento(entrada, "A", "B", "A")
    assert vis["tarjetas_rival"] == _tarjetas_evento(entrada, "A", "B", "A")


def test_sin_eventos_ni_estadisticas_da_nan_y_no_cero():
    filas = filas_equipo_partido(**_entrada(eventos_desde=2))
    previo = _fila(filas, "2025-03-01", "A", "A")  # partido 0, sin eventos
    assert pd.isna(previo["tarjetas"]) and pd.isna(previo["tarjetas_rival"])
    con = _fila(filas, "2025-03-08", "B", "B")     # partido 2, con eventos
    assert not pd.isna(con["tarjetas"])

    entrada = _entrada()
    entrada["estadisticas"] = None
    sin_stats = filas_equipo_partido(**entrada)
    assert sin_stats["corners"].isna().all() and sin_stats["faltas_rival"].isna().all()


def test_filas_no_mutan_entradas_y_salen_ordenadas():
    entrada = _entrada()
    copia = copy.deepcopy(entrada)
    filas = filas_equipo_partido(**entrada)
    for clave in entrada:
        pd.testing.assert_frame_equal(entrada[clave], copia[clave])
    clave = list(zip(filas["fecha"], filas["local"], filas["equipo"]))
    assert clave == sorted(clave)


# ---------------------------------------------------------------- construir_variables


def test_no_muta_filas_y_salida_ordenada():
    filas = filas_equipo_partido(**_entrada())
    copia = filas.copy(deep=True)
    out = construir_variables(filas)
    pd.testing.assert_frame_equal(filas, copia)
    clave = list(zip(out["fecha"], out["local"], out["equipo"]))
    assert clave == sorted(clave)
    assert len(out) == len(filas)


def test_perturbacion_no_cambia_pasado_y_si_futuro():
    """S5.1: cambios en el partido 2 (2025-03-08) no tocan filas con fecha ≤ 2025-03-08."""
    d = F("2025-03-08")
    base = _entrada()
    cambiada = copy.deepcopy(base)
    p = cambiada["partidos"]
    idx = (p["fecha"] == d) & (p["local"] == "B") & (p["visita"] == "C")
    p.loc[idx, ["goles_local", "goles_visita"]] = [3, 4]
    est = cambiada["estadisticas"]
    est.loc[(est["local"] == "B") & (est["visita"] == "C") & (est["equipo"] == "B"), "corners"] = 20
    extra = pd.DataFrame(
        [(2025, "A", "D", "A", "roja"), (2025, "A", "D", "D", "amarilla")],
        columns=["temporada", "local", "visita", "equipo", "tipo"],
    )
    cambiada["eventos"] = pd.concat([cambiada["eventos"], extra], ignore_index=True)

    antes = _construir(base)
    despues = _construir(cambiada)
    m = antes.merge(despues, on=CLAVE, suffixes=("_a", "_d"), how="outer", indicator=True)
    assert (m["_merge"] == "both").all()

    pasado = m[m["fecha"] <= d]
    assert len(pasado) > 0
    for col in FEATURES:
        assert _mismo(pasado[col + "_a"], pasado[col + "_d"]), f"{col} cambió en el pasado"

    futuro = m[(m["fecha"] > d) & (m["equipo"] == "B")]
    fila_b = futuro[(futuro["fecha"] == F("2025-03-15")) & (futuro["local"] == "D")]
    assert not _mismo(fila_b["gf_ewm_a"], fila_b["gf_ewm_d"]), "gf_ewm de B no cambió después"
    cambios_futuros = [c for c in FEATURES
                       if not _mismo(m.loc[m["fecha"] > d, c + "_a"], m.loc[m["fecha"] > d, c + "_d"])]
    assert cambios_futuros, "ninguna variable posterior cambió"


def test_diccionario_coincide_con_columnas_generadas():
    """S5.2: diccionario y columnas generadas coinciden exactamente."""
    out = _construir()
    generadas = set(out.columns) - set(IDENTIFICADORES) - set(OBJETIVOS)
    assert set(DICCIONARIO) == generadas
    assert set(DICCIONARIO) == set(FEATURES)


def test_entradas_del_diccionario_completas():
    for nombre, entrada in DICCIONARIO.items():
        for clave in ("definicion", "fuente", "momento", "faltantes"):
            assert clave in entrada, f"{nombre} sin {clave}"
        assert entrada["momento"] == "antes del partido", nombre


def test_excluidas_con_motivo():
    for clave in ("clima", "alineaciones", "historial directo"):
        assert clave in EXCLUIDAS, clave
        assert isinstance(EXCLUIDAS[clave], str) and EXCLUIDAS[clave].strip()


def test_identificadores_y_objetivos_son_columnas_de_filas():
    filas = filas_equipo_partido(**_entrada())
    for c in list(IDENTIFICADORES) + list(OBJETIVOS):
        assert c in filas.columns, c


def test_equipo_sin_historial_usa_liga_y_queda_marcado():
    """S5.3: E juega solo el 2025-03-29; sin_historial == 1 y features = liga."""
    filas = filas_equipo_partido(**_entrada())
    out = construir_variables(filas)
    d = F("2025-03-29")
    fila = _fila(out, "2025-03-29", "E", "E")
    assert fila["sin_historial"] == 1
    assert fila["n_previos_temporada"] == 0
    assert pd.isna(fila["dias_descanso"])
    for col, obj in OBJETIVO_DE.items():
        assert _mismo(fila[col], _liga(filas, d, obj)), col
    assert _mismo(fila["liga_goles_pp"], _liga(filas, d, "goles"))
    assert _fila(out, "2025-03-29", "E", "A")["sin_historial"] == 0


def test_shrinkage_y_recencia_con_dos_partidos_previos():
    """Fórmula a mano: A (visita) en 2025-03-22 tiene previos 2025-03-01 (2 goles) y 2025-03-08 (3)."""
    filas = filas_equipo_partido(**_entrada())
    out = construir_variables(filas, vida_media=5, k_shrink=5)
    d = F("2025-03-22")
    fila = _fila(out, "2025-03-22", "B", "A")
    liga = _liga(filas, d, "goles")
    w = 0.5 ** (1 / 5)
    esperado = (3 * 1.0 + 2 * w + 5 * liga) / (1 + w + 5)
    assert fila["gf_ewm"] == pytest.approx(esperado)
    assert fila["n_previos_temporada"] == 2
    assert fila["dias_descanso"] == 14
    assert fila["es_local"] == 0
    assert fila["liga_goles_pp"] == pytest.approx(liga)


def test_cada_variable_coincide_con_la_formula_del_contrato():
    filas = filas_equipo_partido(**_entrada())
    out = construir_variables(filas)
    for _, r in out.iterrows():
        d = r["fecha"]
        for col, obj in OBJETIVO_DE.items():
            cond = r["es_local"] if col.endswith("cond_ewm") else None
            esperado = _esperado_ewm(filas, r["equipo"], d, obj, cond)
            assert _mismo(r[col], esperado), (col, d, r["local"], r["equipo"])

        previas = filas[(filas["equipo"] == r["equipo"]) & (filas["fecha"] < d)]
        assert int(r["sin_historial"]) == int(len(previas) == 0)
        assert int(r["n_previos_temporada"]) == int((previas["temporada"] == r["temporada"]).sum())
        assert int(r["es_local"]) == int(r["equipo"] == r["local"])
        if len(previas):
            assert r["dias_descanso"] == (d - previas["fecha"].max()).days
        else:
            assert pd.isna(r["dias_descanso"])
        for col, obj in [("liga_goles_pp", "goles"), ("liga_tarjetas_pp", "tarjetas"),
                         ("liga_corners_pp", "corners")]:
            assert _mismo(r[col], _liga(filas, d, obj)), (col, d)

        previos_arb = filas[(filas["arbitro"] == r["arbitro"]) & (filas["fecha"] < d)]
        if pd.isna(r["arbitro"]):
            esperado_arb = _liga(filas, d, "tarjetas")
        else:
            x = previos_arb["tarjetas"].dropna()
            esperado_arb = (x.sum() + K * _liga(filas, d, "tarjetas")) / (len(x) + K)
        assert _mismo(r["arbitro_tarjetas"], esperado_arb), (d, r["arbitro"])


def test_riv_es_la_misma_variable_del_rival_sobre_su_historial():
    out = _construir()
    m = out.merge(out, on=["fecha", "local", "visita"], suffixes=("", "_r"))
    m = m[m["equipo"] != m["equipo_r"]]
    assert (m["equipo_r"] == m["rival"]).all()
    for c in BASE12:
        assert _mismo(m["riv_" + c], m[c + "_r"]), c


def test_arbitro_usa_solo_previos_y_encoge_a_la_liga():
    """Árbitro R1 en 2025-03-15: solo cuentan sus filas previas (2025-03-01 y 2025-03-08)."""
    entrada = _entrada()
    filas = filas_equipo_partido(**entrada)
    out = construir_variables(filas)
    d = F("2025-03-15")
    previos = filas[(filas["arbitro"] == "R1") & (filas["fecha"] < d)]
    assert len(previos) == 4
    esperado = (previos["tarjetas"].sum() + K * _liga(filas, d, "tarjetas")) / (len(previos) + K)
    assert _fila(out, "2025-03-15", "D", "D")["arbitro_tarjetas"] == pytest.approx(esperado)
    assert _fila(out, "2025-03-15", "D", "B")["arbitro_tarjetas"] == pytest.approx(esperado)

    # Partidos futuros del mismo árbitro (2025-03-29, R1) y el propio partido no cambian el valor.
    extra = entrada["eventos"]
    entrada["eventos"] = pd.concat([extra, pd.DataFrame(
        [(2025, "D", "B", "B", "roja"), (2025, "D", "C", "D", "segunda_amarilla")],
        columns=extra.columns)], ignore_index=True)
    out2 = _construir(entrada)
    assert _mismo(_fila(out2, "2025-03-15", "D", "D")["arbitro_tarjetas"],
                  _fila(out, "2025-03-15", "D", "D")["arbitro_tarjetas"])


def test_arbitro_faltante_da_liga():
    """Partido 2025-03-08 (A-D) sin árbitro: arbitro_tarjetas = liga_tarjetas_pp."""
    filas = filas_equipo_partido(**_entrada())
    out = construir_variables(filas)
    d = F("2025-03-08")
    for equipo, rival in [("A", "A"), ("D", "D")]:
        fila = _fila(out, "2025-03-08", "A", equipo)
        assert _mismo(fila["arbitro_tarjetas"], _liga(filas, d, "tarjetas")), rival


def test_tarjetas_pre_2024_sin_eventos_no_cuentan_como_cero():
    """Partidos 0-1 sin eventos: el historial de tarjetas de B en 2025-03-15 usa solo filas válidas."""
    entrada = _entrada(eventos_desde=2)
    filas = filas_equipo_partido(**entrada)
    out = construir_variables(filas)
    d = F("2025-03-15")
    fila = _fila(out, "2025-03-15", "D", "B")
    assert fila["sin_historial"] == 0
    assert _mismo(fila["tarj_ewm"], _esperado_ewm(filas, "B", d, "tarjetas"))
    assert _mismo(fila["liga_tarjetas_pp"], _liga(filas, d, "tarjetas"))


def test_adj_fuera_de_filas_e_historial():
    """S5.5: el ADJ (2025-03-22, A-C) no genera filas ni cambia el historial."""
    base = _entrada()
    cambiada = copy.deepcopy(base)
    p = cambiada["partidos"]
    idx = p["fin_partido"] == "ADJ"
    p.loc[idx, ["goles_local", "goles_visita"]] = [9, 9]
    est = cambiada["estadisticas"]
    est.loc[(est["local"] == "A") & (est["visita"] == "C"), "corners"] = 30

    antes = _construir(base)
    despues = _construir(cambiada)
    assert antes[(antes["fecha"] == F("2025-03-22")) & (antes["local"] == "A")
                 & (antes["visita"] == "C")].empty
    pd.testing.assert_frame_equal(antes, despues)


def test_smoke_resultados_chile():
    p = pd.read_csv(RAIZ / "resultados_chile.csv", parse_dates=["fecha"])
    no_adj = int((p["fin_partido"] != "ADJ").sum())
    filas = filas_equipo_partido(p)
    assert len(filas) == 2 * no_adj
    out = construir_variables(filas)
    assert len(out) == len(filas)
    con_historial = out[out["sin_historial"] == 0]
    assert len(con_historial) > 0
    cols = ["gf_ewm", "gc_ewm", "gf_cond_ewm", "gc_cond_ewm", "riv_gf_ewm", "riv_gc_ewm",
            "liga_goles_pp", "es_local", "neutral", "n_previos_temporada", "sin_historial"]
    assert np.isfinite(con_historial[cols].astype(float).to_numpy()).all()


def test_solo_usa_la_liga_pedida_cuando_hay_columna_liga():
    """Desde el 30-11-2026 la base tiene varias ligas: por defecto se usa solo Chile (CHI)."""
    from modelo import variables as v
    datos = _entrada()
    base = {k: (d.copy() if d is not None else None) for k, d in datos.items()}
    for d in base.values():
        if d is not None:
            d["liga"] = "CHI"
    otra = base["partidos"].copy()
    otra["liga"] = "ENG"                       # mismo esquema, otra liga: no debe contar
    otra["goles_local"] = otra["goles_local"] + 9
    mezcla = dict(base, partidos=pd.concat([base["partidos"], otra], ignore_index=True))
    chi = v.filas_equipo_partido(base["partidos"], base["estadisticas"], base["eventos"], base["calendario"])
    mix = v.filas_equipo_partido(mezcla["partidos"], base["estadisticas"], base["eventos"], base["calendario"])
    pd.testing.assert_frame_equal(chi.reset_index(drop=True), mix.reset_index(drop=True))
    todas = v.filas_equipo_partido(mezcla["partidos"], liga=None)
    assert len(todas) == 2 * len(chi)
