"""E7 / S28 de odd/tasks/app-estadisticas.md: cálculos de la previa de un partido (``app/previa_stats.py``).

Liga de juguete hecha a mano (Alfa, Beta, Gama y Delta): 2019 y 2025 con pocos partidos y 2026 con 10
partidos jugados (más uno ADJ), córners, tarjetas, goles con minuto y árbitros. El partido de la previa
es Alfa–Beta de la jornada 6 (14-03-2026, 18:00), sin árbitro; Gama–Delta (20:30) lo dirige Pérez.
Los números esperados están calculados a mano en los comentarios.
"""
import sys
from pathlib import Path

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parent.parent
for ruta in (RAIZ / "app", RAIZ):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))

import equipos_stats as eqs  # noqa: E402
import estadisticas as est  # noqa: E402
import previa_stats as ps  # noqa: E402

A, B, C, D = "Alfa", "Beta", "Gama", "Delta"
HOY = pd.Timestamp("2026-03-10")

# (n, temporada, fecha, local, visita, goles_local, goles_visita, jornada, árbitro, fin)
PARTIDOS = [
    (0, 2019, "2019-05-01", A, B, 5, 5, None, None, "F"),   # antes de 2020: fuera del cara a cara
    (1, 2025, "2025-03-01", A, B, 2, 1, None, None, "F"),
    (2, 2025, "2025-08-01", B, A, 0, 0, None, None, "F"),
    (3, 2025, "2025-04-01", C, "Zeta", 1, 1, None, None, "F"),  # Delta no jugó 2025
    (4, 2026, "2026-02-01", A, C, 3, 1, 1, "Pérez", "F"),
    (5, 2026, "2026-02-01", B, D, 1, 0, 1, "Pérez", "F"),
    (6, 2026, "2026-02-08", D, A, 2, 2, 2, "Pérez", "F"),
    (7, 2026, "2026-02-08", C, B, 0, 2, 2, "Pérez", "F"),
    (8, 2026, "2026-02-15", A, B, 1, 0, 3, "Pérez", "F"),
    (9, 2026, "2026-02-15", C, D, 4, 0, 3, "Silva", "F"),
    (10, 2026, "2026-02-22", C, A, 0, 1, 4, "Silva", "F"),
    (11, 2026, "2026-02-22", D, B, 1, 3, 4, "Silva", "F"),
    (12, 2026, "2026-03-01", A, D, 0, 0, 5, "Silva", "F"),
    (13, 2026, "2026-03-01", B, C, 2, 2, 5, "Silva", "F"),
    (14, 2026, "2026-03-05", A, C, 3, 0, 5, "Silva", "ADJ"),  # adjudicado: se excluye
]
# córners (local, visita) y tarjetas (local, visita) de los partidos 2026 jugados
CORNERS = {4: (6, 2), 5: (5, 4), 6: (3, 5), 7: (4, 6), 8: (4, 7), 9: (5, 5), 10: (2, 3), 11: (4, 5),
           12: (6, 4), 13: (3, 6)}
TARJETAS = {4: (2, 1), 5: (1, 3), 6: (2, 1), 7: (2, 2), 8: (3, 2), 9: (1, 1), 10: (2, 2), 11: (1, 1),
            12: (1, 2), 13: (3, 3)}
# goles con minuto: (equipo que suma, minuto, extra)
GOLES = {4: [(A, 10, 0), (A, 50, 0), (A, 80, 0), (C, 60, 0)], 5: [(B, 5, 0)],
         6: [(D, 15, 0), (D, 70, 0), (A, 20, 0), (A, 85, 0)], 7: [(B, 33, 0), (B, 88, 0)], 8: [(A, 77, 0)],
         9: [(C, 1, 0), (C, 2, 0), (C, 3, 0), (C, 4, 0)], 10: [(A, 90, 2)],
         11: [(D, 30, 0), (B, 46, 0), (B, 47, 0), (B, 48, 0)], 12: [], 13: [(B, 61, 0), (B, 62, 0), (C, 44, 0),
                                                                          (C, 45, 1)]}
SLUGS = [
    "goles_mas_1.5", "goles_mas_2.5", "goles_mas_3.5", "ambos_marcan",
    "goles_local_mas_0.5", "goles_local_mas_1.5", "goles_visita_mas_0.5", "goles_visita_mas_1.5",
    "tarjetas_mas_3.5", "tarjetas_mas_4.5", "tarjetas_mas_5.5",
    "tarjetas_local_mas_1.5", "tarjetas_local_mas_2.5", "tarjetas_visita_mas_1.5", "tarjetas_visita_mas_2.5",
    "corners_mas_8.5", "corners_mas_9.5", "corners_mas_10.5",
    "corners_local_mas_3.5", "corners_local_mas_4.5", "corners_local_mas_5.5",
    "corners_visita_mas_3.5", "corners_visita_mas_4.5", "corners_visita_mas_5.5",
]
PROBS = {"goles_mas_2.5": 0.52, "ambos_marcan": 0.48, "corners_local_mas_4.5": 0.40,
         "corners_visita_mas_4.5": 0.70, "tarjetas_mas_4.5": 0.50, "goles_mas_1.5": 0.81}
CONFIABLES = {"corners_local_mas_4.5", "corners_visita_mas_4.5"}


def tablas(fecha_proxima: str = "2026-03-14") -> dict:
    """Tablas como las de Supabase. ``fecha_proxima``: día de la jornada 6 (las pruebas AppTest usan 2030)."""
    partidos, calendario, stats, eventos = [], [], [], []
    for n, temp, fecha, loc, vis, gl, gv, jor, arb, fin in PARTIDOS:
        partidos.append({"temporada": temp, "fecha": fecha, "local": loc, "visita": vis, "goles_local": gl,
                         "goles_visita": gv, "neutral": 0, "fin_partido": fin})
        calendario.append({"temporada": temp, "wk": None if jor is None else str(jor), "fecha": fecha,
                           "hora": "18:00", "local": loc, "visita": vis, "marcador": f"{gl}–{gv}",
                           "estadio": f"Estadio {loc}", "arbitro": arb})
        if n in CORNERS:
            for equipo, cond, cor, tar in ((loc, "local", CORNERS[n][0], TARJETAS[n][0]),
                                           (vis, "visita", CORNERS[n][1], TARJETAS[n][1])):
                stats.append({"temporada": temp, "fecha": fecha, "match_id": str(n), "local": loc,
                              "visita": vis, "equipo": equipo, "condicion": cond, "posesion": 50,
                              "faltas": 10, "corners": cor, "tiros": 10, "tiros_al_arco": 4})
                for k in range(tar):
                    eventos.append({"temporada": temp, "fecha": fecha, "match_id": str(n), "local": loc,
                                    "visita": vis, "equipo": equipo, "jugador": "J",
                                    "tipo": "roja" if (n == 8 and k == 0 and equipo == A) else "amarilla",
                                    "minuto": 30 + k, "minuto_extra": 0})
            for equipo, minuto, extra in GOLES[n]:
                eventos.append({"temporada": temp, "fecha": fecha, "match_id": str(n), "local": loc,
                                "visita": vis, "equipo": equipo, "jugador": "J", "tipo": "gol",
                                "minuto": minuto, "minuto_extra": extra})
    proxima = pd.Timestamp(fecha_proxima)
    calendario += [
        # partidos por jugar: el de las 20:30 va primero en la tabla para probar el orden
        {"temporada": 2026, "wk": "6", "fecha": proxima.strftime("%Y-%m-%d"), "hora": "20:30", "local": C,
         "visita": D, "marcador": None, "estadio": "Estadio Gama", "arbitro": "Pérez"},
        {"temporada": 2026, "wk": "6", "fecha": proxima.strftime("%Y-%m-%d"), "hora": "18:00", "local": A,
         "visita": B, "marcador": None, "estadio": "Estadio Alfa", "arbitro": None},
        {"temporada": 2026, "wk": "7", "fecha": (proxima + pd.Timedelta(days=7)).strftime("%Y-%m-%d"),
         "hora": "18:00", "local": B, "visita": A, "marcador": None, "estadio": "Estadio Beta", "arbitro": None},
        # pendiente en el pasado (suspendido): no es «por jugar desde hoy»
        {"temporada": 2026, "wk": "4", "fecha": "2026-02-20", "hora": "18:00", "local": B, "visita": C,
         "marcador": "", "estadio": "Estadio Beta", "arbitro": None},
    ]
    pron = []
    for slug in SLUGS:
        obj = "goles" if slug == "ambos_marcan" else slug.split("_")[0]
        pron.append({"generado": "2026-03-10T03:00:00+00:00", "version_modelo": "v1-poisson", "liga": "CHI",
                     "temporada": 2026, "fecha": proxima.strftime("%Y-%m-%d"), "jornada": 6, "local": A,
                     "visita": B, "mercado": slug, "prob": PROBS.get(slug, 0.5),
                     "lambda_local": {"goles": 1.3, "tarjetas": 2.0, "corners": 4.2}[obj],
                     "lambda_visita": {"goles": 1.1, "tarjetas": 2.1, "corners": 5.6}[obj], "modelo": "poisson"})
    val = []
    for slug in SLUGS:
        if slug in CONFIABLES:
            vl = vc = "mejora significativa"
        elif slug == "goles_mas_2.5":  # supera a una sola referencia: no es confiable
            vl, vc = "mejora significativa", "sin diferencia significativa"
        else:
            vl = vc = "sin diferencia significativa"
        val.append({"generado": "2026-03-01T00:00:00+00:00", "mercado": slug, "objetivo": slug.split("_")[0],
                    "n": 400, "modelo_elegido": "poisson", "ll_liga": 0.6, "ll_liga_condicion": 0.6,
                    "ll_poisson": 0.59, "ll_gbm": 0.6, "delta_liga": 0.01, "ci_bajo_liga": 0.0,
                    "ci_alto_liga": 0.02, "veredicto_liga": vl, "delta_liga_condicion": 0.01,
                    "ci_bajo_liga_condicion": 0.0, "ci_alto_liga_condicion": 0.02,
                    "veredicto_liga_condicion": vc, "periodo": "2025-02-15 a 2026-03-01"})
    return {"partidos": pd.DataFrame(partidos), "fbref_calendario": pd.DataFrame(calendario),
            "eventos_partido": pd.DataFrame(eventos), "estadisticas_equipo_partido": pd.DataFrame(stats),
            "pronosticos_ml": pd.DataFrame(pron), "validacion_ml": pd.DataFrame(val)}


# ---------------------------------------------------------------- armado como lo hace la app (datos.py)
def _calendario(t):
    cal = t["fbref_calendario"].copy()
    cal["fecha"] = pd.to_datetime(cal["fecha"])
    return cal


def _partidos(t):
    p = t["partidos"].copy()
    p["fecha"] = pd.to_datetime(p["fecha"])
    return est.preparar(p, t["fbref_calendario"][["temporada", "local", "visita", "wk"]])


def _equipos(t):
    s, e, p = (t[k].copy() for k in ("estadisticas_equipo_partido", "eventos_partido", "partidos"))
    for df in (s, e, p):
        df["fecha"] = pd.to_datetime(df["fecha"])
    return eqs.preparar_equipos(s, e, p, t["fbref_calendario"][["temporada", "local", "visita", "wk",
                                                                  "arbitro"]])


def _pron(t):
    p = t["pronosticos_ml"].copy()
    p["fecha"] = pd.to_datetime(p["fecha"])
    return p


@pytest.fixture
def t():
    return tablas()


@pytest.fixture
def fila(t):
    sel = ps.proxima_jornada(_calendario(t), HOY)
    return sel.iloc[0]


@pytest.fixture
def informe(t, fila):
    return ps.informe(fila, _partidos(t), _equipos(t), t["eventos_partido"], _pron(t), t["validacion_ml"])


@pytest.fixture
def informe_sin_pron(t, fila):
    return ps.informe(fila, _partidos(t), _equipos(t), t["eventos_partido"], _pron(t).iloc[0:0],
                      t["validacion_ml"])


# ================================================================ selector
def test_selector_partidos_por_jugar_de_la_proxima_jornada_por_fecha_y_hora(t):
    sel = ps.proxima_jornada(_calendario(t), HOY)
    assert list(zip(sel["local"], sel["visita"])) == [(A, B), (C, D)]  # 18:00 antes que 20:30; sin la jornada 7
    assert list(sel["jornada"]) == [6, 6]
    assert list(sel["etiqueta"]) == ["Alfa – Beta · sáb 14-03 · 18:00", "Gama – Delta · sáb 14-03 · 20:30"]


def test_selector_excluye_jugados_y_pendientes_del_pasado(t):
    sel = ps.proxima_jornada(_calendario(t), HOY)
    assert not ((sel["local"] == B) & (sel["visita"] == C)).any()
    assert sel["fecha"].min() >= HOY


def test_selector_sin_partidos_por_jugar_queda_vacio_y_mensaje(t):
    sel = ps.proxima_jornada(_calendario(t), pd.Timestamp("2027-01-01"))
    assert len(sel) == 0
    assert ps.SIN_PARTIDOS == "No hay partidos por jugar en esta liga"


def test_selector_sin_jornada_usa_los_7_dias_desde_el_primero(t):
    cal = _calendario(t)
    cal["wk"] = None
    sel = ps.proxima_jornada(cal, HOY)
    assert list(zip(sel["local"], sel["visita"])) == [(A, B), (C, D)]
    assert sel["jornada"].isna().all()


# ================================================================ encabezado
def test_encabezado_sin_arbitro_dice_por_confirmar(fila):
    e = ps.encabezado(fila)
    assert e == {"local": A, "visita": B, "fecha": "sábado 14 de marzo de 2026", "hora": "18:00",
                 "estadio": "Estadio Alfa", "jornada": "6 · Temporada 2026", "arbitro": "Por confirmar"}


def test_encabezado_con_arbitro(t):
    fila = ps.proxima_jornada(_calendario(t), HOY).iloc[1]
    assert ps.encabezado(fila)["arbitro"] == "Pérez"


# ================================================================ pronóstico y validación
def test_confiables_son_los_que_superan_a_las_dos_referencias(t):
    assert ps.mercados_confiables(t["validacion_ml"]) == CONFIABLES
    assert ps.mercados_confiables(pd.DataFrame()) == set()


def test_menos_de_es_uno_menos_la_probabilidad(informe):
    m = informe["mercados"].set_index("mercado")
    assert m.loc["goles_mas_2.5", "prob"] == pytest.approx(0.52)
    assert m.loc["goles_mas_2.5", "menos"] == pytest.approx(0.48)
    assert m.loc["goles_mas_1.5", "menos"] == pytest.approx(0.19)
    assert (m["prob"] + m["menos"]).round(9).eq(1).all()


def test_tabla_de_mercados_24_en_orden_con_confiables_y_etiquetas_con_equipos(informe):
    m = informe["mercados"]
    assert list(m["mercado"]) == SLUGS
    assert set(m.loc[m["confiable"], "mercado"]) == CONFIABLES
    e = m.set_index("mercado")["etiqueta"]
    assert e["goles_mas_2.5"] == "Más de 2,5 goles"
    assert e["corners_visita_mas_4.5"] == "Beta: más de 4,5 córners"
    assert e["goles_local_mas_0.5"] == "Alfa: más de 0,5 goles"


# ================================================================ frecuencias (S27)
def test_frecuencias_de_goles_del_partido(informe):
    m = informe["mercados"].set_index("mercado")
    # Alfa 2026: totales 4,4,1,1,0; Beta: 1,2,1,4,4; liga (10 partidos, sin ADJ): >2,5 en 5
    assert m.loc["goles_mas_2.5", ["frec_local", "frec_visita", "liga"]].tolist() == pytest.approx([40, 40, 50])
    assert m.loc["goles_mas_1.5", ["frec_local", "frec_visita", "liga"]].tolist() == pytest.approx([40, 60, 60])
    assert m.loc["ambos_marcan", ["frec_local", "frec_visita", "liga"]].tolist() == pytest.approx([40, 40, 40])


def test_frecuencias_por_equipo_solo_del_lado_que_corresponde(informe):
    m = informe["mercados"].set_index("mercado")
    assert m.loc["goles_local_mas_0.5", "frec_local"] == pytest.approx(80)
    assert pd.isna(m.loc["goles_local_mas_0.5", "frec_visita"])
    assert m.loc["goles_visita_mas_1.5", "frec_visita"] == pytest.approx(60)
    assert pd.isna(m.loc["goles_visita_mas_1.5", "frec_local"])
    # córners propios > 4,5: Alfa 6,5,4,3,6 -> 60 %; Beta 5,6,7,5,3 -> 80 %; liga por equipo 10 de 20 filas
    assert m.loc["corners_local_mas_4.5", "frec_local"] == pytest.approx(60)
    assert m.loc["corners_visita_mas_4.5", "frec_visita"] == pytest.approx(80)
    assert m.loc["corners_visita_mas_4.5", "liga"] == pytest.approx(50)


def test_frecuencias_de_corners_y_tarjetas_del_partido(informe):
    m = informe["mercados"].set_index("mercado")
    # córners del partido Alfa 8,8,11,5,10; Beta 9,10,11,9,9; liga 8,9,8,10,11,10,5,9,10,9
    assert m.loc["corners_mas_9.5", ["frec_local", "frec_visita", "liga"]].tolist() == pytest.approx([40, 40, 40])
    assert m.loc["corners_mas_8.5", ["frec_local", "frec_visita"]].tolist() == pytest.approx([40, 100])
    # tarjetas del partido Alfa 3,3,5,4,3; Beta 4,4,5,2,6; liga 3,4,3,4,5,2,4,2,3,6
    assert m.loc["tarjetas_mas_4.5", ["frec_local", "frec_visita", "liga"]].tolist() == pytest.approx([20, 40, 20])
    assert m.loc["tarjetas_local_mas_1.5", "frec_local"] == pytest.approx(60)


def test_tablas_de_goles_corners_y_tarjetas(informe):
    g = informe["goles"].set_index("fila")
    assert g.loc["Alfa", ["pj", "gf_pp", "gc_pp"]].tolist() == pytest.approx([5, 1.4, 0.6])
    assert g.loc["Beta de visita", ["pj", "gf_pp", "gc_pp"]].tolist() == pytest.approx([3, 5 / 3, 2 / 3])
    assert g.loc["Liga (promedio por equipo)", ["pj", "gf_pp"]].tolist() == pytest.approx([10, 1.25])
    c = informe["corners_tarjetas"].set_index("fila")
    assert c.loc["Alfa", ["corners_favor_pp", "corners_contra_pp", "tarjetas_pp", "tarjetas_rival_pp"]].tolist() \
        == pytest.approx([4.8, 3.6, 1.8, 1.8])
    assert c.loc["Beta", ["corners_favor_pp", "corners_contra_pp"]].tolist() == pytest.approx([5.2, 4.4])
    assert c.loc["Liga (promedio por equipo)", ["corners_favor_pp", "tarjetas_pp"]].tolist() == \
        pytest.approx([4.45, 1.8])


# ================================================================ las 8 preguntas: conclusiones
def test_q1_mas_de_2_5_con_modelo_orientativo(informe):
    assert informe["conclusiones"]["q-goles"] == (
        "Modelo: 52,0 % para «Más de 2,5 goles» (está parejo). Se dio en 40,0 % de los partidos 2026 de Alfa "
        "y en 40,0 % de los de Beta (liga: 50,0 %). Solo orientativo: este mercado no superó a las "
        "referencias en la validación.")


def test_q1_sin_pronostico_solo_frecuencias(informe_sin_pron):
    assert informe_sin_pron["conclusiones"]["q-goles"] == (
        "Sin pronóstico del modelo. «Más de 2,5 goles» se dio en 40,0 % de los partidos 2026 de Alfa y en "
        "40,0 % de los de Beta (liga: 50,0 %).")


def test_q2_ambos_marcan_con_cara_a_cara(informe):
    assert informe["conclusiones"]["q-ambos"] == (
        "Modelo: 48,0 % para «Ambos marcan» (está parejo). Se dio en 40,0 % de los partidos 2026 de Alfa y "
        "en 40,0 % de los de Beta (liga: 40,0 %). Solo orientativo: este mercado no superó a las referencias "
        "en la validación. En los 3 cara a cara desde 2020, ambos marcaron en 33,3 %.")


def test_q3_minutos_tramo_mas_cargado(informe):
    m = informe["minutos"]["local"]  # goles de Alfa y lo que recibe Beta
    assert m.loc["76-90+", ["goles_favor", "goles_contra", "goles_liga"]].tolist() == [4, 1, 5]
    assert m["pct_contra"].tolist() == pytest.approx([0, 25, 50, 0, 0, 25])
    assert informe["conclusiones"]["q-minutos"] == (
        "El tramo 76-90+ es el más cargado: Alfa marca ahí el 57,1 % de sus goles (4 de 7) y Beta recibe "
        "ahí el 25,0 % de los que le hacen (1 de 4); en la liga es el 20,0 %.")


def test_q3_minutos_al_reves(informe):
    m = informe["minutos"]["visita"]  # goles de Beta (8) y lo que recibe Alfa (3)
    assert int(m["goles_favor"].sum()) == 8 and int(m["goles_contra"].sum()) == 3
    assert ps.conclusion_minutos(m, B, A) == (
        "El tramo 46-60 es el más cargado: Beta marca ahí el 37,5 % de sus goles (3 de 8) y Alfa recibe "
        "ahí el 33,3 % de los que le hacen (1 de 3); en la liga es el 20,0 %.")


def test_q4_corners_confiables(informe):
    assert informe["conclusiones"]["q-corners"] == (
        "Córners propios sobre 4,5: el modelo da 40,0 % a Alfa y 70,0 % a Beta; lo lograron en 60,0 % y "
        "80,0 % de sus partidos 2026 (liga: 50,0 % por equipo). Mejor que el promedio: estos mercados superaron a "
        "las referencias en la validación.")


def test_q4_corners_sin_pronostico(informe_sin_pron):
    assert informe_sin_pron["conclusiones"]["q-corners"] == (
        "Sin pronóstico del modelo. Córners propios sobre 4,5: Alfa lo logró en 60,0 % y Beta en 80,0 % de "
        "sus partidos 2026 (liga: 50,0 % por equipo).")


def test_q4_corners_confiable_solo_uno(t, fila):
    val = t["validacion_ml"].copy()
    val.loc[val["mercado"] == "corners_local_mas_4.5", "veredicto_liga"] = "peor"
    inf = ps.informe(fila, _partidos(t), _equipos(t), t["eventos_partido"], _pron(t), val)
    assert inf["conclusiones"]["q-corners"].endswith(
        "Mejor que el promedio solo para Beta: el otro mercado no superó a las referencias en la validación.")


def test_q5_tarjetas_con_arbitro_por_confirmar(informe):
    assert informe["conclusiones"]["q-tarjetas"] == (
        "Modelo: 50,0 % para «Más de 4,5 tarjetas» (está parejo). Se dio en 20,0 % de los partidos 2026 de "
        "Alfa y en 40,0 % de los de Beta (liga: 20,0 %). Solo orientativo: este mercado no superó a las "
        "referencias en la validación. Árbitro por confirmar; la liga promedia 3,60 tarjetas por partido "
        "en 2026.")


def test_q6_forma(informe):
    assert informe["conclusiones"]["q-forma"] == (
        "Alfa: 3G 2E 0P en sus últimos 5 y 2G 1E 0P en sus últimos 3 de local. Beta: 3G 1E 1P en sus "
        "últimos 5 y 2G 0E 1P en sus últimos 3 de visita. Más de 2,5 goles: 2 de 5 en Alfa y 2 de 5 en Beta.")
    f = informe["forma"]
    assert list(f["local"]["resultado"]) == ["E", "G", "G", "E", "G"]
    assert list(f["visita_cond"]["resultado"]) == ["G", "P", "G"]


def test_q7_cara_a_cara_desde_2020(informe):
    h = informe["cara_a_cara"]
    assert len(h["partidos"]) == 3 and h["partidos"]["temporada"].min() == 2025
    assert list(h["partidos"]["marcador"]) == ["1-0", "0-0", "2-1"]
    assert h["resumen"] == pytest.approx({"n": 3, "victorias_local": 2, "victorias_visita": 0, "empates": 1,
                                          "goles_pp": 4 / 3, "pct_mas_2_5": 100 / 3, "pct_ambos_marcan": 100 / 3})
    assert informe["conclusiones"]["q-h2h"] == (
        "Desde 2020 se enfrentaron 3 veces: 2 triunfos de Alfa, 1 empate y 0 de Beta, con 1,33 goles por "
        "partido; 33,3 % pasó de 2,5 goles y ambos marcaron en 33,3 %.")


def test_q7_sin_cara_a_cara(t):
    h = ps.cara_a_cara(_partidos(t), "Gama", "Zeta")
    assert h["resumen"]["n"] == 1
    vacio = ps.cara_a_cara(_partidos(t), "Delta", "Zeta")
    assert vacio["resumen"]["n"] == 0
    assert ps.conclusion_cara_a_cara(vacio["resumen"], "Delta", "Zeta") == "No se enfrentaron desde 2020."


def test_q8_todos_los_mercados(informe, informe_sin_pron):
    assert informe["conclusiones"]["q-mercados"] == (
        "2 de 24 mercados superaron a las referencias en la validación: Alfa: más de 4,5 córners y Beta: "
        "más de 4,5 córners. El resto sirve para comparar con las frecuencias reales, no como señal por sí "
        "solo.")
    assert informe_sin_pron["conclusiones"]["q-mercados"] == (
        "Todavía no hay pronóstico del modelo para este partido: las secciones muestran solo frecuencias "
        "reales.")


def test_preguntas_son_las_8_del_boceto():
    assert [p[1] for p in ps.PREGUNTAS] == [
        "¿Habrá más de 2,5 goles?", "¿Ambos marcan?", "¿En qué minutos suelen caer los goles?",
        "¿Cuántos córners habrá?", "¿Cuántas tarjetas habrá?", "¿Cómo llegan los dos equipos?",
        "¿Qué dice el cara a cara?", "¿Qué dice el modelo en todos los mercados?"]


def test_en_30_segundos(informe, informe_sin_pron):
    r = {x["id"]: x for x in informe["resumen"]}
    assert r["q-goles"]["insignia"] == "≈ Orientativo"
    assert r["q-goles"]["texto"] == "Modelo 52,0 % · Alfa 40,0 % · Beta 40,0 % · liga 50,0 %"
    assert r["q-corners"]["insignia"] == "↑ Mejor que el promedio"
    assert r["q-forma"]["insignia"] == "● Datos reales"
    assert r["q-forma"]["texto"] == "Alfa 3G 2E 0P · Beta 3G 1E 1P en sus últimos 5"
    assert r["q-h2h"]["texto"] == "2 triunfos de Alfa, 1 empate y 0 de Beta · 1,33 goles por partido"
    s = {x["id"]: x for x in informe_sin_pron["resumen"]}
    assert s["q-goles"]["insignia"] == "● Datos reales"
    assert s["q-goles"]["texto"] == "Alfa 40,0 % · Beta 40,0 % · liga 50,0 %"


# ================================================================ árbitro
def test_arbitro_asignado_con_muestra_baja(t):
    a = ps.arbitro(_equipos(t), "Pérez", 2026)
    # Pérez dirigió los partidos 4-8: tarjetas 3,4,3,4,5
    assert a["temporada"] == pytest.approx({"partidos": 5, "tarjetas_pp": 3.8, "pct_mas_4_5": 20.0,
                                            "muestra_baja": True})
    fila = ps.proxima_jornada(_calendario(t), HOY).iloc[1]
    inf = ps.informe(fila, _partidos(t), _equipos(t), t["eventos_partido"], _pron(t).iloc[0:0],
                     t["validacion_ml"])
    assert inf["conclusiones"]["q-tarjetas"].endswith(
        "Árbitro: Pérez, 3,80 tarjetas por partido y 20,0 % de sus partidos sobre 4,5 (5 partidos en 2026, "
        "muestra baja).")


def test_arbitro_sin_partidos_y_referencia_de_la_liga(t):
    a = ps.arbitro(_equipos(t), "Nadie", 2026)
    assert a["temporada"]["partidos"] == 0 and a["temporada"]["muestra_baja"] is True
    ref = ps.referencia_liga_tarjetas(_equipos(t), 2026)
    assert ref["temporada"] == pytest.approx({"partidos": 10, "tarjetas_pp": 3.6, "pct_mas_4_5": 20.0})


# ================================================================ estados
def test_pocos_datos_avisa_menos_de_5_partidos_o_sin_temporada_anterior(t):
    p = _partidos(t)
    assert ps.avisos_pocos_datos(p, 2026, [A, B]) == []
    assert ps.avisos_pocos_datos(p, 2026, [C, D]) == [
        "Delta tiene pocos datos: no jugó la temporada 2025. Sus conclusiones son menos firmes."]
    nuevo = pd.concat([p, p.iloc[[0]].assign(temporada=2026, local="Nuevo", visita=A,
                                              fecha=pd.Timestamp("2026-02-02"))], ignore_index=True)
    assert ps.avisos_pocos_datos(nuevo, 2026, ["Nuevo"]) == [
        "Nuevo tiene pocos datos: solo 1 partido en la temporada 2026 y no jugó la temporada 2025. "
        "Sus conclusiones son menos firmes."]


def test_aviso_sin_pronostico(informe, informe_sin_pron):
    assert informe["con_pronostico"] is True
    assert informe_sin_pron["con_pronostico"] is False
    assert ps.AVISO_SIN_PRONOSTICO == (
        "Sin pronóstico del modelo para este partido: las conclusiones salen solo de las frecuencias "
        "reales de la temporada.")
    assert informe_sin_pron["mercados"]["prob"].isna().all()
    assert not informe_sin_pron["mercados"]["confiable"].any()


def test_no_modifica_los_argumentos(t, fila):
    p, e, ev, pr, va = _partidos(t), _equipos(t), t["eventos_partido"], _pron(t), t["validacion_ml"]
    copias = [x.copy() for x in (p, e, ev, pr, va)]
    ps.informe(fila, p, e, ev, pr, va)
    for orig, cop in zip((p, e, ev, pr, va), copias):
        pd.testing.assert_frame_equal(orig, cop)


# ================================================================ S29: vista panorámica de la fecha
# Partidos de la jornada en tarjetas agrupadas por día, en hora de Chile, con el % de más de 2,5 goles.
def _cal_extranjero():
    """Jornada 14 de una liga de España (hora de Madrid, UTC+1 en diciembre; Chile está en UTC-3)."""
    filas = [("2026-12-05", "21:00", "Real", "Betis", "Estadio Real", "Gil"),
             ("2026-12-06", "02:00", "Sevilla", "Celta", "Estadio Sevilla", None),
             ("2026-12-06", "18:00", "Girona", "Cádiz", "Estadio Girona", None)]
    cal = pd.DataFrame([{"temporada": 2026, "wk": "14", "fecha": f, "hora": h, "local": l, "visita": v,
                         "marcador": None, "estadio": e, "arbitro": a} for f, h, l, v, e, a in filas])
    cal["fecha"] = pd.to_datetime(cal["fecha"])
    return cal


def test_s29_vista_agrupa_por_dia_con_hora_estadio_arbitro_y_mas_de_2_5(t):
    sel = ps.proxima_jornada(_calendario(t), HOY)
    grupos = ps.vista_jornada(sel, _pron(t))
    assert [g["titulo"] for g in grupos] == ["Sábado 14 de marzo · 2 partidos"]
    p = grupos[0]["partidos"]
    assert [x["clave"] for x in p] == ["Alfa – Beta · sáb 14-03 · 18:00", "Gama – Delta · sáb 14-03 · 20:30"]
    assert [(x["local"], x["visita"]) for x in p] == [(A, B), (C, D)]
    assert [x["hora"] for x in p] == ["18:00", "20:30"]
    assert [x["estadio"] for x in p] == ["Estadio Alfa", "Estadio Gama"]
    assert [x["arbitro"] for x in p] == ["Por confirmar", "Pérez"]
    assert p[0]["prob"] == pytest.approx(0.52) and p[1]["prob"] is None
    assert [x["mas_2_5"] for x in p] == ["52,0 %", "Sin pronóstico"]


def test_s29_titulo_del_dia_en_castellano_y_plural():
    assert ps.titulo_dia("2026-12-05") == "Sábado 5 de diciembre"
    assert ps.etiqueta_dia("2026-12-05", 3) == "Sábado 5 de diciembre · 3 partidos"
    assert ps.etiqueta_dia("2026-12-06", 1) == "Domingo 6 de diciembre · 1 partido"
    assert ps.etiqueta_dia("2026-01-14", 2) == "Miércoles 14 de enero · 2 partidos"


def test_s29_hora_de_chile_sin_cambio_en_chile_y_convertida_en_ligas_extranjeras():
    dia = pd.Timestamp
    assert ps.a_hora_chile("2026-12-05", "20:30", "America/Santiago") == (dia("2026-12-05"), "20:30")
    assert ps.a_hora_chile("2026-12-05", "21:00", "Europe/Madrid") == (dia("2026-12-05"), "17:00")
    # cruza la medianoche: 02:00 del domingo en Madrid son las 22:00 del sábado en Chile
    assert ps.a_hora_chile("2026-12-06", "02:00", "Europe/Madrid") == (dia("2026-12-05"), "22:00")
    # invierno de Chile (UTC-4) frente a Buenos Aires (UTC-3)
    assert ps.a_hora_chile("2026-07-01", "21:00", "America/Argentina/Buenos_Aires") == (dia("2026-07-01"), "20:00")
    assert ps.a_hora_chile("2026-12-05", None, "Europe/Madrid") == (dia("2026-12-05"), None)
    assert ps.a_hora_chile("2026-12-05", "", "Europe/Madrid") == (dia("2026-12-05"), None)


def test_s29_zona_de_cada_liga_igual_a_la_de_bajar_espn():
    import bajar_espn
    assert ps.ZONAS_LIGA == {codigo: v[1] for codigo, v in bajar_espn.LIGAS.items()}
    assert ps.zona_liga("CHI") == "America/Santiago"
    assert ps.zona_liga("ESP") == "Europe/Madrid"
    assert ps.zona_liga("XXX") == "America/Santiago"


def test_s29_vista_liga_extranjera_cambia_el_dia_al_cruzar_la_medianoche():
    sel = ps.proxima_jornada(_cal_extranjero(), pd.Timestamp("2026-12-01"))
    grupos = ps.vista_jornada(sel, pd.DataFrame(), "Europe/Madrid")
    assert [g["titulo"] for g in grupos] == ["Sábado 5 de diciembre · 2 partidos", "Domingo 6 de diciembre · 1 partido"]
    assert [[(x["local"], x["hora"]) for x in g["partidos"]] for g in grupos] == [
        [("Real", "17:00"), ("Sevilla", "22:00")], [("Girona", "14:00")]]
    assert [x["arbitro"] for g in grupos for x in g["partidos"]] == ["Gil", "Por confirmar", "Por confirmar"]
    assert {x["mas_2_5"] for g in grupos for x in g["partidos"]} == {"Sin pronóstico"}
    assert ps.subtitulo_vista(grupos) == ("3 partidos · sábado 5 de diciembre y domingo 6 de diciembre · horas en "
                                          "hora de Chile · elige uno para ver su previa abajo")


def test_s29_mas_de_2_5_del_modelo_o_sin_pronostico(t):
    sel = ps.proxima_jornada(_calendario(t), HOY)
    assert ps.prob_mas_2_5(_pron(t), sel.iloc[0]) == pytest.approx(0.52)
    assert ps.prob_mas_2_5(_pron(t), sel.iloc[1]) is None
    assert ps.prob_mas_2_5(pd.DataFrame(), sel.iloc[0]) is None
    assert ps.texto_mas_2_5(0.591) == "59,1 %"
    assert ps.texto_mas_2_5(None) == "Sin pronóstico"
    assert ps.texto_mas_2_5(float("nan")) == "Sin pronóstico"
    assert ps.SIN_PRONOSTICO == "Sin pronóstico"


def test_s29_partido_elegido_por_defecto_el_primero(t):
    assert ps.partido_elegido(["a", "b"], None) == "a"
    assert ps.partido_elegido(["a", "b"], "b") == "b"
    assert ps.partido_elegido(["a", "b"], "z") == "a"  # p. ej. al cambiar de liga
    assert ps.partido_elegido([], None) is None


def test_s29_titulo_y_subtitulo_de_la_vista(t):
    sel = ps.proxima_jornada(_calendario(t), HOY)
    assert ps.titulo_vista(sel) == "Partidos de la jornada 6"
    assert ps.titulo_vista(sel.assign(jornada=pd.NA)) == "Partidos por jugar"
    assert ps.subtitulo_vista(ps.vista_jornada(sel, _pron(t))) == (
        "2 partidos · sábado 14 de marzo · horas en hora de Chile · elige uno para ver su previa abajo")


def test_s29_vista_no_modifica_los_argumentos(t):
    sel, pron = ps.proxima_jornada(_calendario(t), HOY), _pron(t)
    copias = (sel.copy(), pron.copy())
    ps.vista_jornada(sel, pron)
    pd.testing.assert_frame_equal(sel, copias[0])
    pd.testing.assert_frame_equal(pron, copias[1])


def test_s29_encabezado_de_liga_extranjera_en_hora_de_chile():
    sel = ps.proxima_jornada(_cal_extranjero(), pd.Timestamp("2026-12-01"))
    e = ps.encabezado(sel.iloc[1], zona="Europe/Madrid")  # Sevilla–Celta, 02:00 del domingo en Madrid
    assert (e["fecha"], e["hora"]) == ("sábado 5 de diciembre de 2026", "22:00")
    assert ps.encabezado(sel.iloc[1])["hora"] == "02:00"  # sin zona, como viene del calendario


def test_s29_hora_ilegible_no_rompe_la_vista():
    assert ps.a_hora_chile("2026-12-05", "por definir", "Europe/Madrid") == (pd.Timestamp("2026-12-05"), None)
    assert ps.subtitulo_vista([]) == ""
