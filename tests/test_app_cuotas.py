"""Cuotas de referencia (OddsPapi, migración 007) en la página Pronósticos y en ``modelo_app``.

Reutiliza los datos sintéticos y el ``db_supabase`` falso de ``test_app_modelo_paginas.py``.
"""
import pandas as pd
import pytest

from test_app_modelo_paginas import (ETIQ_2_5, PAG_PRON, _app, _contiene, _df_de, _pronosticos,  # noqa: F401
                                     _textos, _validacion, fake_db)


def _cuotas(casas=("pinnacle",)):
    filas = []
    for casa, extra in zip(casas, (0.0, 0.10, 0.2)):
        for slug, cuota, sin_margen in (("goles_mas_2.5", 1.80 + extra, 0.5400),
                                        ("ambos_marcan", 1.90 + extra, 0.5000)):
            filas.append({"liga": "CHI", "temporada": 2030, "fecha": "2030-03-14",
                          "local": "Universidad de Chile", "visita": "Colo-Colo", "mercado": slug,
                          "casa": casa, "cuota": cuota, "linea": None if slug == "ambos_marcan" else 2.5,
                          "prob_implicita": 1 / cuota, "prob_sin_margen": sin_margen,
                          "obtenido": "2030-03-12T10:00:00+00:00", "actualizado": "2030-03-12T12:00:00+00:00"})
    return pd.DataFrame(filas)


def test_pronosticos_sin_cuotas_es_igual_que_antes(fake_db):
    at = _app(PAG_PRON)
    assert not at.exception and not at.warning
    df = _df_de(at, 24)
    assert "Cuota de mercado" not in df.columns
    assert not _contiene(at, "OddsPapi")


def test_pronosticos_con_cuotas_agrega_columnas_y_pie(fake_db):
    fake_db.tablas["cuotas_ml"] = _cuotas()
    at = _app(PAG_PRON)
    assert not at.exception and not at.warning
    df = _df_de(at, 24)
    assert {"Cuota de mercado", "Prob. mercado sin margen (%)", "Diferencia (pp)"} <= set(df.columns)
    f = df[df["Mercado"] == ETIQ_2_5].iloc[0]
    assert f["Cuota de mercado"] == pytest.approx(1.80)
    assert f["Prob. mercado sin margen (%)"] == pytest.approx(54.0)
    assert f["Diferencia (pp)"] == pytest.approx(50.0 - 54.0)       # modelo 50 % menos mercado 54 %
    assert pd.isna(df[df["Mercado"] == "Más de 1,5 goles"].iloc[0]["Cuota de mercado"])
    assert any("Cuotas de referencia de Pinnacle, vía OddsPapi, actualizadas 12-03-2030 09:00" in t
               and "no son una recomendación" in t for t in _textos(at))


def test_pronosticos_cuotas_de_otro_partido_no_se_muestran(fake_db):
    c = _cuotas()
    c["local"] = "Audax Italiano"
    fake_db.tablas["cuotas_ml"] = c
    at = _app(PAG_PRON)
    assert not at.exception
    assert "Cuota de mercado" not in _df_de(at, 24).columns


def test_pronosticos_tabla_de_cuotas_ausente_no_da_error(fake_db):
    def leer(tabla, orden=None, **filtros):
        if tabla == "cuotas_ml":
            raise RuntimeError('relation "public.cuotas_ml" does not exist')
        return fake_db.tablas[tabla].copy()
    fake_db.leer = leer
    at = _app(PAG_PRON)
    assert not at.exception and not at.warning and not at.error
    assert len(_df_de(at, 24)) == 24


def test_pronosticos_otro_error_de_cuotas_avisa_y_sigue(fake_db):
    def leer(tabla, orden=None, **filtros):
        if tabla == "cuotas_ml":
            raise RuntimeError("permission denied")
        return fake_db.tablas[tabla].copy()
    fake_db.leer = leer
    at = _app(PAG_PRON)
    assert not at.exception
    assert _contiene(at, "No se pudieron leer las cuotas de referencia")
    assert len(_df_de(at, 24)) == 24


def test_tabla_con_cuotas_elige_la_mejor_casa_o_la_pedida():
    import modelo_app as ma
    sel = _pronosticos()
    sel = sel[sel["local"] == "Universidad de Chile"]
    tabla = ma.tabla_mercados(sel, _validacion())
    cuotas = _cuotas(("pinnacle", "bet365"))
    mejor = ma.tabla_con_cuotas(tabla, sel, cuotas)
    f = mejor[mejor["mercado"] == ETIQ_2_5].iloc[0]
    assert f["cuota_mercado"] == pytest.approx(1.90) and f["casa"] == "bet365"
    elegida = ma.tabla_con_cuotas(tabla, sel, cuotas, casa="pinnacle")
    assert elegida[elegida["mercado"] == ETIQ_2_5].iloc[0]["cuota_mercado"] == pytest.approx(1.80)
    assert len(mejor) == len(tabla) == 24
    assert ma.tabla_con_cuotas(tabla, sel, pd.DataFrame())["cuota_mercado"].isna().all()
    assert "Bet365, Pinnacle" in ma.texto_cuotas(cuotas)


def test_diferencia_vacia_si_la_casa_no_permite_quitar_el_margen():
    import modelo_app as ma
    sel = _pronosticos()
    sel = sel[sel["local"] == "Universidad de Chile"]
    c = _cuotas()
    c["prob_sin_margen"] = None
    t = ma.tabla_con_cuotas(ma.tabla_mercados(sel, _validacion()), sel, c)
    f = t[t["mercado"] == ETIQ_2_5].iloc[0]
    assert f["cuota_mercado"] == pytest.approx(1.80) and pd.isna(f["diferencia_pp"])
