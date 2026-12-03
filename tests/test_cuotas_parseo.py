"""Funciones puras de cuotas/parseo.py con respuestas sintéticas de OddsPapi (sin red)."""
import datetime as dt

import pandas as pd
import pytest

import equipos
from cuotas import parseo
from _oddspapi_datos import CATALOGO, FIXTURES, TORNEOS, odds_lista, odds_objeto


@pytest.fixture
def resolucion():
    return parseo.resolver_mercados(CATALOGO)


@pytest.fixture
def eq():
    return equipos.cargar_equivalencias("csv")


def test_los_24_mercados_coinciden_con_los_de_la_app():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
    import modelo_app
    assert parseo.MERCADOS == modelo_app.MERCADOS
    assert len(parseo.tabla_mapeo()) == 24


def test_especificacion_de_cada_tipo():
    assert parseo.especificacion("goles_mas_2.5") == {"tipos": ("totals",), "linea": 2.5, "lado": "over"}
    assert parseo.especificacion("corners_visita_mas_4.5")["tipos"] == ("teamtotals-corners-team2",)
    assert parseo.especificacion("tarjetas_local_mas_1.5")["tipos"] == ("teamtotals-bookings-team1",)
    assert parseo.especificacion("tarjetas_mas_4.5")["tipos"] == ("totals-bookings",)
    assert parseo.especificacion("goles_visita_mas_0.5")["tipos"] == ("teamtotals-team2",)
    assert parseo.especificacion("ambos_marcan")["lado"] == "yes"


def test_resolver_mercados_mapea_por_tipo_linea_y_resultado(resolucion):
    por_mercado = {v["mercado"]: (k, v) for k, v in resolucion.items()}
    assert set(por_mercado) == {"goles_mas_1.5", "goles_mas_2.5", "goles_mas_3.5", "ambos_marcan",
                                "corners_mas_9.5", "corners_local_mas_4.5", "tarjetas_mas_4.5"}
    assert por_mercado["goles_mas_2.5"][0] == "1011"
    assert por_mercado["goles_mas_2.5"][1]["lados"] == {"1011": "over", "1012": "under"}
    assert por_mercado["ambos_marcan"][1]["lados"] == {"104": "yes", "105": "no"}
    assert por_mercado["ambos_marcan"][1]["linea"] is None


def test_resolver_mercados_ignora_otro_periodo_deporte_y_sin_mapeo(resolucion):
    assert "3000" not in resolucion and "4000" not in resolucion       # 1.ª mitad / básquetbol
    assert "101" not in resolucion and "106" not in resolucion          # 1x2 y over/under 0.5 no son nuestros
    sin_resultado = [dict(CATALOGO[2], outcomes=[{"outcomeId": 1, "outcomeName": "Mas"}])]
    assert parseo.resolver_mercados(sin_resultado) == {}


def test_mercados_sin_catalogo_quedan_sin_id(resolucion):
    faltan = set(parseo.MERCADOS) - {v["mercado"] for v in resolucion.values()}
    assert "corners_visita_mas_4.5" in faltan and "tarjetas_local_mas_1.5" in faltan
    assert parseo.resolver_mercados([]) == {} and parseo.resolver_mercados(None) == {}


def test_btts_como_totals_con_handicap_0_y_si_no():
    cat = [{"marketId": 104, "sportId": 10, "handicap": 0, "period": "fulltime", "marketType": "totals",
            "outcomes": [{"outcomeId": 104, "outcomeName": "Yes"}, {"outcomeId": 105, "outcomeName": "No"}]}]
    assert parseo.resolver_mercados(cat)["104"]["mercado"] == "ambos_marcan"


def test_elegir_torneo_chile():
    t = parseo.elegir_torneo_chile(TORNEOS)
    assert t["id"] == 85 and t["categoria"] == "Chile"       # no Primera B, no Argentina
    assert parseo.elegir_torneo_chile([TORNEOS[0]]) is None


def test_parsear_partidos_pasa_a_fecha_de_chile():
    p = parseo.parsear_partidos(FIXTURES)
    assert list(p["fixtureId"]) == ["id1", "id2", "id3"]
    # 23:30 UTC del 14 de marzo de 2030 en Santiago (UTC-3, verano) = 20:30 del 14
    assert p.loc[0, "fecha_chile"] == dt.date(2030, 3, 14)
    assert p.loc[0, "local_api"] == "Universidad de Chile"
    otro_dia = parseo.parsear_partidos([dict(FIXTURES[0], startTime="2030-07-01T02:00:00Z")])
    assert otro_dia.loc[0, "fecha_chile"] == dt.date(2030, 6, 30)   # 02:00 UTC = 22:00 del día anterior (invierno)
    assert len(parseo.parsear_partidos({"data": FIXTURES})) == 3
    assert len(parseo.parsear_partidos(None)) == 0


@pytest.mark.parametrize("forma", ["lista", "objeto", "partido_suelto"])
def test_parsear_cuotas_acepta_lista_u_objeto(resolucion, forma):
    resp = {"lista": odds_lista(), "objeto": odds_objeto(), "partido_suelto": odds_lista()[0]}[forma]
    c = parseo.parsear_cuotas(resp, resolucion)
    d = c[c["fixtureId"] == "id1"].set_index("mercado")
    assert set(d.index) == {"goles_mas_2.5", "goles_mas_3.5", "ambos_marcan", "corners_mas_9.5",
                            "corners_local_mas_4.5", "tarjetas_mas_4.5"}
    assert d.loc["goles_mas_2.5", "cuota"] == 1.80 and d.loc["goles_mas_2.5", "linea"] == 2.5
    assert d.loc["goles_mas_2.5", "casa"] == "pinnacle"
    assert d.loc["goles_mas_2.5", "prob_implicita"] == pytest.approx(1 / 1.8)
    assert d.loc["ambos_marcan", "cuota"] == 1.90 and pd.isna(d.loc["ambos_marcan", "linea"])


def test_prob_sin_margen_normaliza_con_el_resultado_contrario(resolucion):
    c = parseo.parsear_cuotas(odds_lista(), resolucion).set_index(["fixtureId", "mercado"])
    inv_o, inv_u = 1 / 1.80, 1 / 2.10
    assert c.loc[("id1", "goles_mas_2.5"), "prob_sin_margen"] == pytest.approx(inv_o / (inv_o + inv_u))
    assert c.loc[("id1", "ambos_marcan"), "prob_sin_margen"] == pytest.approx((1 / 1.9) / (1 / 1.9 + 1 / 1.95))


def test_parsear_cuotas_descarta_inactivas_cuota_invalida_y_no_resueltas(resolucion):
    o = odds_lista()
    mk = o[1]["bookmakerOdds"]["pinnacle"]["markets"]["1011"]
    mk["outcomes"]["1011"]["players"]["0"]["price"] = 1.0           # cuota <= 1: se descarta
    mk["outcomes"]["1012"]["players"]["0"]["active"] = False        # contrario inactivo: sin prob. sin margen
    o[2]["bookmakerOdds"]["pinnacle"]["markets"]["1011"]["marketActive"] = False
    c = parseo.parsear_cuotas(o, resolucion)
    assert set(c["fixtureId"]) == {"id1"}


def test_sin_resultado_contrario_la_prob_sin_margen_queda_vacia(resolucion):
    o = odds_lista()
    del o[1]["bookmakerOdds"]["pinnacle"]["markets"]["1011"]["outcomes"]["1012"]
    c = parseo.parsear_cuotas(o, resolucion)
    fila = c[c["fixtureId"] == "id2"].iloc[0]
    assert fila["cuota"] == 2.50 and pd.isna(fila["prob_sin_margen"])


def test_obtenido_usa_changedat_o_ahora(resolucion):
    ahora = "2030-03-13T00:00:00Z"
    o = odds_lista()
    del o[1]["bookmakerOdds"]["pinnacle"]["markets"]["1011"]["outcomes"]["1011"]["players"]["0"]["changedAt"]
    c = parseo.parsear_cuotas(o, resolucion, ahora=ahora).set_index(["fixtureId", "mercado"])
    assert c.loc[("id1", "goles_mas_2.5"), "obtenido"] == pd.Timestamp("2030-03-12T10:00:00Z")
    assert c.loc[("id2", "goles_mas_2.5"), "obtenido"] == pd.Timestamp(ahora)


def _nuestros(*partidos):
    return pd.DataFrame(partidos, columns=["fecha", "local", "visita", "temporada"])


def test_union_homologa_nombres_y_usa_nuestra_fecha(resolucion, eq):
    cuotas = parseo.parsear_cuotas(odds_lista(), resolucion)
    nuestros = _nuestros(("2030-03-14", "U. de Chile", "Colo-Colo", 2030),
                         ("2030-03-18", "Audax Italiano", "Ñublense", 2030))
    filas, sin_eq, sin_partido = parseo.unir_partidos(cuotas, parseo.parsear_partidos(FIXTURES), eq, nuestros)
    assert set(zip(filas["local"], filas["visita"])) == {("U. de Chile", "Colo-Colo"), ("Audax Italiano", "Ñublense")}
    assert sin_eq == ["Equipo Desconocido FC"] and sin_partido == []
    f = filas[(filas["local"] == "U. de Chile") & (filas["mercado"] == "goles_mas_2.5")].iloc[0]
    assert f["fecha"] == dt.date(2030, 3, 14) and f["cuota"] == 1.80 and f["temporada"] == 2030
    assert list(filas.columns)[:10] == parseo.COLUMNAS_SALIDA


@pytest.mark.parametrize("fecha_nuestra,calza", [("2030-03-13", True), ("2030-03-15", True),
                                                 ("2030-03-16", False), ("2030-03-12", False)])
def test_union_tolera_un_dia_de_diferencia(resolucion, eq, fecha_nuestra, calza):
    cuotas = parseo.parsear_cuotas(odds_lista(), resolucion)
    cuotas = cuotas[cuotas["fixtureId"] == "id1"]
    nuestros = _nuestros((fecha_nuestra, "U. de Chile", "Colo-Colo", 2030))
    filas, _, sin_partido = parseo.unir_partidos(cuotas, parseo.parsear_partidos(FIXTURES), eq, nuestros)
    assert (len(filas) > 0) is calza
    if calza:
        assert filas["fecha"].iloc[0] == dt.date.fromisoformat(fecha_nuestra)  # la fecha es la nuestra
    else:
        assert len(sin_partido) == 1


def test_union_elige_la_fecha_mas_cercana(resolucion, eq):
    cuotas = parseo.parsear_cuotas(odds_lista(), resolucion)
    cuotas = cuotas[cuotas["fixtureId"] == "id1"]
    nuestros = _nuestros(("2030-03-13", "U. de Chile", "Colo-Colo", 2030),
                         ("2030-03-14", "U. de Chile", "Colo-Colo", 2030))
    filas, _, _ = parseo.unir_partidos(cuotas, parseo.parsear_partidos(FIXTURES), eq, nuestros)
    assert set(filas["fecha"]) == {dt.date(2030, 3, 14)}


def test_union_sin_nuestros_usa_los_partidos_de_oddspapi(resolucion, eq):
    cuotas = parseo.parsear_cuotas(odds_lista(), resolucion)
    filas, sin_eq, _ = parseo.unir_partidos(cuotas, parseo.parsear_partidos(FIXTURES), eq, None)
    assert set(filas["local"]) == {"U. de Chile", "Audax Italiano"} and sin_eq == ["Equipo Desconocido FC"]
    assert "temporada" not in filas.columns


def test_union_vacia(eq):
    filas, sin_eq, sin_partido = parseo.unir_partidos(
        parseo.parsear_cuotas([], {}), parseo.parsear_partidos([]), eq, None)
    assert len(filas) == 0 and sin_eq == [] and sin_partido == []
