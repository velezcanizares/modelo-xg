"""RED de ``app/modelo_app.py`` (M6, spec S17; apoya S16 y S10).

Funciones puras, sin Streamlit ni Supabase. Convenciones que asumen estas pruebas (si el
implementador elige otra, debe avisar al orquestador):

- ``pron_partido``: filas de ``pronosticos_ml`` de UN partido (24 mercados), con
  ``mercado, prob`` (probabilidad en [0, 1]), ``lambda_local, lambda_visita``, ``fecha, jornada,
  local, visita, modelo, version_modelo``. Cada mercado lleva el λ de su objetivo (goles,
  tarjetas o córners), como en la tabla.
- ``validacion``: una fila por mercado con ``mercado, veredicto_liga, veredicto_liga_condicion``
  (texto de ``modelo.validacion.veredicto``).
- ``tabla_mercados`` devuelve un DataFrame con columnas ``mercado`` (etiqueta humana),
  ``prob_pct`` (0-100), ``cuota_justa``, ``confiable`` (bool) y ``veredicto`` (texto).
- ``partidos_disponibles`` devuelve un DataFrame con una fila por partido y la columna
  ``etiqueta``.
- ``resumen_lambdas`` devuelve ``{"goles": {"local", "visita"}, "tarjetas": {...},
  "corners": {...}}``.
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ / "app") not in sys.path:
    sys.path.insert(0, str(RAIZ / "app"))

# Los 24 mercados de S14 (mismos slugs que escribe modelo.pronosticar).
SLUGS = [
    "goles_mas_1.5", "goles_mas_2.5", "goles_mas_3.5", "ambos_marcan",
    "goles_local_mas_0.5", "goles_local_mas_1.5", "goles_visita_mas_0.5", "goles_visita_mas_1.5",
    "tarjetas_mas_3.5", "tarjetas_mas_4.5", "tarjetas_mas_5.5",
    "tarjetas_local_mas_1.5", "tarjetas_local_mas_2.5", "tarjetas_visita_mas_1.5", "tarjetas_visita_mas_2.5",
    "corners_mas_8.5", "corners_mas_9.5", "corners_mas_10.5",
    "corners_local_mas_3.5", "corners_local_mas_4.5", "corners_local_mas_5.5",
    "corners_visita_mas_3.5", "corners_visita_mas_4.5", "corners_visita_mas_5.5",
]
# Mercados con veredicto «mejora significativa» frente a ambas referencias (confiables).
CONFIABLES = {"goles_mas_2.5", "ambos_marcan", "tarjetas_mas_4.5"}
VEREDICTO_CONFIABLE = "↑ mejor que el promedio"
VEREDICTO_NO = "sin mejora probada"
LAMBDAS = {"goles": (1.8, 1.1), "tarjetas": (2.4, 2.9), "corners": (4.7, 4.2)}


@pytest.fixture
def ma():
    """El módulo bajo prueba; si no existe, cada prueba falla con ImportError (RED)."""
    return importlib.import_module("modelo_app")


def _pron_partido(fecha="2030-03-14", local="Universidad de Chile", visita="Colo-Colo", jornada=2):
    filas = []
    for slug in SLUGS:
        obj = "goles" if slug == "ambos_marcan" else slug.split("_")[0]
        ll, lv = LAMBDAS[obj]
        p = 0.5
        if slug == "goles_mas_3.5":
            p = 0.0  # probabilidad cero: la cuota justa no existe
        filas.append({"temporada": 2030, "fecha": pd.Timestamp(fecha), "jornada": jornada,
                      "local": local, "visita": visita, "mercado": slug, "prob": p,
                      "lambda_local": ll, "lambda_visita": lv, "modelo": "poisson",
                      "version_modelo": "v1", "liga": "CHI"})
    return pd.DataFrame(filas)


def _validacion():
    filas = []
    for slug in SLUGS:
        if slug in CONFIABLES:
            liga = condicion = "mejora significativa"
        elif slug == "goles_mas_1.5":
            # Mejora a liga pero no a liga_condicion: NO es confiable (S16 exige las dos).
            liga, condicion = "mejora significativa", "sin diferencia significativa"
        elif slug == "goles_mas_3.5":
            liga, condicion = "peor", "peor"
        else:
            liga, condicion = "sin diferencia significativa", "sin diferencia significativa"
        filas.append({"mercado": slug, "objetivo": slug.split("_")[0], "n": 812,
                      "modelo_elegido": "liga", "veredicto_liga": liga,
                      "veredicto_liga_condicion": condicion, "periodo": "2025-2026"})
    return pd.DataFrame(filas)


# ---------------------------------------------------------------- etiqueta_mercado (S17)

def test_etiqueta_ejemplo_del_spec(ma):
    assert ma.etiqueta_mercado("goles_mas_2.5") == "Más de 2,5 goles"


@pytest.mark.parametrize("slug", SLUGS)
def test_cada_slug_tiene_etiqueta_en_espanol_con_coma(ma, slug):
    texto = ma.etiqueta_mercado(slug)
    assert isinstance(texto, str) and texto.strip()
    assert "." not in texto  # decimales con coma, nunca punto
    assert texto[0].isupper()


def test_etiquetas_de_los_24_mercados_son_distintas(ma):
    etiquetas = [ma.etiqueta_mercado(s) for s in SLUGS]
    assert len(set(etiquetas)) == 24


def test_etiqueta_de_ambos_marcan(ma):
    assert "Ambos marcan" in ma.etiqueta_mercado("ambos_marcan")


def test_etiqueta_de_tarjetas_y_corners(ma):
    assert ma.etiqueta_mercado("tarjetas_mas_3.5") == "Más de 3,5 tarjetas"
    assert ma.etiqueta_mercado("corners_mas_8.5") == "Más de 8,5 córners"


def test_etiqueta_por_equipo_dice_local_o_visita(ma):
    assert "Local" in ma.etiqueta_mercado("goles_local_mas_0.5")
    assert "Visita" in ma.etiqueta_mercado("corners_visita_mas_5.5")
    assert "0,5" in ma.etiqueta_mercado("goles_local_mas_0.5")
    assert "5,5" in ma.etiqueta_mercado("corners_visita_mas_5.5")


# ---------------------------------------------------------------- tabla_mercados (S17)

def test_tabla_tiene_24_filas_y_columnas_de_la_pagina(ma):
    t = ma.tabla_mercados(_pron_partido(), _validacion())
    assert isinstance(t, pd.DataFrame)
    assert len(t) == 24
    for col in ("mercado", "prob_pct", "cuota_justa", "confiable", "veredicto"):
        assert col in t.columns, list(t.columns)


def test_tabla_usa_etiquetas_humanas_no_slugs(ma):
    t = ma.tabla_mercados(_pron_partido(), _validacion())
    assert set(t["mercado"]) == {ma.etiqueta_mercado(s) for s in SLUGS}
    assert "goles_mas_2.5" not in set(t["mercado"])


def test_prob_pct_es_la_probabilidad_en_porcentaje(ma):
    t = ma.tabla_mercados(_pron_partido(), _validacion())
    fila = t[t["mercado"] == "Más de 2,5 goles"].iloc[0]
    assert fila["prob_pct"] == pytest.approx(50.0)


def test_cuota_justa_es_uno_sobre_p_redondeada_a_dos(ma):
    pron = _pron_partido()
    pron.loc[pron["mercado"] == "goles_mas_2.5", "prob"] = 0.37
    t = ma.tabla_mercados(pron, _validacion())
    fila = t[t["mercado"] == "Más de 2,5 goles"].iloc[0]
    assert fila["cuota_justa"] == pytest.approx(round(1 / 0.37, 2))
    assert fila["cuota_justa"] == pytest.approx(2.70)


def test_cuota_justa_none_cuando_la_probabilidad_es_cero(ma):
    t = ma.tabla_mercados(_pron_partido(), _validacion())
    fila = t[t["mercado"] == "Más de 3,5 goles"].iloc[0]
    assert fila["prob_pct"] == pytest.approx(0.0)
    assert fila["cuota_justa"] is None or pd.isna(fila["cuota_justa"])


def test_confiable_exige_mejorar_a_liga_y_a_liga_condicion(ma):
    t = ma.tabla_mercados(_pron_partido(), _validacion())
    por_mercado = dict(zip(t["mercado"], t["confiable"]))
    assert bool(por_mercado[ma.etiqueta_mercado("goles_mas_2.5")]) is True
    # Mejora a liga pero no a liga_condicion: no confiable.
    assert not por_mercado[ma.etiqueta_mercado("goles_mas_1.5")]
    assert int(t["confiable"].sum()) == len(CONFIABLES)


def test_veredicto_texto_de_confiable_y_no(ma):
    t = ma.tabla_mercados(_pron_partido(), _validacion())
    ok = t[t["mercado"] == ma.etiqueta_mercado("ambos_marcan")].iloc[0]
    no = t[t["mercado"] == ma.etiqueta_mercado("goles_mas_1.5")].iloc[0]
    assert ok["veredicto"] == VEREDICTO_CONFIABLE
    assert no["veredicto"] == VEREDICTO_NO


def test_mercado_sin_validacion_no_es_confiable(ma):
    val = _validacion().iloc[:-1]  # falta un mercado en la validación
    t = ma.tabla_mercados(_pron_partido(), val)
    assert len(t) == 24
    assert int(t["confiable"].sum()) == len(CONFIABLES)


def test_tabla_no_modifica_los_argumentos(ma):
    pron, val = _pron_partido(), _validacion()
    pron0, val0 = pron.copy(deep=True), val.copy(deep=True)
    ma.tabla_mercados(pron, val)
    pd.testing.assert_frame_equal(pron, pron0)
    pd.testing.assert_frame_equal(val, val0)


# ---------------------------------------------------------------- solo_confiables (S17)

def test_solo_confiables_deja_solo_las_filas_confiables(ma):
    t = ma.tabla_mercados(_pron_partido(), _validacion())
    s = ma.solo_confiables(t)
    assert len(s) == len(CONFIABLES)
    assert s["confiable"].all()
    assert set(s["mercado"]) == {ma.etiqueta_mercado(x) for x in CONFIABLES}


def test_solo_confiables_no_cambia_la_tabla_original(ma):
    t = ma.tabla_mercados(_pron_partido(), _validacion())
    n = len(t)
    ma.solo_confiables(t)
    assert len(t) == n


def test_solo_confiables_sin_ninguno_devuelve_vacio(ma):
    val = _validacion()
    val["veredicto_liga"] = "peor"
    t = ma.tabla_mercados(_pron_partido(), val)
    assert len(ma.solo_confiables(t)) == 0


# ---------------------------------------------------------------- partidos_disponibles (S17)

def _tres_partidos():
    return pd.concat([
        _pron_partido(fecha="2030-03-15", local="Colo-Colo", visita="Unión La Calera", jornada=2),
        _pron_partido(fecha="2030-03-14", local="Universidad de Chile", visita="Colo-Colo", jornada=2),
        _pron_partido(fecha="2030-03-21", local="Audax Italiano", visita="Ñublense", jornada=3),
    ], ignore_index=True)


def test_partidos_disponibles_una_fila_por_partido(ma):
    p = ma.partidos_disponibles(_tres_partidos())
    assert len(p) == 3
    assert "etiqueta" in p.columns


def test_partidos_disponibles_ordenados_por_fecha_con_etiqueta_dd_mm(ma):
    p = ma.partidos_disponibles(_tres_partidos())
    assert list(p["etiqueta"]) == [
        "14-03 · Universidad de Chile vs Colo-Colo",
        "15-03 · Colo-Colo vs Unión La Calera",
        "21-03 · Audax Italiano vs Ñublense",
    ]


def test_partidos_disponibles_sin_pronosticos_vacio(ma):
    p = ma.partidos_disponibles(_tres_partidos().iloc[0:0])
    assert len(p) == 0


# ---------------------------------------------------------------- resumen_lambdas (S17)

def test_resumen_lambdas_por_objetivo_local_y_visita(ma):
    r = ma.resumen_lambdas(_pron_partido())
    assert r["goles"]["local"] == pytest.approx(1.8)
    assert r["goles"]["visita"] == pytest.approx(1.1)
    assert r["tarjetas"]["local"] == pytest.approx(2.4)
    assert r["tarjetas"]["visita"] == pytest.approx(2.9)
    assert r["corners"]["local"] == pytest.approx(4.7)
    assert r["corners"]["visita"] == pytest.approx(4.2)


def test_resumen_lambdas_tiene_los_tres_objetivos(ma):
    r = ma.resumen_lambdas(_pron_partido())
    assert set(r) == {"goles", "tarjetas", "corners"}
    for obj in r.values():
        assert set(obj) == {"local", "visita"}
        assert all(v >= 0 for v in obj.values())


def test_resumen_lambdas_no_depende_del_orden_de_las_filas(ma):
    pron = _pron_partido().sample(frac=1.0, random_state=3)
    r = ma.resumen_lambdas(pron)
    assert r["goles"]["local"] == pytest.approx(1.8)
    assert r["corners"]["visita"] == pytest.approx(4.2)


def test_resumen_lambdas_con_numeros_nulos_no_revienta(ma):
    pron = _pron_partido()
    pron["lambda_visita"] = np.nan
    r = ma.resumen_lambdas(pron)
    assert np.isnan(r["goles"]["visita"])
    assert r["goles"]["local"] == pytest.approx(1.8)


# ---------------------------------------------------------------- cuotas por mercado (previa: sitio y laboratorio)
def _cuotas_partido():
    base = {"fecha": "2026-12-05", "local": "A", "visita": "B", "obtenido": "2026-12-02T10:00:00+00:00"}
    return pd.DataFrame([
        {**base, "mercado": "goles_mas_2.5", "casa": "bet365", "cuota": 1.95, "prob_sin_margen": 0.50,
         "actualizado": "2026-12-02T12:00:00+00:00"},
        {**base, "mercado": "goles_mas_2.5", "casa": "pinnacle", "cuota": 1.85, "prob_sin_margen": 0.52,
         "actualizado": "2026-12-02T12:00:00+00:00"},
        {**base, "mercado": "corners_mas_9.5", "casa": "bet365", "cuota": 1.70, "prob_sin_margen": None,
         "actualizado": "2026-12-02T12:00:00+00:00"},
    ])


def test_cuotas_por_mercado_una_por_mercado_con_nombre_de_casa(ma):
    cm = ma.cuotas_por_mercado(_cuotas_partido())
    assert cm["goles_mas_2.5"] == {"cuota": 1.85, "casa": "Pinnacle", "prob_mercado": 0.52}
    assert cm["corners_mas_9.5"] == {"cuota": 1.70, "casa": "Bet365", "prob_mercado": None}
    assert ma.cuotas_por_mercado(pd.DataFrame()) == {}


def test_mercados_con_cuotas_agrega_columnas_y_diferencia(ma):
    m = pd.DataFrame({"mercado": ["goles_mas_2.5", "corners_mas_9.5", "ambos_marcan"], "prob": [0.60, 0.40, 0.5]})
    t = ma.mercados_con_cuotas(m, _cuotas_partido())
    assert list(t["casa_cuota"][:2]) == ["Pinnacle", "Bet365"] and pd.isna(t.loc[2, "casa_cuota"])
    assert t.loc[0, "diferencia_pp"] == pytest.approx(8.0)
    assert np.isnan(t.loc[1, "prob_mercado"]) and np.isnan(t.loc[1, "diferencia_pp"])
    assert np.isnan(t.loc[2, "cuota_mercado"])
    assert "cuota_mercado" not in m  # no toca la entrada
    vacio = ma.mercados_con_cuotas(m, pd.DataFrame())
    assert vacio["cuota_mercado"].isna().all()
