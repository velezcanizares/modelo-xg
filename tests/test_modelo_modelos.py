"""Pruebas RED de ``modelo/modelos.py`` (M2, spec S6 y contrato S13).

Contrato que debe cumplir ``modelo/modelos.py`` (funciones puras, sin I/O):

- ``prob_mas_de(lam, linea, dispersion=0)``: P(X > linea) para un equipo. Con
  dispersion = 0 es Poisson: ``1 - poisson.cdf(floor(linea), lam)``. Con dispersion > 0 es
  binomial negativa con media ``lam`` y varianza ``lam + dispersion * lam**2``, es decir
  ``n = 1/dispersion`` y ``p = n/(n + lam)`` (scipy ``nbinom(n, p)``).
- ``prob_total_mas_de(lam_a, lam_b, linea, dispersion=0)``: P(X_a + X_b > linea). Con
  dispersion = 0 es Poisson(lam_a + lam_b). Con dispersion > 0 usa momentos combinados:
  media ``m = lam_a + lam_b``, varianza ``m + dispersion * (lam_a**2 + lam_b**2)``.
- ``prob_ambos_marcan(lam_a, lam_b, dispersion=0)`` = (1 - P(0|lam_a)) (1 - P(0|lam_b)).
- ``estimar_dispersion(y, lam)``: por momentos, >= 0.
- ``ModeloLiga(objetivo)``, ``ModeloPoisson(objetivo, alpha=...)``,
  ``ModeloGBM(objetivo, random_state=0)``: ``ajustar(X, y) -> self``, ``predecir(X) -> lam >= 0``.
  ``objetivo`` en {"goles", "tarjetas", "corners"}; otro valor -> ValueError.
- ``filas_entrenables(X, objetivo)``: filas con ``X[objetivo]`` no NaN y ``sin_historial == 0``.

Las pruebas usan scipy como referencia y nunca tocan red ni Supabase.
"""
from __future__ import annotations

from math import floor

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from modelo.modelos import (
    ModeloGBM,
    ModeloLiga,
    ModeloPoisson,
    estimar_dispersion,
    filas_entrenables,
    prob_ambos_marcan,
    prob_mas_de,
    prob_total_mas_de,
)
from modelo.variables import DICCIONARIO


def _nb_sf(lam: float, linea: float, dispersion: float) -> float:
    """Referencia: P(X > linea) con media lam y varianza lam + dispersion*lam**2."""
    n = 1.0 / dispersion
    p = n / (n + lam)
    return float(stats.nbinom.sf(floor(linea), n, p))


# ---------------------------------------------------------------- prob_mas_de

@pytest.mark.parametrize("lam", [0.3, 1.2, 2.7, 4.5])
@pytest.mark.parametrize("linea", [0.5, 1.5, 2.5, 3.5, 8.5, 10.5])
def test_prob_mas_de_poisson_es_survival_de_scipy(lam, linea):
    esperado = 1 - stats.poisson.cdf(floor(linea), lam)
    assert prob_mas_de(lam, linea) == pytest.approx(esperado, rel=1e-9, abs=1e-12)


def test_prob_mas_de_dispersion_cero_explicita_igual_a_poisson():
    assert prob_mas_de(2.2, 2.5, dispersion=0) == pytest.approx(
        prob_mas_de(2.2, 2.5), rel=1e-12)


@pytest.mark.parametrize("lam", [0.8, 2.0, 5.0])
@pytest.mark.parametrize("linea", [0.5, 1.5, 3.5, 9.5])
@pytest.mark.parametrize("disp", [0.05, 0.3, 0.8])
def test_prob_mas_de_binomial_negativa_media_y_varianza_de_la_spec(lam, linea, disp):
    assert prob_mas_de(lam, linea, dispersion=disp) == pytest.approx(
        _nb_sf(lam, linea, disp), rel=1e-9, abs=1e-12)


def test_prob_mas_de_nb_tiene_media_y_varianza_pedidas():
    # Chequeo de la parametrizacion de la referencia: media lam, varianza lam + a*lam^2.
    lam, a = 2.5, 0.4
    n = 1 / a
    p = n / (n + lam)
    media, var = stats.nbinom.stats(n, p, moments="mv")
    assert float(media) == pytest.approx(lam, rel=1e-12)
    assert float(var) == pytest.approx(lam + a * lam ** 2, rel=1e-12)


def test_prob_mas_de_vectorizada_sobre_arrays():
    lams = np.array([0.5, 1.0, 2.0, 3.5])
    lineas = np.array([0.5, 1.5, 2.5, 3.5])
    resultado = np.asarray(prob_mas_de(lams, lineas))
    esperado = np.array([1 - stats.poisson.cdf(floor(l), x) for x, l in zip(lams, lineas)])
    assert resultado.shape == (4,)
    np.testing.assert_allclose(resultado, esperado, rtol=1e-9, atol=1e-12)


def test_prob_mas_de_vectorizada_sobre_lambdas_con_linea_fija():
    lams = np.linspace(0.1, 5, 25)
    resultado = np.asarray(prob_mas_de(lams, 2.5, dispersion=0.2))
    esperado = np.array([_nb_sf(x, 2.5, 0.2) for x in lams])
    np.testing.assert_allclose(resultado, esperado, rtol=1e-9, atol=1e-12)


@pytest.mark.parametrize("disp", [0, 0.25])
def test_prob_mas_de_decrece_al_subir_la_linea(disp):
    lineas = np.arange(0.5, 12.5, 0.5)
    probs = np.asarray(prob_mas_de(2.6, lineas, dispersion=disp))
    assert np.all(np.diff(probs) <= 1e-12)


@pytest.mark.parametrize("disp", [0, 0.3])
def test_prob_mas_de_queda_en_cero_uno(disp):
    lams = np.array([0.0, 0.01, 0.5, 3.0, 12.0])
    lineas = np.array([0.5, 1.5, 2.5, 3.5, 0.5])
    probs = np.asarray(prob_mas_de(lams, lineas, dispersion=disp))
    assert np.all(probs >= 0.0) and np.all(probs <= 1.0)
    assert np.all(np.isfinite(probs))


@pytest.mark.parametrize("linea", [0.5, 1.5, 2.5, 5.5])
@pytest.mark.parametrize("disp", [0, 0.3])
def test_prob_mas_de_lambda_cero_da_cero(linea, disp):
    assert float(prob_mas_de(0.0, linea, dispersion=disp)) == pytest.approx(0.0, abs=1e-12)


# ------------------------------------------------------- prob_total_mas_de

@pytest.mark.parametrize("la,lb", [(1.1, 1.4), (0.4, 2.9), (2.0, 2.0)])
@pytest.mark.parametrize("linea", [1.5, 2.5, 3.5, 4.5, 8.5, 9.5, 10.5])
def test_prob_total_mas_de_poisson_suma(la, lb, linea):
    esperado = 1 - stats.poisson.cdf(floor(linea), la + lb)
    assert prob_total_mas_de(la, lb, linea) == pytest.approx(esperado, rel=1e-9, abs=1e-12)


@pytest.mark.parametrize("la,lb", [(1.1, 1.4), (0.5, 2.5)])
@pytest.mark.parametrize("linea", [2.5, 3.5, 9.5])
@pytest.mark.parametrize("disp", [0.1, 0.4])
def test_prob_total_mas_de_momentos_combinados_hand_computation(la, lb, linea, disp):
    # Mano: media m = la + lb; varianza v = m + disp*(la^2 + lb^2).
    # Binomial negativa con misma media y varianza: alpha = (v - m)/m^2, n = 1/alpha, p = n/(n+m).
    m = la + lb
    v = m + disp * (la ** 2 + lb ** 2)
    alpha = (v - m) / m ** 2
    n = 1 / alpha
    p = n / (n + m)
    esperado = float(stats.nbinom.sf(floor(linea), n, p))
    assert prob_total_mas_de(la, lb, linea, dispersion=disp) == pytest.approx(
        esperado, rel=1e-9, abs=1e-12)


def test_prob_total_mas_de_con_dispersion_es_mayor_colas_que_poisson_en_linea_alta():
    # Con sobredispersion la cola superior pesa mas que con Poisson.
    p_pois = prob_total_mas_de(2.0, 2.0, 7.5)
    p_nb = prob_total_mas_de(2.0, 2.0, 7.5, dispersion=0.3)
    assert p_nb > p_pois


def test_prob_total_mas_de_disminuye_con_la_linea_y_en_rango():
    lineas = np.arange(0.5, 14.5, 1.0)
    probs = np.asarray(prob_total_mas_de(1.8, 2.2, lineas, dispersion=0.2))
    assert np.all(np.diff(probs) <= 1e-12)
    assert np.all(probs >= 0) and np.all(probs <= 1)


def test_prob_total_mas_de_con_ambos_cero_da_cero():
    assert float(prob_total_mas_de(0.0, 0.0, 0.5)) == pytest.approx(0.0, abs=1e-12)
    assert float(prob_total_mas_de(0.0, 0.0, 0.5, dispersion=0.3)) == pytest.approx(0.0, abs=1e-12)


# ------------------------------------------------------- prob_ambos_marcan

@pytest.mark.parametrize("la,lb", [(0.9, 1.3), (2.2, 0.4), (1.0, 1.0)])
def test_prob_ambos_marcan_poisson_es_producto_de_p_cero(la, lb):
    esperado = (1 - stats.poisson.pmf(0, la)) * (1 - stats.poisson.pmf(0, lb))
    assert prob_ambos_marcan(la, lb) == pytest.approx(esperado, rel=1e-12, abs=1e-12)


@pytest.mark.parametrize("la,lb", [(0.9, 1.3), (2.2, 0.4)])
@pytest.mark.parametrize("disp", [0.2, 0.6])
def test_prob_ambos_marcan_binomial_negativa_es_producto_de_p_cero(la, lb, disp):
    def p0(lam):
        n = 1 / disp
        return float(stats.nbinom.pmf(0, n, n / (n + lam)))
    esperado = (1 - p0(la)) * (1 - p0(lb))
    assert prob_ambos_marcan(la, lb, dispersion=disp) == pytest.approx(
        esperado, rel=1e-9, abs=1e-12)


def test_prob_ambos_marcan_en_rango_y_cero_si_un_lambda_es_cero():
    assert float(prob_ambos_marcan(0.0, 1.7)) == pytest.approx(0.0, abs=1e-12)
    assert float(prob_ambos_marcan(0.0, 1.7, dispersion=0.3)) == pytest.approx(0.0, abs=1e-12)
    p = float(prob_ambos_marcan(3.0, 4.0, dispersion=0.5))
    assert 0.0 <= p <= 1.0


# ------------------------------------------------------- estimar_dispersion

def test_estimar_dispersion_poisson_da_cerca_de_cero():
    rng = np.random.default_rng(12345)
    lam = rng.uniform(0.5, 3.0, size=40_000)
    y = rng.poisson(lam)
    assert estimar_dispersion(y, lam) == pytest.approx(0.0, abs=0.02)


@pytest.mark.parametrize("alpha_real", [0.2, 0.5])
def test_estimar_dispersion_nb_recupera_alpha_con_20_por_ciento(alpha_real):
    rng = np.random.default_rng(777)
    lam = rng.uniform(0.8, 3.5, size=80_000)
    n = 1 / alpha_real
    p = n / (n + lam)
    y = rng.negative_binomial(n, p)
    estimado = estimar_dispersion(y, lam)
    assert estimado == pytest.approx(alpha_real, rel=0.20)


def test_estimar_dispersion_nunca_negativa_con_subdispersion():
    rng = np.random.default_rng(3)
    lam = np.full(5_000, 2.0)
    y = rng.binomial(4, 0.5, size=5_000)  # varianza 1 < media 2: subdispersion
    assert estimar_dispersion(y, lam) >= 0.0


def test_estimar_dispersion_nunca_negativa_con_datos_constantes():
    y = np.array([2, 2, 2, 2, 2])
    lam = np.array([2.0, 2.0, 2.0, 2.0, 2.0])
    assert estimar_dispersion(y, lam) >= 0.0


# ------------------------------------------------------------- ModeloLiga

def _frame_liga(n: int = 30) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    return pd.DataFrame({
        "liga_goles_pp": rng.uniform(1.0, 1.6, n),
        "liga_tarjetas_pp": rng.uniform(1.5, 2.5, n),
        "liga_corners_pp": rng.uniform(4.0, 6.0, n),
        "gf_ewm": rng.uniform(0, 3, n),
    })


@pytest.mark.parametrize("objetivo,columna", [
    ("goles", "liga_goles_pp"),
    ("tarjetas", "liga_tarjetas_pp"),
    ("corners", "liga_corners_pp"),
])
def test_modelo_liga_predice_la_columna_de_liga_del_objetivo(objetivo, columna):
    X = _frame_liga()
    modelo = ModeloLiga(objetivo)
    pred = np.asarray(modelo.predecir(X))
    np.testing.assert_allclose(pred, X[columna].to_numpy(), rtol=1e-12)
    assert np.all(pred >= 0)


def test_modelo_liga_ajustar_es_no_op_y_devuelve_self():
    X = _frame_liga()
    modelo = ModeloLiga("goles")
    antes = np.asarray(modelo.predecir(X)).copy()
    y = pd.Series(np.arange(len(X), dtype=float))
    assert modelo.ajustar(X, y) is modelo
    np.testing.assert_allclose(np.asarray(modelo.predecir(X)), antes, rtol=1e-12)


def test_modelo_liga_objetivo_desconocido_da_value_error():
    with pytest.raises(ValueError):
        ModeloLiga("faltas")


# ------------------------------------------- ModeloPoisson / ModeloGBM

def _frame_sintetico(n: int = 1500, seed: int = 2024):
    """Frame con todas las variables de DICCIONARIO. y ~ Poisson(exp(0.3 + 0.5*gf_ewm))."""
    rng = np.random.default_rng(seed)
    datos: dict[str, np.ndarray] = {}
    gf = np.clip(rng.gamma(shape=4.0, scale=0.35, size=n), 0, None)  # media ~1.4
    for nombre in DICCIONARIO:
        datos[nombre] = rng.normal(1.2, 0.5, size=n)
    datos["gf_ewm"] = gf
    datos["liga_goles_pp"] = np.full(n, 1.3)
    datos["liga_tarjetas_pp"] = np.full(n, 2.0)
    datos["liga_corners_pp"] = np.full(n, 5.0)
    datos["es_local"] = rng.integers(0, 2, size=n).astype(float)
    datos["neutral"] = np.zeros(n)
    datos["sin_historial"] = np.zeros(n)
    datos["n_previos_temporada"] = rng.integers(0, 30, size=n).astype(float)
    datos["dias_descanso"] = rng.integers(2, 10, size=n).astype(float)
    X = pd.DataFrame(datos)
    lam = np.exp(0.3 + 0.5 * gf)
    y = rng.poisson(lam).astype(float)
    return X, pd.Series(y, index=X.index), lam


def _con_nans(X: pd.DataFrame, seed: int = 9) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    Xn = X.copy()
    for col in ["gf_ewm", "gc_ewm", "tarj_ewm", "corners_ewm", "dias_descanso"]:
        mascara = rng.random(len(Xn)) < 0.2
        Xn.loc[mascara, col] = np.nan
    return Xn


@pytest.mark.parametrize("clase,kwargs", [
    (ModeloPoisson, {"alpha": 1.0}),
    (ModeloGBM, {"random_state": 0}),
])
def test_modelo_aprende_la_senal_de_gf_ewm(clase, kwargs):
    X, y, lam = _frame_sintetico()
    modelo = clase("goles", **kwargs).ajustar(X, y)
    pred = np.asarray(modelo.predecir(X), dtype=float)

    assert pred.shape == (len(X),)
    assert np.all(np.isfinite(pred))
    assert np.all(pred >= 0)
    rho = stats.spearmanr(pred, X["gf_ewm"]).statistic
    assert rho > 0.5
    assert pred.mean() == pytest.approx(y.mean(), rel=0.10)


@pytest.mark.parametrize("clase,kwargs", [
    (ModeloPoisson, {"alpha": 1.0}),
    (ModeloGBM, {"random_state": 0}),
])
@pytest.mark.parametrize("objetivo", ["goles", "tarjetas", "corners"])
def test_modelo_acepta_los_tres_objetivos(clase, kwargs, objetivo):
    X, y, _ = _frame_sintetico(n=400)
    pred = np.asarray(clase(objetivo, **kwargs).ajustar(X, y).predecir(X))
    assert np.all(np.isfinite(pred)) and np.all(pred >= 0)


@pytest.mark.parametrize("clase,kwargs", [
    (ModeloPoisson, {"alpha": 1.0}),
    (ModeloGBM, {"random_state": 0}),
])
def test_modelo_tolera_nan_en_features(clase, kwargs):
    X, y, _ = _frame_sintetico()
    Xn = _con_nans(X)
    assert Xn.isna().any().any()
    modelo = clase("goles", **kwargs).ajustar(Xn, y)
    pred = np.asarray(modelo.predecir(Xn), dtype=float)
    assert np.all(np.isfinite(pred))
    assert np.all(pred >= 0)


@pytest.mark.parametrize("clase,kwargs", [
    (ModeloPoisson, {"alpha": 1.0}),
    (ModeloGBM, {"random_state": 0}),
])
def test_modelo_es_determinista_con_la_misma_semilla(clase, kwargs):
    X, y, _ = _frame_sintetico(n=800)
    p1 = np.asarray(clase("goles", **kwargs).ajustar(X, y).predecir(X))
    p2 = np.asarray(clase("goles", **kwargs).ajustar(X, y).predecir(X))
    np.testing.assert_array_equal(p1, p2)


def test_modelo_gbm_misma_semilla_mismas_predicciones_con_nan():
    X, y, _ = _frame_sintetico(n=800)
    Xn = _con_nans(X)
    p1 = ModeloGBM("goles", random_state=0).ajustar(Xn, y).predecir(Xn)
    p2 = ModeloGBM("goles", random_state=0).ajustar(Xn, y).predecir(Xn)
    np.testing.assert_array_equal(np.asarray(p1), np.asarray(p2))


@pytest.mark.parametrize("clase,kwargs", [
    (ModeloPoisson, {"alpha": 1.0}),
    (ModeloGBM, {"random_state": 0}),
])
def test_modelo_objetivo_desconocido_da_value_error(clase, kwargs):
    with pytest.raises(ValueError):
        clase("faltas", **kwargs)


@pytest.mark.parametrize("clase,kwargs", [
    (ModeloPoisson, {"alpha": 1.0}),
    (ModeloGBM, {"random_state": 0}),
])
def test_modelo_ajustar_descarta_filas_con_objetivo_nan(clase, kwargs):
    X, y, _ = _frame_sintetico(n=900)
    y_nan = y.copy()
    y_nan.iloc[::7] = np.nan  # ~13 % de filas sin objetivo
    sin_nan = y_nan.notna().to_numpy()

    con_nan = clase("goles", **kwargs).ajustar(X, y_nan)
    solo_validas = clase("goles", **kwargs).ajustar(X[sin_nan], y_nan[sin_nan])

    pred_a = np.asarray(con_nan.predecir(X), dtype=float)
    pred_b = np.asarray(solo_validas.predecir(X), dtype=float)
    assert np.all(np.isfinite(pred_a))
    np.testing.assert_allclose(pred_a, pred_b, rtol=1e-6, atol=1e-9)


def test_modelo_poisson_ajustar_devuelve_self():
    X, y, _ = _frame_sintetico(n=300)
    modelo = ModeloPoisson("goles", alpha=1.0)
    assert modelo.ajustar(X, y) is modelo


def test_modelo_gbm_ajustar_devuelve_self():
    X, y, _ = _frame_sintetico(n=300)
    modelo = ModeloGBM("goles", random_state=0)
    assert modelo.ajustar(X, y) is modelo


# ---------------------------------------------------------- filas_entrenables

def test_filas_entrenables_filtra_objetivo_nan_y_sin_historial():
    X = pd.DataFrame({
        "goles": [1.0, np.nan, 2.0, 0.0, 3.0, np.nan],
        "sin_historial": [0, 0, 1, 0, 0, 0],
        "gf_ewm": [1.0, 1.1, 1.2, 1.3, 1.4, 1.5],
    })
    salida = filas_entrenables(X, "goles")
    filas = salida if isinstance(salida, pd.DataFrame) else X.loc[salida]
    # Validas: 0 (1.0), 3 (0.0), 4 (3.0). Fuera: 1 (NaN), 2 (sin historial), 5 (NaN).
    assert list(filas.index) == [0, 3, 4]
    assert filas["goles"].notna().all()
    assert (filas["sin_historial"] == 0).all()


def test_filas_entrenables_usa_la_columna_del_objetivo():
    X = pd.DataFrame({
        "goles": [1.0, 2.0],
        "tarjetas": [np.nan, 4.0],
        "corners": [6.0, np.nan],
        "sin_historial": [0, 0],
    })
    salida_t = filas_entrenables(X, "tarjetas")
    filas_t = salida_t if isinstance(salida_t, pd.DataFrame) else X.loc[salida_t]
    assert list(filas_t.index) == [1]

    salida_c = filas_entrenables(X, "corners")
    filas_c = salida_c if isinstance(salida_c, pd.DataFrame) else X.loc[salida_c]
    assert list(filas_c.index) == [0]


def test_filas_entrenables_no_modifica_la_entrada():
    X = pd.DataFrame({"goles": [1.0, np.nan], "sin_historial": [0, 0]})
    copia = X.copy()
    filas_entrenables(X, "goles")
    pd.testing.assert_frame_equal(X, copia)
