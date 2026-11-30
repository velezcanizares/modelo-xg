"""Pruebas RED de ``modelo/validacion.py`` (M3, spec S7 y contrato S14).

Convenciones que estas pruebas asumen (el contrato S14 no las fija; el implementador debe
usarlas, y si cambia alguna se informa al orquestador):

- ``walk_forward(X, objetivo, modelos, temporadas=(2025, 2026), por="jornada",
  reentrenar_cada=7)``. ``modelos`` es un dict ``nombre -> objeto`` con ``ajustar(X, y)`` y
  ``predecir(X)``. ``X`` tiene una fila por equipo y partido con identificadores
  (temporada, fecha, local, visita, equipo, rival), las columnas del diccionario y los
  objetivos (goles, tarjetas, corners). La salida tiene una fila por equipo-partido de las
  temporadas de prueba, con el objetivo observado, ``lambda_<nombre>`` y
  ``dispersion_<nombre>``.
- ``probabilidades_mercados(pred) -> DataFrame``: una fila por partido (local + visita).
  Columnas ``obs_<mercado>`` (0/1) y ``p_<modelo>_<mercado>`` (probabilidad), con modelo
  tomado de ``lambda_<modelo>`` y mercados: ``goles_mas_{1.5,2.5,3.5}``, ``ambos_marcan``,
  ``goles_{local,visita}_mas_{0.5,1.5}``; ``tarjetas_mas_{3.5,4.5,5.5}``,
  ``tarjetas_{local,visita}_mas_{1.5,2.5}``; ``corners_mas_{8.5,9.5,10.5}``,
  ``corners_{local,visita}_mas_{3.5,4.5,5.5}``. Solo aparecen los objetivos presentes.
- ``log_loss(p, y, clip=1e-12)``, ``brier(p, y)``: promedios por observación.
- ``calibracion(p, y, bins=10)`` -> DataFrame con columnas ``p_media``, ``frecuencia``, ``n``.
- ``bootstrap_diferencia(metrica_a, metrica_b, n=2000, semilla=0)`` -> dict con ``media``,
  ``ci_bajo``, ``ci_alto``; la diferencia es ``a - b`` por observación (con a = referencia y
  b = modelo, positivo significa que el modelo es mejor).
- ``veredicto(resultado_bootstrap) -> str``: "mejora significativa", "peor" o
  "sin diferencia significativa".
- ``informe(pred, n_boot=200, semilla=0) -> str``: markdown; ``pred`` es la salida de
  ``walk_forward`` con los objetivos observados presentes.

Las pruebas usan datos sintéticos pequeños, sin red ni Supabase.
"""
from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd
import pytest

from modelo.validacion import (
    bootstrap_diferencia,
    brier,
    calibracion,
    informe,
    log_loss,
    probabilidades_mercados,
    veredicto,
    walk_forward,
)
from modelo.modelos import prob_ambos_marcan, prob_mas_de, prob_total_mas_de
from modelo.variables import DICCIONARIO


# ------------------------------------------------------------------ datos sintéticos

EQUIPOS = ["A", "B", "C", "D"]


def _partidos_sinteticos(n_semanas: int = 130, seed: int = 0) -> pd.DataFrame:
    """Una fila por equipo y partido, con las columnas del diccionario y los objetivos.

    Cada semana se juegan dos partidos el mismo día, con pares que rotan, desde 2024.
    Las temporadas son el año de la fecha.
    """
    rng = np.random.default_rng(seed)
    filas = []
    inicio = pd.Timestamp("2024-01-06")
    for i in range(n_semanas):
        fecha = inicio + pd.Timedelta(days=7 * i)
        pares = [("A", "B"), ("C", "D")] if i % 2 == 0 else [("A", "C"), ("B", "D")]
        if i % 3 == 0:
            pares = [(v, l) for l, v in pares]
        for local, visita in pares:
            for equipo, rival, es_local in ((local, visita, 1), (visita, local, 0)):
                fila = {v: float(rng.normal()) for v in DICCIONARIO}
                fila.update({
                    "temporada": fecha.year, "fecha": fecha, "local": local,
                    "visita": visita, "equipo": equipo, "rival": rival, "arbitro": "R1",
                    "es_local": es_local, "sin_historial": 0,
                    "liga_goles_pp": 1.3, "liga_tarjetas_pp": 2.0, "liga_corners_pp": 5.0,
                    "goles": int(rng.poisson(1.3)), "tarjetas": int(rng.poisson(2.0)),
                    "corners": int(rng.poisson(5.0)),
                })
                filas.append(fila)
    return pd.DataFrame(filas)


class EspiaFecha:
    """Modelo espía: λ = ordinal de la fecha máxima de entrenamiento (en cada predicción).

    Así, si una predicción de fecha d se entrenó con datos de fecha >= d, λ >= d.ordinal().
    """

    def __init__(self):
        self.ultimo = None
        self.llamadas_ajustar = []

    def ajustar(self, X, y=None):
        fechas = pd.to_datetime(X["fecha"])
        self.ultimo = fechas.max().toordinal()
        self.llamadas_ajustar.append({"max_fecha": fechas.max(), "n": len(X)})
        return self

    def predecir(self, X):
        return np.full(len(X), float(self.ultimo))


class MediaEntrenamiento:
    """Modelo que predice la media de los objetivos de entrenamiento (sensible a cualquier fuga)."""

    def __init__(self):
        self.media = 0.0

    def ajustar(self, X, y):
        self.media = float(np.nanmean(np.asarray(y, dtype=float)))
        return self

    def predecir(self, X):
        return np.full(len(X), self.media)


def _correr_espia(X, reentrenar_cada=7):
    espia = EspiaFecha()
    salida = walk_forward(X, "goles", {"espia": espia}, temporadas=(2025, 2026),
                          por="jornada", reentrenar_cada=reentrenar_cada)
    return salida, espia


# ------------------------------------------------------------------ no fuga (lo más importante)

@pytest.mark.parametrize("reentrenar_cada", [1, 7, 30])
def test_walk_forward_cada_prediccion_usa_solo_fechas_anteriores(reentrenar_cada):
    X = _partidos_sinteticos()
    salida, _ = _correr_espia(X, reentrenar_cada)
    assert len(salida) > 0
    fechas = pd.to_datetime(salida["fecha"])
    # λ es el ordinal de la última fecha de entrenamiento: debe ser < fecha predicha.
    assert (salida["lambda_espia"].to_numpy() < fechas.map(lambda f: f.toordinal()).to_numpy()).all()


@pytest.mark.parametrize("reentrenar_cada", [1, 7, 30])
def test_walk_forward_ningun_entrenamiento_incluye_la_fecha_predicha(reentrenar_cada):
    X = _partidos_sinteticos()
    salida, espia = _correr_espia(X, reentrenar_cada)
    fechas_pred = set(pd.to_datetime(salida["fecha"]).unique())
    # cada entrenamiento termina antes de alguna fecha predicha (nunca después de todas)
    for llamada in espia.llamadas_ajustar:
        assert any(f > llamada["max_fecha"] for f in fechas_pred)
    # misma fecha: el partido de la fecha d nunca está en el entrenamiento de d
    for d in fechas_pred:
        filas_d = salida[pd.to_datetime(salida["fecha"]) == d]
        assert (filas_d["lambda_espia"] < d.toordinal()).all()


def test_walk_forward_no_fuga_con_mismo_dia_ni_posteriores_por_perturbacion():
    """Cambiar objetivos desde la fecha D en adelante no cambia predicciones de fechas <= D."""
    X = _partidos_sinteticos()
    D = pd.Timestamp("2025-06-02")
    modelos = {"media": MediaEntrenamiento()}
    base = walk_forward(X, "goles", modelos, temporadas=(2025, 2026), reentrenar_cada=7)

    X2 = X.copy()
    X2.loc[pd.to_datetime(X2["fecha"]) >= D, "goles"] += 50
    modelos2 = {"media": MediaEntrenamiento()}
    perturbado = walk_forward(X2, "goles", modelos2, temporadas=(2025, 2026), reentrenar_cada=7)

    assert len(base) == len(perturbado)
    antes = pd.to_datetime(base["fecha"]).to_numpy() <= np.datetime64(D)
    assert antes.any()
    np.testing.assert_allclose(base.loc[antes, "lambda_media"].to_numpy(),
                               perturbado.loc[antes, "lambda_media"].to_numpy())
    # control: el cambio sí afecta a las fechas posteriores (la prueba no es vacía)
    despues = ~antes
    assert not np.allclose(base.loc[despues, "lambda_media"].to_numpy(),
                           perturbado.loc[despues, "lambda_media"].to_numpy())


def test_walk_forward_entrena_sin_filas_con_objetivo_nan():
    X = _partidos_sinteticos()
    X.loc[X.index[::5], "goles"] = np.nan
    entrenado = {}

    class Vigila(MediaEntrenamiento):
        def ajustar(self, Xt, y):
            entrenado["y"] = np.asarray(y, dtype=float)
            return super().ajustar(Xt, y)

    walk_forward(X, "goles", {"vigila": Vigila()}, temporadas=(2025, 2026))
    assert entrenado["y"].size > 0
    assert not np.isnan(entrenado["y"]).any()


# ------------------------------------------------------------------ forma de la salida

def test_walk_forward_una_fila_por_equipo_partido_solo_temporadas_de_prueba():
    X = _partidos_sinteticos()
    salida = walk_forward(X, "goles", {"media": MediaEntrenamiento()},
                          temporadas=(2025, 2026))
    esperadas = X[X["temporada"].isin([2025, 2026])]
    assert len(salida) == len(esperadas)
    assert set(salida["temporada"].unique()) == {2025, 2026}


def test_walk_forward_columnas_identificadores_objetivo_lambda_y_dispersion():
    X = _partidos_sinteticos()
    salida = walk_forward(X, "goles", {"liga": MediaEntrenamiento(),
                                       "media": MediaEntrenamiento()},
                          temporadas=(2025, 2026))
    for col in ["temporada", "fecha", "local", "visita", "equipo", "rival", "goles",
                "lambda_liga", "lambda_media", "dispersion_liga", "dispersion_media"]:
        assert col in salida.columns, col
    # el objetivo observado es el de la fila
    cruce = salida.merge(X[["fecha", "equipo", "goles"]], on=["fecha", "equipo"],
                         suffixes=("", "_x"))
    assert (cruce["goles"] == cruce["goles_x"]).all()
    # λ y dispersión son finitas y no negativas
    for col in ["lambda_liga", "lambda_media", "dispersion_liga", "dispersion_media"]:
        assert np.isfinite(salida[col]).all()
        assert (salida[col] >= 0).all()


# ------------------------------------------------------------------ probabilidades de mercados

def _pred(partidos, con=("goles", "tarjetas", "corners")):
    """Construye la salida de walk_forward a mano. ``partidos``: dicts por partido."""
    filas = []
    for p in partidos:
        for lado, equipo, rival in (("l", p["local"], p["visita"]),
                                    ("v", p["visita"], p["local"])):
            f = {"temporada": 2025, "fecha": pd.Timestamp(p["fecha"]), "local": p["local"],
                 "visita": p["visita"], "equipo": equipo, "rival": rival,
                 "es_local": int(lado == "l")}
            for obj in con:
                f[obj] = p[obj][0 if lado == "l" else 1]
            for modelo, (ll, lv) in p["lam"].items():
                f[f"lambda_{modelo}"] = ll if lado == "l" else lv
                f[f"dispersion_{modelo}"] = p["disp"][modelo]
            filas.append(f)
    return pd.DataFrame(filas)


PARTIDO_1 = {
    "fecha": "2025-03-01", "local": "A", "visita": "B",
    "goles": (2, 1), "tarjetas": (4, 1), "corners": (6, 5),
    "lam": {"liga": (1.2, 0.8), "poisson": (1.5, 0.5)},
    "disp": {"liga": 0.0, "poisson": 0.0},
}
PARTIDO_2 = {
    "fecha": "2025-03-01", "local": "C", "visita": "D",
    "goles": (0, 0), "tarjetas": (0, 0), "corners": (3, 4),
    "lam": {"liga": (1.0, 1.0), "poisson": (1.0, 1.0)},
    "disp": {"liga": 0.0, "poisson": 0.0},
}


def _mercados(partidos=(PARTIDO_1, PARTIDO_2), **kw):
    return probabilidades_mercados(_pred(list(partidos), **kw))


def test_probabilidades_pares_local_visita_en_una_fila_por_partido():
    out = _mercados()
    assert len(out) == 2
    assert set(out["local"]) == {"A", "C"}
    assert set(out["visita"]) == {"B", "D"}


def test_probabilidades_goles_mas_de_2_5_es_prob_total_mas_de_de_m2():
    out = _mercados().set_index("local")
    esperado = prob_total_mas_de(1.2, 0.8, 2.5, 0.0)
    assert out.loc["A", "p_liga_goles_mas_2.5"] == pytest.approx(esperado, rel=1e-12)
    # hand value: suma Poisson(2.0), P(X > 2) = 1 - 5 e^-2
    assert out.loc["A", "p_liga_goles_mas_2.5"] == pytest.approx(1 - 5 * math.exp(-2), abs=1e-9)


def test_probabilidades_goles_del_equipo_usan_prob_mas_de_del_equipo():
    out = _mercados().set_index("local")
    assert out.loc["A", "p_poisson_goles_local_mas_0.5"] == pytest.approx(
        prob_mas_de(1.5, 0.5, 0.0), rel=1e-12)
    assert out.loc["A", "p_poisson_goles_local_mas_0.5"] == pytest.approx(
        1 - math.exp(-1.5), abs=1e-9)
    assert out.loc["A", "p_poisson_goles_visita_mas_1.5"] == pytest.approx(
        prob_mas_de(0.5, 1.5, 0.0), rel=1e-12)


def test_probabilidades_ambos_marcan_es_m2():
    out = _mercados().set_index("local")
    esperado = (1 - math.exp(-1.2)) * (1 - math.exp(-0.8))
    assert out.loc["A", "p_liga_ambos_marcan"] == pytest.approx(esperado, rel=1e-12)
    assert out.loc["A", "p_liga_ambos_marcan"] == pytest.approx(
        prob_ambos_marcan(1.2, 0.8, 0.0), rel=1e-12)


def test_probabilidades_con_dispersion_usan_binomial_negativa_de_m2():
    partido = dict(PARTIDO_1, disp={"liga": 0.3, "poisson": 0.3})
    out = _mercados((partido,)).set_index("local")
    assert out.loc["A", "p_liga_goles_mas_2.5"] == pytest.approx(
        prob_total_mas_de(1.2, 0.8, 2.5, 0.3), rel=1e-12)
    assert out.loc["A", "p_liga_ambos_marcan"] == pytest.approx(
        prob_ambos_marcan(1.2, 0.8, 0.3), rel=1e-12)


def test_probabilidades_observados_goles_tarjetas_corners_y_ambos_marcan():
    out = _mercados().set_index("local")
    a, c = out.loc["A"], out.loc["C"]
    # partido A-B: goles 2-1 (total 3), tarjetas 4-1 (total 5), córners 6-5 (total 11)
    assert a["obs_goles_mas_1.5"] == 1
    assert a["obs_goles_mas_2.5"] == 1
    assert a["obs_goles_mas_3.5"] == 0
    assert a["obs_ambos_marcan"] == 1
    assert a["obs_goles_local_mas_0.5"] == 1
    assert a["obs_goles_local_mas_1.5"] == 1
    assert a["obs_goles_visita_mas_0.5"] == 1
    assert a["obs_goles_visita_mas_1.5"] == 0
    assert a["obs_tarjetas_mas_3.5"] == 1
    assert a["obs_tarjetas_mas_4.5"] == 1
    assert a["obs_tarjetas_mas_5.5"] == 0
    assert a["obs_tarjetas_local_mas_1.5"] == 1
    assert a["obs_tarjetas_local_mas_2.5"] == 1
    assert a["obs_tarjetas_visita_mas_1.5"] == 0
    assert a["obs_tarjetas_visita_mas_2.5"] == 0
    assert a["obs_corners_mas_8.5"] == 1
    assert a["obs_corners_mas_9.5"] == 1
    assert a["obs_corners_mas_10.5"] == 1
    assert a["obs_corners_local_mas_3.5"] == 1
    assert a["obs_corners_local_mas_5.5"] == 1
    assert a["obs_corners_visita_mas_4.5"] == 1
    assert a["obs_corners_visita_mas_5.5"] == 0
    # partido C-D: 0-0, todo 0 salvo córners 3-4 (total 7)
    assert c["obs_goles_mas_1.5"] == 0
    assert c["obs_ambos_marcan"] == 0
    assert c["obs_corners_mas_8.5"] == 0


def test_probabilidades_observados_son_0_o_1():
    out = _mercados()
    obs = [c for c in out.columns if c.startswith("obs_")]
    assert obs
    for c in obs:
        assert set(out[c].unique()) <= {0, 1}


def test_probabilidades_en_rango_y_decrecientes_con_la_linea():
    out = _mercados(con=("goles", "tarjetas", "corners"))
    for modelo in ["liga", "poisson"]:
        for p in out.filter(like=f"p_{modelo}_").columns:
            assert ((out[p] >= 0) & (out[p] <= 1)).all(), p
        assert (out[f"p_{modelo}_goles_mas_1.5"] >= out[f"p_{modelo}_goles_mas_2.5"]).all()
        assert (out[f"p_{modelo}_goles_mas_2.5"] >= out[f"p_{modelo}_goles_mas_3.5"]).all()
        assert (out[f"p_{modelo}_corners_mas_8.5"] >= out[f"p_{modelo}_corners_mas_10.5"]).all()


def test_probabilidades_solo_para_objetivos_presentes():
    out = _mercados(con=("goles",))
    assert any(c.startswith("p_liga_goles_") for c in out.columns)
    assert not any("tarjetas" in c or "corners" in c for c in out.columns)


# ------------------------------------------------------------------ métricas

def test_log_loss_valor_a_mano():
    p = np.array([0.9, 0.6, 0.3])
    y = np.array([1, 0, 0])
    esperado = -(math.log(0.9) + math.log(0.4) + math.log(0.7)) / 3
    assert log_loss(p, y) == pytest.approx(esperado, abs=1e-12)
    assert log_loss(p, y) == pytest.approx(0.4594420, abs=1e-6)


def test_log_loss_recorta_probabilidades_extremas_a_1e_12():
    assert log_loss(np.array([0.0]), np.array([1])) == pytest.approx(-math.log(1e-12), abs=1e-9)
    assert log_loss(np.array([1.0]), np.array([0])) == pytest.approx(-math.log(1e-12), abs=1e-9)
    assert np.isfinite(log_loss(np.array([0.0, 1.0]), np.array([1, 0])))


def test_brier_valor_a_mano():
    p = np.array([0.9, 0.6, 0.3])
    y = np.array([1, 0, 0])
    assert brier(p, y) == pytest.approx((0.01 + 0.36 + 0.09) / 3, abs=1e-12)
    assert brier(np.array([1.0, 0.0]), np.array([1, 0])) == 0.0


def test_calibracion_por_decil_suma_n_y_medias():
    p = np.array([0.05, 0.15, 0.15, 0.95])
    y = np.array([0, 0, 1, 1])
    tabla = calibracion(p, y, bins=10)
    assert {"p_media", "frecuencia", "n"} <= set(tabla.columns)
    assert int(tabla["n"].sum()) == len(p)
    usados = tabla[tabla["n"] > 0].reset_index(drop=True)
    assert list(usados["n"]) == [1, 2, 1]
    assert usados["p_media"].tolist() == pytest.approx([0.05, 0.15, 0.95])
    assert usados["frecuencia"].tolist() == pytest.approx([0.0, 0.5, 1.0])


def test_calibracion_n_suma_el_tamano_de_la_entrada_con_muchas_observaciones():
    rng = np.random.default_rng(3)
    p = rng.uniform(0, 1, 500)
    y = (rng.uniform(0, 1, 500) < p).astype(int)
    tabla = calibracion(p, y, bins=10)
    assert int(tabla["n"].sum()) == 500


# ------------------------------------------------------------------ bootstrap y veredicto

def _ic(res):
    return res["media"], res["ci_bajo"], res["ci_alto"]


def test_bootstrap_determinista_con_la_misma_semilla():
    rng = np.random.default_rng(1)
    a = rng.uniform(0.5, 1.0, 100)
    b = rng.uniform(0.4, 0.9, 100)
    r1 = bootstrap_diferencia(a, b, n=500, semilla=42)
    r2 = bootstrap_diferencia(a, b, n=500, semilla=42)
    assert _ic(r1) == _ic(r2)


def test_bootstrap_media_es_la_diferencia_media_a_b():
    a = np.array([1.0, 2.0, 3.0, 4.0])
    b = np.array([0.5, 1.5, 2.5, 3.5])
    res = bootstrap_diferencia(a, b, n=200, semilla=0)
    assert res["media"] == pytest.approx(0.5, abs=1e-12)


def test_bootstrap_ic_contiene_la_diferencia_verdadera_en_caso_facil():
    # diferencia exactamente 0.2 + ruido simétrico de media cero
    x = np.random.default_rng(7).normal(0, 0.05, 200)
    eps = np.concatenate([x, -x])
    b = np.full(400, 0.5) + np.random.default_rng(8).uniform(0, 0.1, 400)
    a = b + 0.2 + eps
    verdadera = float(np.mean(a - b))
    assert verdadera == pytest.approx(0.2, abs=1e-12)
    res = bootstrap_diferencia(a, b, n=2000, semilla=0)
    assert res["ci_bajo"] <= verdadera <= res["ci_alto"]


def test_bootstrap_ic_excluye_cero_si_el_modelo_es_claramente_mejor():
    rng = np.random.default_rng(5)
    b = rng.uniform(0.5, 0.7, 300)          # modelo: pérdida baja
    a = b + 0.3 + rng.normal(0, 0.02, 300)  # referencia: 0.3 peor
    res = bootstrap_diferencia(a, b, n=2000, semilla=0)
    assert res["ci_bajo"] > 0
    assert veredicto(res) == "mejora significativa"


def test_bootstrap_ic_excluye_cero_en_contra_del_modelo():
    rng = np.random.default_rng(6)
    b = rng.uniform(0.5, 0.7, 300)
    a = b - 0.3 + rng.normal(0, 0.02, 300)
    res = bootstrap_diferencia(a, b, n=2000, semilla=0)
    assert res["ci_alto"] < 0
    assert veredicto(res) == "peor"


def test_veredicto_sin_diferencia_si_el_ic_contiene_cero():
    assert veredicto({"media": 0.01, "ci_bajo": -0.02, "ci_alto": 0.04}) == \
        "sin diferencia significativa"
    assert veredicto({"media": -0.01, "ci_bajo": -0.04, "ci_alto": 0.02}) == \
        "sin diferencia significativa"


def test_veredicto_reglas_de_signo_exacto():
    assert veredicto({"media": 0.1, "ci_bajo": 0.001, "ci_alto": 0.2}) == "mejora significativa"
    assert veredicto({"media": -0.1, "ci_bajo": -0.2, "ci_alto": -0.001}) == "peor"


# ------------------------------------------------------------------ informe

def _pred_informe(n=60, seed=11):
    rng = np.random.default_rng(seed)
    partidos = []
    for i in range(n):
        lam_l, lam_v = rng.uniform(0.6, 2.0, 2)
        partidos.append({
            "fecha": pd.Timestamp("2025-01-04") + pd.Timedelta(days=i),
            "local": "A", "visita": "B",
            "goles": (int(rng.poisson(lam_l)), int(rng.poisson(lam_v))),
            "tarjetas": (int(rng.poisson(2)), int(rng.poisson(2))),
            "corners": (int(rng.poisson(5)), int(rng.poisson(5))),
            "lam": {"liga": (1.3, 1.3), "poisson": (lam_l, lam_v)},
            "disp": {"liga": 0.0, "poisson": 0.0},
        })
    return _pred(partidos)


def test_informe_tiene_las_secciones_del_protocolo():
    md = informe(_pred_informe(), n_boot=200, semilla=0)
    assert isinstance(md, str)
    for seccion in ["Datos", "Protocolo", "Resultados por mercado", "Calibración", "Conclusiones"]:
        assert re.search(rf"^#+.*{seccion}", md, re.M), seccion


def test_informe_una_fila_por_mercado_con_veredicto():
    md = informe(_pred_informe(), n_boot=200, semilla=0)
    # S15: si gana la referencia el veredicto es "sin mejora (gana la referencia)".
    veredictos = ("mejora significativa", "sin diferencia significativa", "peor",
                  "sin mejora (gana la referencia)")
    filas_con_veredicto = [l for l in md.splitlines() if l.startswith("|")
                           and any(v in l for v in veredictos)]
    # goles 8 + tarjetas 7 + córners 7 mercados
    assert len(filas_con_veredicto) >= 22
    for mercado in ["ambos_marcan", "goles_mas_2.5", "tarjetas_mas_4.5", "corners_mas_9.5"]:
        assert any(mercado in l or mercado.replace("_", " ") in l.lower()
                   for l in filas_con_veredicto), mercado


def test_informe_es_deterministico_con_la_semilla():
    pred = _pred_informe()
    assert informe(pred, n_boot=100, semilla=3) == informe(pred, n_boot=100, semilla=3)
