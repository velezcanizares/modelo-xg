"""Pruebas de ``resumen_mercados`` y ``tabla_calibracion`` (M5, tablas validacion_ml y calibracion_ml)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from modelo.validacion import (
    COLUMNAS_VALIDACION,
    SIN_MEJORA,
    informe,
    resumen_mercados,
    tabla_calibracion,
)
from tests.test_modelo_validacion import _pred


def _pred_ml(n=80, seed=4, malo=False):
    rng = np.random.default_rng(seed)
    partidos = []
    for i in range(n):
        ll, lv = rng.uniform(0.7, 1.9, 2)
        goles = (int(rng.poisson(ll)), int(rng.poisson(lv)))
        partidos.append({
            "fecha": pd.Timestamp("2025-01-04") + pd.Timedelta(days=i), "local": "A", "visita": "B",
            "goles": goles,
            "tarjetas": (int(rng.poisson(2)), int(rng.poisson(2))),
            "corners": (int(rng.poisson(5)), int(rng.poisson(5))),
            "lam": {"liga": (1.3, 1.3), "liga_condicion": (1.4, 1.2),
                    "poisson": (3.5, 0.2) if malo else (ll, lv)},
            "disp": {"liga": 0.0, "liga_condicion": 0.0, "poisson": 0.0},
        })
    return _pred(partidos)


def test_resumen_una_fila_por_mercado_con_las_columnas_de_la_tabla():
    r = resumen_mercados(_pred_ml(), n_boot=50, semilla=0, periodo="2025")
    assert list(r.columns) == COLUMNAS_VALIDACION
    assert len(r) == 24 and r["mercado"].is_unique
    assert set(r["objetivo"]) == {"goles", "tarjetas", "corners"}
    assert (r["n"] == 80).all() and (r["periodo"] == "2025").all()
    assert r["ll_gbm"].isna().all()              # modelo no corrido -> vacío
    assert r["ll_poisson"].notna().all()


def test_resumen_coincide_con_la_regla_de_eleccion_del_informe():
    pred = _pred_ml()
    r = resumen_mercados(pred, n_boot=50, semilla=0).set_index("mercado")
    ll = r[["ll_liga", "ll_liga_condicion", "ll_poisson"]]
    esperado = ll.idxmin(axis=1).str.replace("ll_", "", regex=False)
    assert (r["modelo_elegido"] == esperado).all()
    md = informe(pred, n_boot=50, semilla=0)
    fila = next(l for l in md.splitlines() if l.startswith("| `goles_mas_2.5`"))
    assert f"`{r.loc['goles_mas_2.5', 'modelo_elegido']}`" in fila


def test_resumen_gana_la_referencia_deja_delta_vacio():
    r = resumen_mercados(_pred_ml(malo=True), n_boot=50, semilla=0).set_index("mercado")
    fila = r.loc["goles_mas_2.5"]
    assert fila["modelo_elegido"] in ("liga", "liga_condicion")
    assert fila["veredicto_liga"] == SIN_MEJORA and fila["veredicto_liga_condicion"] == SIN_MEJORA
    assert np.isnan(fila["delta_liga"]) and np.isnan(fila["ci_bajo_liga_condicion"])


def test_resumen_si_gana_el_modelo_trae_delta_e_ic_ordenados():
    r = resumen_mercados(_pred_ml(), n_boot=100, semilla=0)
    ganadores = r[~r["modelo_elegido"].isin(["liga", "liga_condicion"])]
    assert len(ganadores) > 0
    for c in ("liga", "liga_condicion"):
        assert ganadores[f"delta_{c}"].notna().all()
        assert (ganadores[f"ci_bajo_{c}"] <= ganadores[f"ci_alto_{c}"]).all()
        assert ganadores[f"veredicto_{c}"].isin(
            ["mejora significativa", "sin diferencia significativa", "peor"]).all()


def test_resumen_es_determinista():
    pred = _pred_ml()
    pd.testing.assert_frame_equal(resumen_mercados(pred, 60, 3), resumen_mercados(pred, 60, 3))


def test_tabla_calibracion_modelo_elegido_y_liga_por_mercado():
    pred = _pred_ml()
    res = resumen_mercados(pred, n_boot=50, semilla=0)
    t = tabla_calibracion(pred, res)
    assert list(t.columns) == ["mercado", "modelo", "bin", "p_media", "frecuencia", "n"]
    assert set(t["mercado"]) == set(res["mercado"])
    assert not t.duplicated(["mercado", "modelo", "bin"]).any()
    assert (t["bin"] >= 1).all()
    for (mk, modelo), g in t.groupby(["mercado", "modelo"]):
        assert int(g["n"].sum()) == 80
        assert g["p_media"].between(0, 1).all() and g["frecuencia"].between(0, 1).all()
        assert modelo in ("liga", res.set_index("mercado").loc[mk, "modelo_elegido"])
    assert (t[t["modelo"] == "liga"].groupby("mercado").size() >= 1).all()


def test_tabla_calibracion_sin_resumen_calcula_el_elegido():
    pred = _pred_ml()
    a = tabla_calibracion(pred)
    b = tabla_calibracion(pred, resumen_mercados(pred, n_boot=10))
    pd.testing.assert_frame_equal(a, b)
