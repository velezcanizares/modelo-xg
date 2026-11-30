"""Pruebas de regresión de la verificación independiente de M3 (S15, L7).

Cubre: bootstrap del conteo por partido (B1), calibración por cuantiles y curvas SVG (B2),
regla de elección con "sin mejora (gana la referencia)" y ``ModeloLigaCondicion``.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from modelo.modelos import ModeloLigaCondicion
from modelo.validacion import (
    SIN_MEJORA,
    bootstrap_diferencia,
    bootstrap_diferencia_por_partido,
    calibracion_cuantiles,
    curva_svg,
    informe,
    veredicto,
)
from tests.test_modelo_validacion import _pred


# ------------------------------------------------------------------ B1: bootstrap por partido

def test_bootstrap_conteo_por_partido():
    """Dos filas de un partido comparten el efecto: remuestrear filas daría un IC demasiado
    angosto y declararía significativo un efecto que es solo ruido de partido."""
    rng = np.random.default_rng(0)
    n_part = 60
    efecto = rng.normal(0, 1.0, n_part)            # ruido propio de cada partido, media ~0
    a = np.repeat(efecto, 2)                       # las dos filas del partido lo comparten
    b = np.zeros(2 * n_part)
    partido = np.repeat(np.arange(n_part), 2)
    por_fila = bootstrap_diferencia(a, b, n=2000, semilla=1)
    por_partido = bootstrap_diferencia_por_partido(a, b, partido, n=2000, semilla=1)
    ancho_fila = por_fila["ci_alto"] - por_fila["ci_bajo"]
    ancho_partido = por_partido["ci_alto"] - por_partido["ci_bajo"]
    assert por_partido["media"] == pytest.approx(por_fila["media"], abs=1e-12)
    assert ancho_partido > ancho_fila * 1.2


def test_bootstrap_por_partido_promedia_las_filas_de_cada_partido():
    a = np.array([1.0, 3.0, 2.0, 2.0])
    b = np.zeros(4)
    r = bootstrap_diferencia_por_partido(a, b, ["x", "x", "y", "y"], n=100, semilla=0)
    assert r["media"] == pytest.approx(2.0)
    assert r["ci_bajo"] == pytest.approx(2.0) and r["ci_alto"] == pytest.approx(2.0)


def test_bootstrap_por_partido_es_determinista():
    rng = np.random.default_rng(2)
    a, b = rng.normal(size=40), rng.normal(size=40)
    p = np.repeat(np.arange(20), 2)
    assert bootstrap_diferencia_por_partido(a, b, p, 300, 5) == \
        bootstrap_diferencia_por_partido(a, b, p, 300, 5)


# ------------------------------------------------------------------ B2: calibración

def test_calibracion_cuantiles_bins_con_igual_n_y_suma_total():
    rng = np.random.default_rng(1)
    p = rng.beta(2, 8, 1000)                        # concentrada en valores bajos
    y = (rng.uniform(size=1000) < p).astype(int)
    t = calibracion_cuantiles(p, y, bins=10)
    assert len(t) == 10
    assert int(t["n"].sum()) == 1000
    assert t["n"].min() == t["n"].max() == 100      # deciles reales, no de ancho fijo
    assert t["p_media"].is_monotonic_increasing


def test_calibracion_cuantiles_fusiona_bins_con_pocos_datos():
    p = np.linspace(0.05, 0.95, 50)
    y = (p > 0.5).astype(int)
    t = calibracion_cuantiles(p, y, bins=10, min_n=20)
    assert len(t) == 2 and int(t["n"].sum()) == 50
    assert (t["n"] >= 20).all()
    assert len(calibracion_cuantiles(p[:5], y[:5], bins=10, min_n=20)) == 1


def test_curva_svg_es_svg_valido_y_nombra_las_series():
    t = calibracion_cuantiles(np.linspace(0.1, 0.9, 100), (np.linspace(0.1, 0.9, 100) > 0.5).astype(int))
    svg = curva_svg({"poisson": t, "liga": t}, "goles_mas_2.5")
    assert svg.startswith("<svg") and svg.rstrip().endswith("</svg>")
    assert "poisson" in svg and "liga" in svg and "goles_mas_2.5" in svg


def _pred_con_referencias(n=80, seed=4):
    rng = np.random.default_rng(seed)
    partidos = []
    for i in range(n):
        ll, lv = rng.uniform(0.7, 1.9, 2)
        partidos.append({
            "fecha": pd.Timestamp("2025-01-04") + pd.Timedelta(days=i), "local": "A", "visita": "B",
            "goles": (int(rng.poisson(ll)), int(rng.poisson(lv))),
            "tarjetas": (int(rng.poisson(2)), int(rng.poisson(2))),
            "corners": (int(rng.poisson(5)), int(rng.poisson(5))),
            "lam": {"liga": (1.3, 1.3), "liga_condicion": (1.4, 1.2), "poisson": (ll, lv)},
            "disp": {"liga": 0.0, "liga_condicion": 0.0, "poisson": 0.0},
        })
    return _pred(partidos)


def test_informe_calibracion_cubre_todos_los_mercados_con_curvas(tmp_path):
    md = informe(_pred_con_referencias(), n_boot=50, semilla=0, ruta_figuras=tmp_path)
    mercados = ["ambos_marcan", "goles_mas_1.5", "goles_local_mas_0.5", "tarjetas_mas_4.5",
                "tarjetas_visita_mas_2.5", "corners_mas_9.5", "corners_local_mas_5.5"]
    for mk in mercados:
        assert f"### {mk}" in md, mk
        assert f"calibracion/{mk}.svg" in md
        assert (tmp_path / f"{mk}.svg").read_text().startswith("<svg")
    assert len(list(tmp_path.glob("*.svg"))) == 24


def test_informe_sin_ruta_de_figuras_no_escribe_ni_enlaza():
    md = informe(_pred_con_referencias(), n_boot=50, semilla=0)
    assert ".svg" not in md


# ------------------------------------------------------------------ elección y referencias

def test_informe_gana_la_referencia_da_sin_mejora():
    """Si la referencia tiene el menor log loss, el veredicto es 'sin mejora (gana la referencia)'."""
    rng = np.random.default_rng(8)
    partidos = []
    for i in range(80):
        partidos.append({
            "fecha": pd.Timestamp("2025-01-04") + pd.Timedelta(days=i), "local": "A", "visita": "B",
            "goles": (int(rng.poisson(1.3)), int(rng.poisson(1.3))),
            "lam": {"liga": (1.3, 1.3), "poisson": (3.5, 0.2)},   # modelo claramente malo
            "disp": {"liga": 0.0, "poisson": 0.0},
        })
    md = informe(_pred(partidos, con=("goles",)), n_boot=50, semilla=0)
    fila = next(l for l in md.splitlines() if l.startswith("| `goles_mas_2.5`"))
    assert SIN_MEJORA in fila
    assert "`liga`" in fila  # modelo elegido = la referencia
    assert "sesgo de selección" in md


def test_veredicto_texto_exacto_de_referencia():
    assert SIN_MEJORA == "sin mejora (gana la referencia)"
    assert veredicto({"media": 0.0, "ci_bajo": -1, "ci_alto": 1}) == "sin diferencia significativa"


def test_informe_incluye_liga_condicion_y_dice_que_mejoras_sobreviven():
    md = informe(_pred_con_referencias(), n_boot=50, semilla=0)
    assert "`liga_condicion`" in md
    assert "Δ LL vs `liga_condicion`" in md
    assert "Contra la referencia más exigente `liga_condicion`" in md


# ------------------------------------------------------------------ ModeloLigaCondicion

def _frame_condicion():
    return pd.DataFrame({"es_local": [1, 1, 0, 0, 1, 0]})


def test_liga_condicion_promedia_por_local_y_visita():
    X = _frame_condicion()
    y = pd.Series([2.0, 4.0, 1.0, 0.0, 3.0, 2.0])
    m = ModeloLigaCondicion("goles")
    assert m.ajustar(X, y) is m
    pred = m.predecir(pd.DataFrame({"es_local": [1, 0, 1]}))
    np.testing.assert_allclose(pred, [3.0, 1.0, 3.0])


def test_liga_condicion_ignora_objetivo_nan_y_usa_media_global_de_respaldo():
    X = pd.DataFrame({"es_local": [1, 1, 0, 1]})
    y = pd.Series([2.0, np.nan, np.nan, 4.0])
    m = ModeloLigaCondicion("tarjetas").ajustar(X, y)
    pred = m.predecir(pd.DataFrame({"es_local": [1, 0, np.nan]}))
    # local: media(2,4)=3; visita sin datos -> media global 3; es_local NaN -> media global 3
    np.testing.assert_allclose(pred, [3.0, 3.0, 3.0])


def test_liga_condicion_objetivo_desconocido_y_no_negativa():
    with pytest.raises(ValueError):
        ModeloLigaCondicion("faltas")
    m = ModeloLigaCondicion("corners").ajustar(_frame_condicion(), pd.Series([0.0] * 6))
    assert (m.predecir(_frame_condicion()) >= 0).all()
