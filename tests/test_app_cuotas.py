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


def _dos_casas():
    """Pinnacle y bet365 para goles; bet365 también tiene un mercado de córners que Pinnacle no ofrece."""
    c = _cuotas(("pinnacle", "bet365"))
    corners = {"liga": "CHI", "temporada": 2030, "fecha": "2030-03-14", "local": "Universidad de Chile",
               "visita": "Colo-Colo", "mercado": "corners_mas_9.5", "casa": "bet365", "cuota": 1.75,
               "linea": 9.5, "prob_implicita": 1 / 1.75, "prob_sin_margen": 0.55,
               "obtenido": "2030-03-12T10:00:00+00:00", "actualizado": "2030-03-12T11:00:00+00:00"}
    return pd.concat([c, pd.DataFrame([corners])], ignore_index=True)


def test_pronosticos_dos_casas_muestra_una_cuota_por_mercado_con_su_casa(fake_db):
    fake_db.tablas["cuotas_ml"] = _dos_casas()
    at = _app(PAG_PRON)
    assert not at.exception and not at.warning
    df = _df_de(at, 24)
    assert len(df) == 24 and df["Mercado"].is_unique
    f = df[df["Mercado"] == ETIQ_2_5].iloc[0]
    assert f["Cuota de mercado"] == pytest.approx(1.80) and f["Casa de la cuota"] == "Pinnacle"
    assert df[df["Mercado"] == "Ambos marcan"].iloc[0]["Casa de la cuota"] == "Pinnacle"
    assert df[df["Mercado"] == "Más de 1,5 goles"].iloc[0]["Casa de la cuota"] == "—"
    assert any("Cuotas de referencia de Bet365, Pinnacle" in t for t in _textos(at))


def test_tabla_con_cuotas_prefiere_pinnacle_y_usa_bet365_si_no_hay_pinnacle():
    import modelo_app as ma
    sel = _pronosticos()
    sel = sel[sel["local"] == "Universidad de Chile"]
    tabla = ma.tabla_mercados(sel, _validacion())
    mejor = ma.tabla_con_cuotas(tabla, sel, _dos_casas())
    f = mejor[mejor["mercado"] == ETIQ_2_5].iloc[0]
    assert f["cuota_mercado"] == pytest.approx(1.80) and f["casa"] == "pinnacle"   # aunque bet365 paga 1.90
    c = mejor[mejor["mercado"] == ma.etiqueta_mercado("corners_mas_9.5")].iloc[0]
    assert c["cuota_mercado"] == pytest.approx(1.75) and c["casa"] == "bet365"
    assert len(mejor) == len(tabla) == 24
    elegida = ma.tabla_con_cuotas(tabla, sel, _dos_casas(), casa="pinnacle")
    assert elegida[elegida["mercado"] == ETIQ_2_5].iloc[0]["cuota_mercado"] == pytest.approx(1.80)
    assert pd.isna(elegida[elegida["mercado"] == ma.etiqueta_mercado("corners_mas_9.5")].iloc[0]["casa"])
    assert ma.tabla_con_cuotas(tabla, sel, pd.DataFrame())["cuota_mercado"].isna().all()


def test_una_sola_cuota_por_mercado_aunque_haya_fotos_repetidas():
    import modelo_app as ma
    c = _dos_casas()
    viejo = c[(c["casa"] == "pinnacle") & (c["mercado"] == "goles_mas_2.5")].copy()
    viejo["cuota"] = 1.60
    viejo["actualizado"] = "2030-03-11T08:00:00+00:00"
    nuevo = c[(c["casa"] == "pinnacle") & (c["mercado"] == "goles_mas_2.5")].copy()
    nuevo["cuota"] = 1.85
    nuevo["actualizado"] = "2030-03-12T13:00:00+00:00"
    junto = pd.concat([c, viejo, nuevo], ignore_index=True)
    elegidas = ma.elegir_cuotas(junto)
    assert elegidas["mercado"].is_unique
    f = elegidas[elegidas["mercado"] == "goles_mas_2.5"].iloc[0]
    assert f["casa"] == "pinnacle" and f["cuota"] == pytest.approx(1.85)
    assert ma.elegir_cuotas(junto).equals(ma.elegir_cuotas(junto.sample(frac=1, random_state=0)))


def test_texto_cuotas_nombra_solo_las_casas_que_se_muestran():
    import modelo_app as ma
    assert "Bet365, Pinnacle" in ma.texto_cuotas(_dos_casas())
    assert ma.texto_cuotas(_cuotas(("pinnacle", "bet365"))).startswith("Cuotas de referencia de Pinnacle,")
    solo_pinnacle = _cuotas(("pinnacle", "bet365"))
    solo_pinnacle = solo_pinnacle[solo_pinnacle["casa"] == "pinnacle"]
    assert "Bet365" not in ma.texto_cuotas(solo_pinnacle)


def test_diferencia_vacia_si_la_casa_no_permite_quitar_el_margen():
    import modelo_app as ma
    sel = _pronosticos()
    sel = sel[sel["local"] == "Universidad de Chile"]
    c = _cuotas()
    c["prob_sin_margen"] = None
    t = ma.tabla_con_cuotas(ma.tabla_mercados(sel, _validacion()), sel, c)
    f = t[t["mercado"] == ETIQ_2_5].iloc[0]
    assert f["cuota_mercado"] == pytest.approx(1.80) and pd.isna(f["diferencia_pp"])
