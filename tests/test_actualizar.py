"""E13: actualización incremental (actualizar.py) sin red: planes puros y orquestación con base falsa."""
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

import actualizar as a
import bajar_espn as b

FIX = Path(__file__).parent / "fixtures" / "espn"


def _fix(nombre):
    return json.loads((FIX / f"{nombre}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("liga,hoy,esperado", [
    ("ENG", date(2026, 11, 30), [2026]), ("ENG", date(2027, 3, 1), [2026]), ("ENG", date(2026, 8, 10), [2025, 2026]),
    ("ARG", date(2026, 11, 30), [2026]), ("CHI", date(2027, 1, 20), [2026, 2027]),
])
def test_temporadas_en_curso(liga, hoy, esperado):
    assert a.temporadas_en_curso(liga, hoy) == esperado


@pytest.mark.parametrize("nombre,conocidos,esperado", [
    ("Javier Correa", {"Javier Marcelo Correa", "Esteban Pavez"}, "Javier Marcelo Correa"),
    ("Marco Collao Ramos", {"Marco Collao"}, "Marco Collao"),
    ("Stefan Pino", {"Steffan Pino"}, "Steffan Pino"),
    ("Joaquin Larrivey", {"Joaquín Larrivey"}, "Joaquín Larrivey"),
    ("Juan Pérez", {"Juan Pérez", "Juan Pablo Pérez"}, "Juan Pérez"),
    ("Juan Pérez", {"Juan Ignacio Pérez", "Juan Pablo Pérez"}, "Juan Pérez"),  # dos candidatos: no se adivina
    ("Nuevo Jugador", {"Otro Nombre"}, "Nuevo Jugador"),
    ("Nicolás Lhuillier", {"Nicolás L'Huillier"}, "Nicolás L'Huillier"),
    ("Aaron Astullido", {"Aaron Astudillo", "Martin Espinoza"}, "Aaron Astudillo"),
    ("Ian Gargues", {"Ian Garguez"}, "Ian Garguez"),
    ("Lolo Reyes", {"Lorenzo Reyes", "Manuel Rojas"}, "Lorenzo Reyes"),
    ("Nelson Guaiquil", {"Guillermo Guaiquil"}, "Nelson Guaiquil"),  # otro nombre de pila: no se asume
])
def test_nombre_conocido(nombre, conocidos, esperado):
    assert a.nombre_conocido(nombre, conocidos) == esperado


@pytest.fixture
def eng():
    d = _fix("eng_740897")
    return d["evento"], d["resumen"]


def test_plan_liga_solo_partidos_nuevos(eng):
    ev, res = eng
    futuro = json.loads(json.dumps(ev))
    futuro["id"], futuro["status"]["type"]["name"], futuro["date"] = "1", "STATUS_SCHEDULED", "2026-01-01T15:00Z"
    plan = a.plan_liga("ENG", 2025, [ev, futuro], pd.DataFrame(columns=b.COLS_CAL), {ev["id"]: res})
    assert [p["id"] for p in plan["nuevos"]] == [ev["id"]]
    assert len(plan["tablas"]["partidos"]) == 1 and len(plan["tablas"]["eventos_partido"]) > 0
    cal = plan["calendario"]
    assert len(cal) == 2 and cal["marcador"].notna().sum() == 1 and set(cal["wk"]) == {"1", "2"}


def test_plan_liga_conserva_lo_ya_cargado(eng):
    ev, res = eng
    previo = {c: None for c in b.COLS_CAL}
    previo.update({"temporada": 2025, "fecha": "2025-01-01", "local": "AFC Bournemouth", "visita": "Manchester United",
                   "marcador": "2–2", "arbitro": "Árbitro Guardado",
                   "match_report": f"https://www.espn.com/soccer/match/_/gameId/{ev['id']}"})
    plan = a.plan_liga("ENG", 2025, [ev], pd.DataFrame([previo]), {})
    assert plan["nuevos"] == [] and len(plan["tablas"]["partidos"]) == 0
    fila = plan["calendario"].iloc[0]
    assert fila["arbitro"] == "Árbitro Guardado" and fila["marcador"] == "2–2" and fila["liga"] == "ENG"


def test_plan_liga_inconsistente_no_se_sube_y_se_reintenta(eng):
    ev, res = eng
    roto = json.loads(json.dumps(ev))
    roto["competitions"][0]["competitors"][0]["score"] = "7"
    plan = a.plan_liga("ENG", 2025, [roto], pd.DataFrame(columns=b.COLS_CAL), {ev["id"]: res})
    assert len(plan["malos"]) == 1 and len(plan["tablas"]["partidos"]) == 0
    assert plan["calendario"]["marcador"].isna().all()


def test_plan_chile_homologa_completa_y_planillas(eng):
    ev, res = eng
    ev = json.loads(json.dumps(ev))
    ev["date"] = "2026-12-01T15:00Z"  # desde el corte (2026-11-29); antes es de FBref y plan_chile lo ignora
    nombres = {"AFC Bournemouth": "Colo-Colo", "Manchester United": "U. de Chile"}
    assert a.plan_chile(2025, [{**ev, "date": "2026-11-28T15:00Z"}], {ev["id"]: res}, nombres, set(), set()) == \
        {"completos": [], "solo_jugadores": [], "desconocidos": [], "malos": []}
    plan = a.plan_chile(2025, [ev], {ev["id"]: res}, nombres, set(), set(),
                        {"U. de Chile": {"Bruno Miguel Fernandes"}})
    assert len(plan["completos"]) == 1
    p = plan["completos"][0]
    assert (p["local"], p["visita"]) == ("Colo-Colo", "U. de Chile")
    assert {s["equipo"] for s in p["stats"]} == {"Colo-Colo", "U. de Chile"}
    assert "Bruno Miguel Fernandes" in {j["jugador"] for j in p["jugadores"]}  # nombre ya usado en la base
    # partido ya cargado sin planillas: solo jugadores
    plan2 = a.plan_chile(2025, [ev], {ev["id"]: res}, nombres, {("Colo-Colo", "U. de Chile")}, set())
    assert plan2["completos"] == [] and len(plan2["solo_jugadores"]) == 1
    # ya completo: nada
    plan3 = a.plan_chile(2025, [ev], {ev["id"]: res}, nombres, {("Colo-Colo", "U. de Chile")},
                         {("Colo-Colo", "U. de Chile")})
    assert plan3["completos"] == [] and plan3["solo_jugadores"] == []
    # equipo fuera del catálogo: se informa y no se escribe
    plan4 = a.plan_chile(2025, [ev], {ev["id"]: res}, {"AFC Bournemouth": "Colo-Colo"}, set(), set())
    assert plan4["completos"] == [] and plan4["desconocidos"] == ["AFC Bournemouth–Manchester United"]


class BaseFalsa:
    def __init__(self, ultima=None):
        self.ops, self.ultima = [], ultima

    def leer(self, tabla, orden=None, columnas="*", **f):
        if tabla == "actualizaciones":
            return pd.DataFrame([self.ultima]) if self.ultima else pd.DataFrame()
        return pd.DataFrame()

    def insertar(self, tabla, fila):
        self.ops.append(("insertar", tabla, fila))
        return {"id": 7, **fila}

    def actualizar(self, tabla, valores, **f):
        self.ops.append(("actualizar", tabla, valores, f))
        return 1


def test_actualizar_todo_registra_y_sigue_si_una_liga_falla(monkeypatch):
    db = BaseFalsa()
    monkeypatch.setattr(a, "actualizar_liga", lambda db, liga, t, log=print:
                        (_ for _ in ()).throw(RuntimeError("ESPN caído")) if liga == "BRA"
                        else {"liga": liga, "temporada": t, "nuevos": 2, "malos": []})
    monkeypatch.setattr(a, "actualizar_chile", lambda db, t, log=print:
                        {"liga": "CHI", "temporada": t, "nuevos": 0, "planillas": 6, "malos": [], "desconocidos": []})
    res = a.actualizar_todo(db, ["CHI", "ENG", "BRA"], origen="app", log=lambda *_: None, hoy=date(2026, 11, 30))
    assert [r["liga"] for r in res] == ["CHI", "BRA", "ENG"]
    assert "error" in res[1]
    assert db.ops[0] == ("insertar", "actualizaciones", {"origen": "app", "estado": "en_curso"})
    cierre = db.ops[-1]
    assert cierre[1] == "actualizaciones" and cierre[2]["estado"] == "error" and cierre[3] == {"id": 7}
    assert "CHI 2026: 0 partidos nuevos, 6 planillas" in cierre[2]["detalle"]


def test_puede_correr():
    ahora = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
    hace = lambda m: (ahora - timedelta(minutes=m)).isoformat()  # noqa: E731
    assert a.puede_correr(BaseFalsa(), ahora) == (True, "")
    assert a.puede_correr(BaseFalsa({"inicio": hace(5), "estado": "ok"}), ahora)[0] is False
    assert a.puede_correr(BaseFalsa({"inicio": hace(30), "estado": "ok"}), ahora)[0] is True
    assert a.puede_correr(BaseFalsa({"inicio": hace(5), "estado": "en_curso"}), ahora)[0] is False
    assert a.puede_correr(BaseFalsa({"inicio": hace(40), "estado": "en_curso"}), ahora)[0] is True
    assert a.puede_correr(BaseFalsa({"inicio": hace(2), "estado": "error"}), ahora)[0] is True
