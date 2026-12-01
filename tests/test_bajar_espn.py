"""E12: lectura de partidos de ESPN (bajar_espn.py) sin red, con respuestas reales recortadas en fixtures/espn/."""
import json
from pathlib import Path

import pytest

import bajar_espn as b

FIX = Path(__file__).parent / "fixtures" / "espn"


def _cargar(nombre):
    return json.loads((FIX / f"{nombre}.json").read_text(encoding="utf-8"))


@pytest.fixture
def eng():
    d = _cargar("eng_740897")
    return b.leer_partido(d["evento"], d["resumen"], "ENG", 2025)


@pytest.fixture
def arg_final():
    d = _cargar("arg_final_apertura")
    return b.leer_partido(d["evento"], d["resumen"], "ARG", 2025)


@pytest.mark.parametrize("texto,esperado", [
    ("11'", (11, 0)), ("45'+3'", (45, 3)), ("90'+8'", (90, 8)), ("105'", (90, 15)), ("120'+1'", (90, 31)),
    ("", (None, 0)), (None, (None, 0)), ("abc", (None, 0)),
])
def test_parse_minuto(texto, esperado):
    assert b.parse_minuto(texto) == esperado


def test_fecha_sonda():
    assert b.fecha_sonda(2025, True) == "20251101"
    assert b.fecha_sonda(2025, False) == "20250601"


def test_partido_ingles_marcador_y_eventos(eng):
    p = eng["partido"]
    assert (eng["local"], eng["visita"]) == ("AFC Bournemouth", "Manchester United")
    assert (p["goles_local"], p["goles_visita"], p["fin_partido"], p["liga"], p["fase"]) == (2, 2, "F", "ENG", "regular")
    assert eng["torneo"] is None
    tipos = [(e["tipo"], e["equipo"], e["jugador"]) for e in eng["eventos"] if e["tipo"] != "amarilla"]
    # el autogol de un jugador de Bournemouth cuenta para Manchester United, como en FBref
    assert ("gol_en_contra", "Manchester United", "James Hill") in tipos
    assert ("penal", "Manchester United", "Bruno Fernandes") in tipos
    assert ("roja", "Manchester United", "Harry Maguire") in tipos
    assert b.es_consistente(eng)


def test_estadisticas_y_jugadores(eng):
    assert len(eng["stats"]) == 2
    s = {x["equipo"]: x for x in eng["stats"]}
    assert set(s["AFC Bournemouth"]) >= {"posesion", "faltas", "corners", "tiros", "tiros_al_arco", "atajadas"}
    assert s["AFC Bournemouth"]["condicion"] == "local" and s["Manchester United"]["condicion"] == "visita"
    j = eng["jugadores"]
    assert sum(x["titular"] for x in j) == 22
    assert all(0 <= x["minutes"] <= 90 for x in j)
    bruno = next(x for x in j if x["jugador"] == "Bruno Fernandes")
    assert bruno["pens_made"] == 1 and bruno["goals"] >= 1
    maguire = next(x for x in j if x["jugador"] == "Harry Maguire")
    assert maguire["cards_red"] == 1 and maguire["minutes"] <= 78
    goles_jug = sum(x["goals"] for x in j)
    goles_ev = sum(1 for e in eng["eventos"] if e["tipo"] in ("gol", "penal"))
    assert goles_jug == goles_ev


def test_final_argentina_torneo_y_fase(arg_final):
    assert arg_final["torneo"] == "Apertura" and arg_final["fase"] == "Final"
    assert arg_final["partido"]["temporada"] == 20252  # 2025, playoffs del Apertura
    assert arg_final["calendario"]["arbitro"]
    assert b.es_consistente(arg_final)


def test_partido_por_jugar_solo_calendario():
    d = _cargar("eng_740897")
    ev = json.loads(json.dumps(d["evento"]))
    ev["status"]["type"]["name"] = "STATUS_SCHEDULED"
    p = b.leer_partido(ev, None, "ENG", 2025)
    assert not p["jugado"] and p["partido"] is None and p["calendario"]["marcador"] is None
    assert p["eventos"] == [] and b.es_consistente(p)


def test_minutos_jugador():
    titular = {"starter": True, "subbedIn": False, "subbedOut": False, "plays": []}
    assert b.minutos_jugador(titular) == 90
    sale = {"starter": True, "subbedOut": True, "plays": [{"substitution": True, "clock": {"displayValue": "60'"}}]}
    assert b.minutos_jugador(sale) == 60
    entra = {"starter": False, "subbedIn": True, "plays": [{"substitution": True, "clock": {"displayValue": "88'"}}]}
    assert b.minutos_jugador(entra) == 2
    roja = {"starter": True, "plays": [{"redCard": True, "clock": {"displayValue": "30'"}}]}
    assert b.minutos_jugador(roja) == 30
    banco = {"starter": False, "subbedIn": False, "plays": []}
    assert b.minutos_jugador(banco) == 0


def _p(pid, fecha, local, visita, torneo=None, fase="regular"):
    return {"id": pid, "local": local, "visita": visita, "torneo": torneo, "fase": fase,
            "calendario": {"fecha": fecha, "hora": "20:00"}}


def test_jornadas_por_torneo():
    ps = [_p("1", "2025-01-10", "A", "B", "Apertura"), _p("2", "2025-01-10", "C", "D", "Apertura"),
          _p("3", "2025-01-17", "A", "C", "Apertura"), _p("4", "2025-01-24", "B", "D", "Apertura"),
          _p("5", "2025-05-01", "A", "D", "Apertura", fase="Final"),
          _p("6", "2025-07-10", "A", "B", "Clausura"), _p("7", "2025-07-17", "C", "A", "Clausura")]
    j = b.jornadas(ps)
    assert (j["1"], j["2"], j["3"], j["4"]) == (1, 1, 2, 2)
    assert "5" not in j  # los playoffs no tienen jornada
    assert (j["6"], j["7"]) == (1, 2)  # el Clausura (otra temporada en la base) empieza de nuevo


def test_construir_tablas_descarta_inconsistentes(eng):
    malo = json.loads(json.dumps(eng))
    malo["id"] = "999"
    malo["partido"]["goles_local"] = 5
    tablas, malos = b.construir_tablas([eng, malo])
    assert [m["id"] for m in malos] == ["999"]
    assert len(tablas["partidos"]) == 1 and len(tablas["estadisticas_equipo_partido"]) == 2
    assert set(tablas["eventos_partido"]["match_id"]) == {"espn_740897"}
    assert tablas["fbref_calendario"]["wk"].tolist() == ["1"]
    cat = b.catalogo(tablas, "ENG")
    assert set(cat["nombre"]) == {"AFC Bournemouth", "Manchester United"} and set(cat["liga"]) == {"ENG"}


def test_chile_solo_se_escribe_desde_el_corte():
    """S5: Chile ya no está bloqueado; el recorte deja solo fecha >= FECHA_CORTE_CHI (planillas 2026 enteras)."""
    d = _cargar("eng_740897")

    def partido(eid, fecha_utc):
        ev = json.loads(json.dumps(d["evento"]))
        ev["id"], ev["date"] = eid, fecha_utc
        return b.leer_partido(ev, d["resumen"], "CHI", 2026)

    tablas, _ = b.construir_tablas([partido("1", "2026-11-28T18:00Z"), partido("2", "2026-11-29T18:00Z")])
    r26 = b.recortar_chile(tablas, 2026)
    assert set(r26["partidos"]["fecha"]) == {"2026-11-29"}
    assert set(r26["jugadores_partido"]["fecha"]) == {"2026-11-28", "2026-11-29"}
    r25 = b.recortar_chile(tablas, 2025)
    assert set(r25["partidos"]["fecha"]) == {"2026-11-29"}
    assert set(r25["jugadores_partido"]["fecha"]) == {"2026-11-29"}


def test_codigo_y_nombre_temporada():
    assert b.codigo_temporada(2025, None, "regular") == 2025
    assert b.codigo_temporada(2025, "Apertura", "regular") == 20251
    assert b.codigo_temporada(2025, "Apertura", "Final") == 20252
    assert b.codigo_temporada(2025, "Clausura", "regular") == 20253
    assert b.codigo_temporada(2025, "Clausura", "Octavos") == 20254
    assert b.nombre_temporada(20253) == "2025 Clausura" and b.nombre_temporada(2025) == "2025"


def test_renombre_por_choque_entre_ligas(eng):
    d = _cargar("eng_740897")
    ev = json.loads(json.dumps(d["evento"]))
    res = json.loads(json.dumps(d["resumen"]))
    ev["competitions"][0]["competitors"][0]["team"]["displayName"] = "Everton"
    p = b.leer_partido(ev, res, "ENG", 2025)
    assert "Everton FC" in (p["local"], p["visita"])
    assert {s["equipo"] for s in p["stats"]} == {p["local"], p["visita"]}
    assert b.leer_partido(ev, res, "ARG", 2025)["local"] in ("Everton", "AFC Bournemouth", "Manchester United")
