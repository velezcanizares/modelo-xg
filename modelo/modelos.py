"""Modelos de conteo y probabilidades de mercado (M2, specs S6 y S13).

Funciones puras, sin I/O. Cada fila es un equipo en un partido y el modelo estima su valor
esperado λ (goles, tarjetas o córners). De λ salen las probabilidades de las líneas.

Modelos (todos con ``ajustar(X, y) -> self`` y ``predecir(X) -> λ >= 0``):

- ``ModeloLiga``: referencia. λ = promedio de la liga anterior al partido (columna
  ``liga_<objetivo>_pp``). No aprende nada.
- ``ModeloLigaCondicion``: referencia más exigente: media de entrenamiento del objetivo por
  condición (local / visita).
- ``ModeloPoisson``: regresión de Poisson regularizada (L2, ``alpha``) con enlace log:
  λ = exp(β0 + β·z), z = variables estandarizadas. Los NaN se imputan con la mediana de
  entrenamiento (calculada tras descartar las filas sin objetivo).
- ``ModeloGBM``: gradient boosting con pérdida Poisson (``HistGradientBoostingRegressor``),
  poco profundo y con semilla fija. Acepta NaN de forma nativa.

Probabilidades (X conteo; ``linea`` termina en .5, así P(X > linea) = 1 - F(floor(linea))):

- Poisson (dispersión 0): P(X = k) = e^-λ λ^k / k!.
- Binomial negativa (dispersión a > 0): media λ y varianza λ + a·λ². Con n = 1/a y
  p = n/(n + λ): P(X = k) = C(k+n-1, k) p^n (1-p)^k.
- Total del partido: dos conteos independientes. Sin dispersión, la suma es Poisson(λa + λb).
  Con dispersión se usa una binomial negativa con los momentos combinados: media
  m = λa + λb, varianza m + a·(λa² + λb²), es decir dispersión combinada
  a_c = a·(λa² + λb²)/m².
- Ambos marcan: (1 - P(0 | λa))·(1 - P(0 | λb)), con P(0 | λ) = e^-λ (Poisson) o
  p^n (binomial negativa).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.preprocessing import StandardScaler

from modelo.variables import DICCIONARIO

OBJETIVOS_MODELO = ("goles", "tarjetas", "corners")
VARIABLES = list(DICCIONARIO)  # las variables del diccionario (sin identificadores ni objetivos)
_COLUMNA_LIGA = {
    "goles": "liga_goles_pp",
    "tarjetas": "liga_tarjetas_pp",
    "corners": "liga_corners_pp",
}


def _validar_objetivo(objetivo: str) -> str:
    if objetivo not in OBJETIVOS_MODELO:
        raise ValueError(f"objetivo desconocido: {objetivo!r}; use uno de {OBJETIVOS_MODELO}")
    return objetivo


def filas_entrenables(X: pd.DataFrame, objetivo: str) -> pd.DataFrame:
    """Filas con ``X[objetivo]`` no NaN y ``sin_historial == 0`` (no modifica la entrada)."""
    _validar_objetivo(objetivo)
    mascara = X[objetivo].notna()
    if "sin_historial" in X.columns:
        mascara &= X["sin_historial"].fillna(0) == 0
    return X.loc[mascara].copy()


def _matriz(X: pd.DataFrame) -> np.ndarray:
    """Columnas del diccionario como matriz float (las que falten quedan en NaN)."""
    return X.reindex(columns=VARIABLES).to_numpy(dtype=float)


def _y_valido(X: pd.DataFrame, y) -> tuple[np.ndarray, np.ndarray]:
    y = np.asarray(pd.Series(y), dtype=float)
    ok = ~np.isnan(y)
    return _matriz(X)[ok], y[ok]


class ModeloLiga:
    """Referencia: λ = promedio de la liga anterior al partido para el objetivo."""

    def __init__(self, objetivo: str):
        self.objetivo = _validar_objetivo(objetivo)

    def ajustar(self, X, y=None) -> "ModeloLiga":
        return self

    def predecir(self, X: pd.DataFrame) -> np.ndarray:
        lam = X[_COLUMNA_LIGA[self.objetivo]].to_numpy(dtype=float)
        return np.maximum(lam, 0.0)


class ModeloLigaCondicion:
    """Referencia más exigente: promedio de entrenamiento del objetivo por condición.

    ``ajustar`` guarda la media de ``y`` para ``es_local == 1`` y para ``es_local == 0`` por
    separado (y la media global como respaldo). ``predecir`` devuelve esa media según
    ``es_local`` de cada fila. Separa la mejora real de la simple ventaja de local.
    """

    def __init__(self, objetivo: str):
        self.objetivo = _validar_objetivo(objetivo)

    def ajustar(self, X: pd.DataFrame, y) -> "ModeloLigaCondicion":
        y = np.asarray(pd.Series(y), dtype=float)
        loc = X["es_local"].to_numpy(dtype=float)
        ok = ~np.isnan(y)
        self.media_ = float(y[ok].mean()) if ok.any() else 0.0
        self.media_local_ = float(y[ok & (loc == 1)].mean()) if (ok & (loc == 1)).any() else self.media_
        self.media_visita_ = float(y[ok & (loc == 0)].mean()) if (ok & (loc == 0)).any() else self.media_
        return self

    def predecir(self, X: pd.DataFrame) -> np.ndarray:
        loc = X["es_local"].to_numpy(dtype=float)
        lam = np.where(loc == 1, self.media_local_,
                       np.where(loc == 0, self.media_visita_, self.media_))
        return np.maximum(lam, 0.0)


class ModeloPoisson:
    """Regresión de Poisson con regularización L2 sobre variables estandarizadas."""

    def __init__(self, objetivo: str, alpha: float = 1.0, max_iter: int = 1000):
        self.objetivo = _validar_objetivo(objetivo)
        self.alpha = alpha
        self.max_iter = max_iter

    def _preparar(self, M: np.ndarray) -> np.ndarray:
        M = np.where(np.isnan(M), self.medianas_, M)
        return self.escalador_.transform(M)

    def ajustar(self, X: pd.DataFrame, y) -> "ModeloPoisson":
        M, y = _y_valido(X, y)
        with np.errstate(all="ignore"):
            med = np.nanmedian(M, axis=0)
        self.medianas_ = np.where(np.isnan(med), 0.0, med)
        M = np.where(np.isnan(M), self.medianas_, M)
        self.escalador_ = StandardScaler().fit(M)
        self.modelo_ = PoissonRegressor(alpha=self.alpha, max_iter=self.max_iter)
        self.modelo_.fit(self.escalador_.transform(M), y)
        return self

    def predecir(self, X: pd.DataFrame) -> np.ndarray:
        lam = self.modelo_.predict(self._preparar(_matriz(X)))
        return np.maximum(lam, 0.0)


class ModeloGBM:
    """Gradient boosting con pérdida Poisson, poco profundo y con semilla fija."""

    def __init__(self, objetivo: str, random_state: int = 0, max_iter: int = 150,
                 max_depth: int = 3, learning_rate: float = 0.05, min_samples_leaf: int = 40):
        self.objetivo = _validar_objetivo(objetivo)
        self.random_state = random_state
        self.max_iter = max_iter
        self.max_depth = max_depth
        self.learning_rate = learning_rate
        self.min_samples_leaf = min_samples_leaf

    def ajustar(self, X: pd.DataFrame, y) -> "ModeloGBM":
        M, y = _y_valido(X, y)
        self.modelo_ = HistGradientBoostingRegressor(
            loss="poisson", max_iter=self.max_iter, max_depth=self.max_depth,
            learning_rate=self.learning_rate, min_samples_leaf=self.min_samples_leaf,
            early_stopping=False, random_state=self.random_state)
        self.modelo_.fit(M, y)
        return self

    def predecir(self, X: pd.DataFrame) -> np.ndarray:
        return np.maximum(self.modelo_.predict(_matriz(X)), 0.0)


def estimar_dispersion(y, lam) -> float:
    """Dispersión por momentos: max(0, Σ((y-λ)² - y) / Σ λ²).

    Sale de Var(y) = λ + a·λ² ⇒ E[(y-λ)² - y] = a·λ². Es 0 si no hay sobredispersión.
    """
    y = np.asarray(y, dtype=float)
    lam = np.asarray(lam, dtype=float)
    ok = np.isfinite(y) & np.isfinite(lam)
    y, lam = y[ok], lam[ok]
    den = float(np.sum(lam ** 2))
    if den <= 0:
        return 0.0
    return float(max(0.0, np.sum((y - lam) ** 2 - y) / den))


def _salida(x):
    x = np.asarray(x, dtype=float)
    return float(x) if x.ndim == 0 else x


def _sf(lam, linea, dispersion):
    """P(X > linea) para media ``lam`` y dispersión ``dispersion`` (vectorizado)."""
    lam, linea, disp = np.broadcast_arrays(
        np.asarray(lam, dtype=float), np.asarray(linea, dtype=float),
        np.asarray(dispersion, dtype=float))
    k = np.floor(linea)
    lam_ok = np.where(lam > 0, lam, 1.0)
    usa_nb = disp > 0
    n = 1.0 / np.where(usa_nb, disp, 1.0)
    pois = stats.poisson.sf(k, lam_ok)
    nb = stats.nbinom.sf(k, n, n / (n + lam_ok))
    res = np.where(usa_nb, nb, pois)
    res = np.where(lam > 0, res, 0.0)
    return np.clip(res, 0.0, 1.0)


def prob_mas_de(lam, linea, dispersion=0.0):
    """P(X > linea) para un equipo: Poisson(λ) o binomial negativa (n = 1/a, p = n/(n+λ))."""
    return _salida(_sf(lam, linea, dispersion))


def prob_total_mas_de(lam_a, lam_b, linea, dispersion=0.0):
    """P(X_a + X_b > linea) con conteos independientes.

    Sin dispersión, Poisson(λa + λb). Con dispersión, binomial negativa con media
    m = λa + λb y varianza m + a·(λa² + λb²).
    """
    la = np.asarray(lam_a, dtype=float)
    lb = np.asarray(lam_b, dtype=float)
    m = la + lb
    m_ok = np.where(m > 0, m, 1.0)
    disp_c = np.asarray(dispersion, dtype=float) * (la ** 2 + lb ** 2) / m_ok ** 2
    return _salida(_sf(m, linea, disp_c))


def prob_ambos_marcan(lam_a, lam_b, dispersion=0.0):
    """(1 - P(0 | λa))·(1 - P(0 | λb)); P(0|λ) = e^-λ (Poisson) o p^n (bin. negativa)."""
    def p_algo(lam):
        lam = np.asarray(lam, dtype=float)
        disp = np.asarray(dispersion, dtype=float)
        n = 1.0 / np.where(disp > 0, disp, 1.0)
        p0 = np.where(disp > 0, (n / (n + lam)) ** n, np.exp(-lam))
        return 1.0 - p0
    return _salida(np.clip(p_algo(lam_a) * p_algo(lam_b), 0.0, 1.0))
