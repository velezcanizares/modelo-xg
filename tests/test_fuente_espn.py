"""RED de F1 de odd/tasks/fuente-espn.md (S3-S6): ESPN como fuente de Chile desde FECHA_CORTE_CHI = 2026-11-29.

Ubicación de la constante: esta prueba no fija el módulo de producción. Exige (a) una sola definición
``FECHA_CORTE_CHI =`` en los .py de producción (raíz, app/, supabase/) y (b) que ``actualizar`` y
``bajar_espn`` expongan el mismo objeto (``is``). Así sirve tanto si se define en actualizar.py como en un
módulo nuevo que ambos importan (bajar_espn no puede importar actualizar: hay import circular).

Sin red ni Supabase: los eventos ESPN salen del fixture ``eng_740897`` con nombres de equipos chilenos y
distintas fechas; la base es una falsa en memoria (``_BaseFalsa``) que aplica cada escritura y la registra.
Los scripts FBref se prueban con fakes de db_supabase y de FBrefChile (nunca se llega a la red).

Partidos de Chile usados (temporada 2026, fecha local de Santiago):
  A  2026-11-20  Colo-Colo 1-1 U. de Chile       en la base (FBref)          pre-corte
  E  2026-11-15  Everton 0-1 Cobresal            en la base (FBref)          pre-corte (sin planillas)
  D  2026-12-01  U. Católica 2-0 Ñublense        en la base (ESPN)           post-corte, ya cargado
  C  2026-11-08  Huachipato – Palestino          solo en ESPN                pre-corte: no se escribe
  X  2026-11-28  Ñublense – Huachipato           solo en ESPN (20:00 UTC)    pre-corte (borde): no se escribe
  Y  2026-11-29  Palestino – Cobresal            solo en ESPN (20:00 UTC)    post-corte (borde): se escribe
  N  2026-12-05  U. de Chile – Everton           solo en ESPN                post-corte: se escribe
Y 2025: P25 (U. de Chile – Huachipato, FBref) debe quedar intacta siempre.
"""
import copy
import json
import math
import re
import sys
import types
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import actualizar as a
import bajar_espn as be
import bajar_soccerdata as bs
import extraer_eventos_fbref as ex

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "app"))
import equipos_stats as eqs  # noqa: E402

FIX = RAIZ / "tests" / "fixtures" / "espn"
FBREF = RAIZ / "tests" / "fixtures" / "fbref"
CORTE = "2026-11-29"
MSG_S5 = ("Chile se carga desde ESPN desde el 2026-11-29 (FECHA_CORTE_CHI); "
          "este script quedó solo para consulta.")
ESPN_ENG = json.loads((FIX / "eng_740897.json").read_text(encoding="utf-8"))
TABLAS_DETALLE = ("eventos_partido", "estadisticas_equipo_partido", "jugadores_partido")


# ----------------------------------------------------------------------------- datos
def _evento_chi(eid, fecha_utc, local, visita):
    """Partido terminado de ESPN (copia del fixture inglés) con equipos chilenos."""
    ev = copy.deepcopy(ESPN_ENG["evento"])
    ev["id"], ev["date"] = str(eid), fecha_utc
    for c in ev["competitions"][0]["competitors"]:
        c["team"]["displayName"] = local if c["homeAway"] == "home" else visita
    return ev


def _eventos_chi():
    return [
        _evento_chi(1001, "2026-11-20T18:00Z", "Colo-Colo", "U. de Chile"),          # A
        _evento_chi(1003, "2026-11-08T18:00Z", "Huachipato", "Palestino"),           # C
        _evento_chi(1007, "2026-11-28T20:00Z", "Ñublense", "Huachipato"),            # X (borde pre)
        _evento_chi(1005, "2026-11-15T18:00Z", "Everton", "Cobresal"),               # E
        _evento_chi(1004, "2026-12-01T18:00Z", "U. Católica", "Ñublense"),           # D
        _evento_chi(1008, "2026-11-29T20:00Z", "Palestino", "Cobresal"),             # Y (borde post)
        _evento_chi(1006, "2026-12-05T18:00Z", "U. de Chile", "Everton"),            # N
    ]


def _mock_espn(monkeypatch, eventos):
    """Sin red: el calendario y los resúmenes salen de la lista dada."""
    res = {e["id"]: copy.deepcopy(ESPN_ENG["resumen"]) for e in eventos}
    monkeypatch.setattr(be, "eventos_temporada",
                        lambda liga, temporada, hilos=8: [copy.deepcopy(e) for e in eventos])
    monkeypatch.setattr(be, "resumenes",
                        lambda liga, evs, hilos=8: {e["id"]: res[e["id"]] for e in evs if e["id"] in res})


def _df(filas):
    return pd.DataFrame(filas)


def _partido(temporada, fecha, local, visita, gl, gv):
    return {"liga": "CHI", "temporada": temporada, "fecha": fecha, "local": local, "visita": visita,
            "goles_local": gl, "goles_visita": gv, "neutral": 0, "fin_partido": "F", "total_goles": gl + gv,
            "torneo": None, "fase": "regular"}


def _cal(temporada, fecha, local, visita, marcador, match_report):
    return {"liga": "CHI", "temporada": temporada, "wk": "1", "fecha": fecha, "local": local,
            "visita": visita, "marcador": marcador, "match_report": match_report, "torneo": None, "fase": "regular"}


def _ev(temporada, fecha, match_id, local, visita, equipo, tipo, minuto):
    return {"liga": "CHI", "temporada": temporada, "fecha": fecha, "match_id": match_id, "local": local,
            "visita": visita, "equipo": equipo, "jugador": "J", "tipo": tipo, "minuto": minuto,
            "minuto_extra": 0}


def _st(temporada, fecha, match_id, local, visita, equipo, condicion, posesion):
    return {"liga": "CHI", "temporada": temporada, "fecha": fecha, "match_id": match_id, "local": local,
            "visita": visita, "equipo": equipo, "condicion": condicion, "posesion": posesion}


def _jug(temporada, fecha, match_id, local, visita, equipo, jugador):
    return {"liga": "CHI", "temporada": temporada, "fecha": fecha, "match_id": match_id, "local": local,
            "visita": visita, "marcador": "x", "equipo": equipo, "condicion": "local", "jugador": jugador,
            "jugador_id": "", "titular": 1, "minutes": 90, "goals": 0, "assists": 0, "pens_made": 0,
            "pens_att": 0, "shots": 0, "shots_on_target": 0, "cards_yellow": 0, "cards_red": 0}


def _tablas_base():
    """Estado inicial de la base: FBref (hex) para A, E y P25; ESPN para D."""
    return {
        "partidos": _df([
            _partido(2026, "2026-11-20", "Colo-Colo", "U. de Chile", 1, 1),
            _partido(2026, "2026-11-15", "Everton", "Cobresal", 0, 1),
            _partido(2026, "2026-12-01", "U. Católica", "Ñublense", 2, 0),
            _partido(2025, "2025-03-08", "U. de Chile", "Huachipato", 2, 1),
        ]),
        "fbref_calendario": _df([
            _cal(2026, "2026-11-20", "Colo-Colo", "U. de Chile", "1–1", "https://fbref.com/en/matches/f0a1c0a1"),
            _cal(2026, "2026-11-15", "Everton", "Cobresal", "0–1", "https://fbref.com/en/matches/f0a1c0e5"),
            _cal(2026, "2026-12-01", "U. Católica", "Ñublense", "2–0",
                 "https://www.espn.com/soccer/match/_/gameId/1004"),
            _cal(2025, "2025-03-08", "U. de Chile", "Huachipato", "2–1", "https://fbref.com/en/matches/f0a1c0ff"),
        ]),
        "eventos_partido": _df([
            _ev(2026, "2026-11-20", "f0a1c0a1", "Colo-Colo", "U. de Chile", "Colo-Colo", "gol", 10),
            _ev(2026, "2026-11-20", "f0a1c0a1", "Colo-Colo", "U. de Chile", "U. de Chile", "gol", 50),
            _ev(2026, "2026-12-01", "espn_1004", "U. Católica", "Ñublense", "U. Católica", "gol", 20),
            _ev(2026, "2026-12-01", "espn_1004", "U. Católica", "Ñublense", "U. Católica", "gol", 70),
            _ev(2025, "2025-03-08", "f0a1c0ff", "U. de Chile", "Huachipato", "U. de Chile", "gol", 5),
        ]),
        "estadisticas_equipo_partido": _df([
            _st(2026, "2026-11-20", "f0a1c0a1", "Colo-Colo", "U. de Chile", "Colo-Colo", "local", 52),
            _st(2026, "2026-11-20", "f0a1c0a1", "Colo-Colo", "U. de Chile", "U. de Chile", "visita", 48),
            _st(2026, "2026-12-01", "espn_1004", "U. Católica", "Ñublense", "U. Católica", "local", 55),
            _st(2026, "2026-12-01", "espn_1004", "U. Católica", "Ñublense", "Ñublense", "visita", 45),
        ]),
        "jugadores_partido": _df([
            _jug(2026, "2026-11-20", "f0a1c0a1", "Colo-Colo", "U. de Chile", "Colo-Colo", "Jugador FB A1"),
            _jug(2026, "2026-11-20", "f0a1c0a1", "Colo-Colo", "U. de Chile", "U. de Chile", "Jugador FB A2"),
            _jug(2026, "2026-12-01", "espn_1004", "U. Católica", "Ñublense", "U. Católica", "Jugador ESPN D"),
        ]),
    }


# ----------------------------------------------------------------------------- base falsa
class _BaseFalsa:
    """Base en memoria con la interfaz de supabase/db_supabase.py. Aplica cada escritura y la registra."""

    def __init__(self, tablas):
        self.t = {k: v.copy() for k, v in tablas.items()}
        self.escrituras = []

    def _filas(self, tabla):
        return self.t.get(tabla, pd.DataFrame()).copy()

    @staticmethod
    def _mascara(df, filtros):
        m = pd.Series(True, index=df.index)
        for col, val in filtros.items():
            m &= (df[col] == val) if col in df.columns else pd.Series(False, index=df.index)
        return m

    def leer(self, tabla, orden=None, columnas="*", **filtros):
        df = self._filas(tabla)
        if len(df):
            df = df[self._mascara(df, filtros)]
        if columnas != "*":
            df = df[[c.strip() for c in columnas.split(",") if c.strip() in df.columns]]
        return df.reset_index(drop=True)

    def subir(self, tabla, df, conflicto=None, lote=500):
        self.escrituras.append(("subir", tabla, df.copy(), conflicto))
        actual = self._filas(tabla)
        if conflicto and len(df) and len(actual):
            claves = conflicto.split(",")
            llaves = {tuple(r) for r in df[claves].itertuples(index=False)}
            actual = actual[[tuple(r) not in llaves for r in actual[claves].itertuples(index=False)]]
        self.t[tabla] = pd.concat([actual, df], ignore_index=True)
        return len(df)

    def reemplazar(self, tabla, df, **filtros):
        self.escrituras.append(("reemplazar", tabla, df.copy(), dict(filtros)))
        actual = self._filas(tabla)
        if len(actual):
            actual = actual[~self._mascara(actual, filtros)]
        self.t[tabla] = pd.concat([actual, df], ignore_index=True)
        return len(df)

    def borrar(self, tabla, columna, valores, lote=200, **filtros):
        self.escrituras.append(("borrar", tabla, columna, list(valores), dict(filtros)))
        actual = self._filas(tabla)
        if len(actual):
            m = actual[columna].isin(list(valores)) & self._mascara(actual, filtros)
            actual = actual[~m]
        self.t[tabla] = actual

    def actualizar(self, tabla, valores, **filtros):
        self.escrituras.append(("actualizar", tabla, dict(valores), dict(filtros)))
        actual = self._filas(tabla)
        if not len(actual):
            return 0
        m = self._mascara(actual, filtros)
        for col, val in valores.items():
            actual.loc[m, col] = val
        self.t[tabla] = actual
        return int(m.sum())

    def insertar(self, tabla, fila):
        self.escrituras.append(("insertar", tabla, dict(fila)))
        return {"id": 7, **fila}

    def modulo(self):
        """Módulo ``db_supabase`` falso para sys.modules (lo importan bajar_espn y actualizar)."""
        m = types.ModuleType("db_supabase")
        for nombre in ("leer", "subir", "reemplazar", "borrar", "actualizar", "insertar"):
            setattr(m, nombre, getattr(self, nombre))
        m.configurado = lambda: True
        return m


def _norm(v):
    if v is None or v is pd.NA or (isinstance(v, float) and math.isnan(v)):
        return None
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def _filas(df):
    df = df.reindex(sorted(df.columns), axis=1)
    return sorted((tuple(_norm(v) for v in r) for r in df.itertuples(index=False)), key=str)


def _antes_del_corte(df, temporada=2026):
    m = (df["liga"] == "CHI") & (df["temporada"] == temporada) & (df["fecha"].astype(str) < CORTE)
    return _filas(df[m])


def _claves_post(df, temporada=2026):
    m = (df["liga"] == "CHI") & (df["temporada"] == temporada) & (df["fecha"].astype(str) >= CORTE)
    return {(r.fecha, r.local, r.visita) for r in df[m].itertuples()}


def _ids_post(df, temporada=2026):
    m = (df["liga"] == "CHI") & (df["temporada"] == temporada) & (df["fecha"].astype(str) >= CORTE)
    return set(df[m]["match_id"])


def _tipo(mid):
    return "espn" if str(mid).startswith("espn_") else "fbref"


def _una_sola_fuente(df, temporada=2026):
    """S4: en cada tabla de detalle, todas las filas de un partido tienen el mismo tipo de match_id."""
    m = (df["liga"] == "CHI") & (df["temporada"] == temporada)
    for (f, l, v), g in df[m].groupby(["fecha", "local", "visita"]):
        assert len({_tipo(x) for x in g["match_id"]}) == 1, (f, l, v, sorted(g["match_id"]))


# ----------------------------------------------------------------------------- fixtures
@pytest.fixture
def corrida_actualizar(monkeypatch):
    """actualizar_todo solo para CHI, con la base de _tablas_base() y los eventos de _eventos_chi()."""
    base = _tablas_base()
    db = _BaseFalsa(base)
    _mock_espn(monkeypatch, _eventos_chi())
    resultados = a.actualizar_todo(db, ["CHI"], origen="test", log=lambda *_: None, hoy=date(2026, 12, 5))
    return base, db.t, db.escrituras, resultados


@pytest.fixture
def corrida_bajar_chile(monkeypatch):
    """bajar_espn.main CHI 2026 (carga histórica) contra la misma base."""
    base = _tablas_base()
    db = _BaseFalsa(base)
    monkeypatch.setitem(sys.modules, "db_supabase", db.modulo())
    _mock_espn(monkeypatch, _eventos_chi())
    try:
        codigo = be.main(["CHI", "2026"])
    except SystemExit as e:  # hoy CHI está bloqueada: se reporta como código, para que fallen las aserciones
        codigo = e.code
    return base, db.t, codigo, db.escrituras


# ----------------------------------------------------------------------------- S3: constante única
def test_fecha_corte_chi_es_una_sola_constante_compartida():
    """S3: FECHA_CORTE_CHI = 2026-11-29 en un solo lugar; actualizar y bajar_espn usan ese mismo objeto."""
    assert hasattr(a, "FECHA_CORTE_CHI") and hasattr(be, "FECHA_CORTE_CHI")
    assert a.FECHA_CORTE_CHI is be.FECHA_CORTE_CHI
    assert str(a.FECHA_CORTE_CHI)[:10] == "2026-11-29"
    definiciones = []
    for carpeta in (RAIZ, RAIZ / "app", RAIZ / "supabase"):
        for f in carpeta.glob("*.py"):
            if re.search(r"^FECHA_CORTE_CHI\s*=", f.read_text(encoding="utf-8"), re.M):
                definiciones.append(f.name)
    assert len(definiciones) == 1, definiciones


# ----------------------------------------------------------------------------- S5: actualizar CHI
def test_actualizar_chile_no_toca_filas_anteriores_al_corte(corrida_actualizar):
    """S3/S5: partidos, calendario, eventos y estadísticas de Chile con fecha < corte quedan como estaban."""
    base, final, escrituras, resultados = corrida_actualizar
    assert all("error" not in r for r in resultados), resultados
    for tabla in ("partidos", "fbref_calendario", "eventos_partido", "estadisticas_equipo_partido"):
        assert _antes_del_corte(final[tabla]) == _antes_del_corte(base[tabla]), tabla
    # 2025 no se toca en ninguna tabla
    for tabla, df in base.items():
        otra = final[tabla]
        assert _filas(otra[otra["temporada"] == 2025]) == _filas(df[df["temporada"] == 2025]), tabla


def test_actualizar_chile_no_agrega_partidos_de_antes_del_corte(corrida_actualizar):
    """S3: C (2026-11-08) y X (2026-11-28, borde) existen solo en ESPN: no se suben."""
    _, final, _, _ = corrida_actualizar
    fechas = set(final["partidos"][final["partidos"]["temporada"] == 2026]["fecha"].astype(str))
    assert "2026-11-08" not in fechas and "2026-11-28" not in fechas
    assert not any(m in {"espn_1003", "espn_1007"} for t in TABLAS_DETALLE for m in final[t]["match_id"])


def test_actualizar_chile_sube_solo_espn_desde_el_corte(corrida_actualizar):
    """S3/S4: Y (2026-11-29, borde) y N (2026-12-05) se suben con match_id espn_; D ya estaba y no cambia."""
    base, final, _, _ = corrida_actualizar
    assert _claves_post(final["partidos"]) == {
        ("2026-11-29", "Palestino", "Cobresal"), ("2026-12-01", "U. Católica", "Ñublense"),
        ("2026-12-05", "U. de Chile", "Everton")}
    ids = _ids_post(final["eventos_partido"])
    assert {"espn_1008", "espn_1006"} <= ids and all(str(m).startswith("espn_") for m in ids)
    assert _filas(final["eventos_partido"][final["eventos_partido"]["match_id"] == "espn_1004"]) == \
        _filas(base["eventos_partido"][base["eventos_partido"]["match_id"] == "espn_1004"])


def test_actualizar_chile_una_sola_fuente_por_partido(corrida_actualizar):
    """S4: en cada tabla de detalle de Chile 2026, cada partido tiene un único tipo de match_id."""
    _, final, _, _ = corrida_actualizar
    for tabla in TABLAS_DETALLE:
        _una_sola_fuente(final[tabla])
    jug = final["jugadores_partido"]
    assert set(jug[jug["match_id"] == "f0a1c0a1"]["jugador"]) == {"Jugador FB A1", "Jugador FB A2"}


# ----------------------------------------------------------------------------- S5: bajar_espn CHI
def test_bajar_espn_chile_2026_no_queda_bloqueado(corrida_bajar_chile):
    """S5: bajar_espn ya no rechaza CHI (hoy sale con error de argumentos)."""
    _, _, codigo, _ = corrida_bajar_chile
    assert codigo == 0


def test_bajar_espn_chile_2026_partidos_y_detalle_solo_desde_el_corte(corrida_bajar_chile):
    """S3/S5: partidos, calendario, eventos y estadísticas: lo anterior al corte queda como estaba."""
    base, final, _, _ = corrida_bajar_chile
    for tabla in ("partidos", "fbref_calendario", "eventos_partido", "estadisticas_equipo_partido"):
        assert _antes_del_corte(final[tabla]) == _antes_del_corte(base[tabla]), tabla
    assert _claves_post(final["partidos"]) == {
        ("2026-11-29", "Palestino", "Cobresal"), ("2026-12-01", "U. Católica", "Ñublense"),
        ("2026-12-05", "U. de Chile", "Everton")}
    assert _claves_post(final["fbref_calendario"]) == _claves_post(final["partidos"])
    assert not any(m in {"espn_1003", "espn_1005", "espn_1007"}
                   for t in ("eventos_partido", "estadisticas_equipo_partido") for m in final[t]["match_id"])
    for tabla in ("eventos_partido", "estadisticas_equipo_partido"):
        assert all(str(m).startswith("espn_") for m in _ids_post(final[tabla]))


def test_bajar_espn_chile_2026_planillas_son_de_espn_en_toda_la_temporada(corrida_bajar_chile):
    """S3 excepción / S5: jugadores_partido de Chile 2026 viene entero de ESPN (también antes del corte),
    y la recarga borra las filas FBref de CHI 2026 (A tenía las suyas)."""
    base, final, _, _ = corrida_bajar_chile
    jug = final["jugadores_partido"]
    j26 = jug[(jug["liga"] == "CHI") & (jug["temporada"] == 2026)]
    assert len(j26) > 0
    assert all(str(m).startswith("espn_") for m in j26["match_id"]), sorted(set(j26["match_id"]))
    assert {"espn_1003", "espn_1005", "espn_1007"} <= set(j26["match_id"])  # antes del corte también
    assert "f0a1c0a1" not in set(jug["match_id"])
    _una_sola_fuente(jug)


def test_bajar_espn_chile_2025_no_escribe_nada(monkeypatch):
    """S5: la carga histórica de una temporada anterior al corte no escribe ninguna fila de Chile."""
    base = _tablas_base()
    db = _BaseFalsa(base)
    monkeypatch.setitem(sys.modules, "db_supabase", db.modulo())
    eventos = [_evento_chi(2501, "2025-06-01T18:00Z", "Colo-Colo", "Everton"),
               _evento_chi(2502, "2025-06-08T18:00Z", "Cobresal", "Palestino")]
    _mock_espn(monkeypatch, eventos)
    try:
        codigo = be.main(["CHI", "2025"])
    except SystemExit as e:
        codigo = e.code
    assert codigo == 0
    escritas = [e for e in db.escrituras if e[0] in ("subir", "reemplazar", "borrar", "actualizar")
                and e[1] != "equivalencia_equipos"]
    assert escritas == []
    for tabla, df in base.items():
        assert _filas(db.t[tabla]) == _filas(df), tabla


# ----------------------------------------------------------------------------- S5: scripts FBref
class _FBrefFalso:
    """Reemplazo de FBrefChile: si se llega a pedir algo a FBref, la prueba falla."""
    def __init__(self, *a, **k):
        raise AssertionError("no debe conectarse a FBref")


def _registrar_escrituras_bajar_soccerdata(monkeypatch):
    llamadas = []
    for nombre in ("reemplazar", "subir", "borrar", "actualizar", "insertar"):
        monkeypatch.setattr(bs.db_supabase, nombre, lambda *a, _n=nombre, **k: llamadas.append(_n))
    monkeypatch.setattr(bs.db_supabase, "configurado", lambda: True)
    return llamadas


def test_bajar_soccerdata_sin_probar_sale_con_1_y_no_escribe(monkeypatch, capsys):
    """S5: sin modo de consulta, termina con código 1, mensaje exacto y cero escrituras (ni FBref)."""
    llamadas = _registrar_escrituras_bajar_soccerdata(monkeypatch)
    monkeypatch.setattr(bs, "FBrefChile", _FBrefFalso)
    monkeypatch.setattr(sys, "argv", ["bajar_soccerdata.py"])
    with pytest.raises(SystemExit) as info:
        bs.main()
    salida = capsys.readouterr()
    assert info.value.code == 1
    assert MSG_S5 in salida.out + salida.err
    assert llamadas == []


def test_bajar_soccerdata_probar_sigue_funcionando_sin_escribir(monkeypatch, capsys):
    """S5: el modo de consulta (--probar) sigue leyendo el calendario y no escribe."""
    llamadas = _registrar_escrituras_bajar_soccerdata(monkeypatch)
    cal = pd.DataFrame({"date": ["2026-03-01"], "home_team": ["Colo-Colo"], "away_team": ["U. de Chile"],
                        "score": ["2–1"]},
                       index=pd.MultiIndex.from_tuples([("CHI-Primera Division", 2026)], names=["league", "season"]))

    class FBrefFake:
        def __init__(self, *a, **k):
            pass

        def read_schedule(self):
            return cal

    monkeypatch.setattr(bs, "FBrefChile", FBrefFake)
    monkeypatch.setattr(sys, "argv", ["bajar_soccerdata.py", "--probar"])
    assert bs.main() is None
    assert "Temporada 2026" in capsys.readouterr().out
    assert llamadas == []


def _db_extraer(monkeypatch, configurada):
    """db_supabase falso para extraer_eventos_fbref: registra escrituras; el catálogo sale de la semilla."""
    escrituras = []
    semilla = RAIZ / "equivalencia_equipos.csv"
    m = types.ModuleType("db_supabase")
    m.configurado = lambda: configurada
    m.leer = lambda tabla, orden=None, **k: pd.read_csv(semilla, encoding="utf-8")
    for nombre in ("reemplazar", "subir", "borrar", "actualizar", "insertar"):
        setattr(m, nombre, lambda *a, _n=nombre, **k: escrituras.append(_n))
    monkeypatch.setitem(sys.modules, "db_supabase", m)
    return escrituras


@pytest.mark.parametrize("configurada", [True, False])
def test_extraer_fbref_sin_simular_sale_con_1_y_no_escribe(monkeypatch, capsys, configurada):
    """S5: sin --simular, código 1, mensaje exacto y cero escrituras (con o sin credenciales)."""
    escrituras = _db_extraer(monkeypatch, configurada)
    codigo = ex.main(["--cache", str(FBREF)])
    salida = capsys.readouterr()
    assert codigo == 1
    assert MSG_S5 in salida.out + salida.err
    assert escrituras == []


def test_extraer_fbref_simular_sigue_funcionando_sin_escribir(monkeypatch, capsys):
    """S5: --simular sigue leyendo, validando y mostrando conteos; no escribe."""
    escrituras = _db_extraer(monkeypatch, configurada=True)
    codigo = ex.main(["--cache", str(FBREF), "--simular"])
    salida = capsys.readouterr().out
    assert codigo == 0
    assert "Simulación: no se escribió nada." in salida
    assert escrituras == []


# ----------------------------------------------------------------------------- S6: columnas sin dato ESPN
def test_centros_intercepciones_fueras_sin_dato_no_cuentan_como_cero():
    """S6: en filas ESPN, centros/intercepciones/fueras_de_juego quedan vacías (NaN), nunca 0; los promedios
    de equipos (equipos_stats.preparar_equipos) las dejan fuera. Alfa: centros [20, NaN] -> 20;
    intercepciones [NaN, NaN] -> NaN; fueras [2, 4] -> 3."""
    partidos = _df([
        {"temporada": 2026, "fecha": "2026-03-01", "local": "Alfa", "visita": "Beta", "goles_local": 1,
         "goles_visita": 0, "neutral": 0, "fin_partido": "F"},
        {"temporada": 2026, "fecha": "2026-03-08", "local": "Alfa", "visita": "Gama", "goles_local": 0,
         "goles_visita": 0, "neutral": 0, "fin_partido": "F"},
    ])
    cal = _df([
        {"temporada": 2026, "local": "Alfa", "visita": "Beta", "wk": "1", "arbitro": "Pérez"},
        {"temporada": 2026, "local": "Alfa", "visita": "Gama", "wk": "2", "arbitro": "Silva"},
    ])

    def st(fecha, visita, equipo, condicion, centros, interc, fuera):
        return {"temporada": 2026, "fecha": fecha, "local": "Alfa", "visita": visita, "equipo": equipo,
                "condicion": condicion, "posesion": 50, "faltas": 10, "corners": 5, "tiros": 10,
                "tiros_al_arco": 4, "centros": centros, "intercepciones": interc, "fueras_de_juego": fuera}

    nan = np.nan
    stats = _df([
        st("2026-03-01", "Beta", "Alfa", "local", 20, nan, 2),
        st("2026-03-01", "Beta", "Beta", "visita", nan, nan, 1),
        st("2026-03-08", "Gama", "Alfa", "local", nan, nan, 4),
        st("2026-03-08", "Gama", "Gama", "visita", 30, nan, 0),
    ])
    eventos = pd.DataFrame(columns=["temporada", "fecha", "local", "visita", "equipo", "tipo"])
    df = eqs.preparar_equipos(stats, eventos, partidos, cal)
    assert {"centros", "intercepciones", "fueras_de_juego"} <= set(df.columns)
    alfa = df[df["equipo"] == "Alfa"]
    assert alfa["centros"].isna().sum() == 1 and alfa["centros"].mean() == 20
    assert alfa["intercepciones"].isna().all() and pd.isna(alfa["intercepciones"].mean())
    assert alfa["fueras_de_juego"].mean() == 3


# ----------------------------------------------------------------------------- homologación de nombres (CHI)
def _eventos_chi_nombres_espn():
    """Partido post-corte con los nombres de ESPN («Universidad de Chile», «Everton CD»)."""
    return [_evento_chi(1006, "2026-12-05T18:00Z", "Universidad de Chile", "Everton CD")]


def _chi_escrito(db):
    """Escrituras que tocan Chile (todas, salvo lecturas): cualquier cosa que no sea solo lectura."""
    return [e for e in db.escrituras if e[0] in ("subir", "reemplazar", "borrar", "actualizar")
            and e[1] != "actualizaciones"]


def test_actualizar_chile_escribe_nombres_canonicos(monkeypatch):
    """Nombres de ESPN -> canónicos del catálogo en las 4 tablas de partido y en la planilla."""
    db = _BaseFalsa(_tablas_base())
    _mock_espn(monkeypatch, _eventos_chi_nombres_espn())
    res = a.actualizar_todo(db, ["CHI"], origen="test", log=lambda *_: None, hoy=date(2026, 12, 5))
    assert all("error" not in r for r in res), res
    canon = {"U. de Chile", "Everton"}
    for tabla in ("partidos", "fbref_calendario", "eventos_partido", "estadisticas_equipo_partido",
                  "jugadores_partido"):
        df = db.t[tabla]
        nuevas = df[(df["fecha"].astype(str) == "2026-12-05")]
        assert len(nuevas), tabla
        assert set(nuevas["local"]) == {"U. de Chile"} and set(nuevas["visita"]) == {"Everton"}, tabla
        if "equipo" in nuevas.columns:
            assert set(nuevas["equipo"]) <= canon, tabla
    assert not any("Universidad" in str(v) or "CD" in str(v)
                   for t in ("partidos", "eventos_partido") for v in db.t[t]["local"].tolist() + db.t[t]["visita"].tolist())


def test_actualizar_chile_equipo_desconocido_no_escribe_nada_de_chile(monkeypatch):
    base = _tablas_base()
    db = _BaseFalsa(base)
    ev = _eventos_chi_nombres_espn() + [_evento_chi(1009, "2026-12-06T18:00Z", "Club Fantasma", "Palestino")]
    _mock_espn(monkeypatch, ev)
    res = a.actualizar_todo(db, ["CHI"], origen="test", log=lambda *_: None, hoy=date(2026, 12, 5))
    assert len(res) == 1 and "Equipos sin equivalencia: ['Club Fantasma']" in res[0]["error"]
    assert _chi_escrito(db) == []
    for tabla, df in base.items():
        assert _filas(db.t[tabla]) == _filas(df), tabla


def test_actualizar_chile_partido_con_nombres_canonicos_iguales_se_actualiza_sin_duplicar(monkeypatch):
    base = _tablas_base()
    base["partidos"] = pd.concat([base["partidos"], _df([_partido(2026, "2026-12-05", "U. de Chile", "Everton", 9, 9)])],
                                 ignore_index=True)
    db = _BaseFalsa(base)
    _mock_espn(monkeypatch, _eventos_chi_nombres_espn())
    a.actualizar_todo(db, ["CHI"], origen="test", log=lambda *_: None, hoy=date(2026, 12, 5))
    p = db.t["partidos"]
    fila = p[(p["fecha"] == "2026-12-05") & (p["local"] == "U. de Chile") & (p["visita"] == "Everton")]
    assert len(fila) == 1
    assert (fila["goles_local"].iloc[0], fila["goles_visita"].iloc[0]) != (9, 9)  # quedó el de ESPN


def test_bajar_espn_chile_equipo_desconocido_no_escribe(monkeypatch):
    base = _tablas_base()
    db = _BaseFalsa(base)
    monkeypatch.setitem(sys.modules, "db_supabase", db.modulo())
    _mock_espn(monkeypatch, _eventos_chi_nombres_espn() + [_evento_chi(1009, "2026-12-06T18:00Z", "Club Fantasma", "Palestino")])
    assert be.main(["CHI", "2026"]) == 1
    assert [e for e in db.escrituras if e[0] != "insertar"] == []


def test_bajar_espn_chile_escribe_nombres_canonicos(monkeypatch):
    db = _BaseFalsa(_tablas_base())
    monkeypatch.setitem(sys.modules, "db_supabase", db.modulo())
    # carga completa (S8), con N (1006) bajo los nombres de ESPN
    _mock_espn(monkeypatch, [e for e in _eventos_chi() if e["id"] != "1006"] + _eventos_chi_nombres_espn())
    assert be.main(["CHI", "2026"]) == 0
    j = db.t["jugadores_partido"]
    j = j[j["match_id"] == "espn_1006"]
    assert len(j) and set(j["local"]) == {"U. de Chile"} and set(j["visita"]) == {"Everton"}
    assert set(j["equipo"]) <= {"U. de Chile", "Everton"}


# ----------------------------------------------------------------------------- S8: cargas incompletas
def test_corte_borde_medianoche_santiago():  # S3
    for utc, n in (("2026-11-29T02:59Z", 0), ("2026-11-29T03:00Z", 1)):
        p = be.leer_partido(_evento_chi(9001, utc, "Palestino", "Cobresal"), ESPN_ENG["resumen"], "CHI", 2026)
        assert len(be.recortar_chile(be.construir_tablas([p])[0], 2025)["partidos"]) == n


def _base_con_jornada_29_fbref():
    base = _tablas_base()

    def add(t, r):
        base[t] = pd.concat([base[t], _df([r])], ignore_index=True)

    add("partidos", _partido(2026, "2026-11-29", "Palestino", "Cobresal", 0, 0))
    add("fbref_calendario", _cal(2026, "2026-11-29", "Palestino", "Cobresal", "0–0",
                                 "https://fbref.com/en/matches/abcd0001"))
    add("eventos_partido", _ev(2026, "2026-11-29", "abcd0001", "Palestino", "Cobresal", "Palestino", "amarilla", 3))
    add("estadisticas_equipo_partido",
        _st(2026, "2026-11-29", "abcd0001", "Palestino", "Cobresal", "Palestino", "local", 50))
    add("jugadores_partido", _jug(2026, "2026-11-29", "abcd0001", "Palestino", "Cobresal", "Palestino", "FB P"))
    return base


def test_actualizar_reemplaza_fbref_de_jornada_29_sin_dos_fuentes(monkeypatch):  # S3, S4 (R3-001)
    base = _base_con_jornada_29_fbref()
    db = _BaseFalsa(base)
    _mock_espn(monkeypatch, _eventos_chi())
    a.actualizar_todo(db, ["CHI"], origen="t", log=lambda *_: None, hoy=date(2026, 12, 5))
    for t in TABLAS_DETALLE:
        d = db.t[t]
        assert set(d[d["fecha"] == "2026-11-29"]["match_id"]) == {"espn_1008"}
        _una_sola_fuente(d)
    for t in ("partidos", "fbref_calendario", "eventos_partido", "estadisticas_equipo_partido"):
        assert _antes_del_corte(db.t[t]) == _antes_del_corte(base[t])


def test_bajar_espn_reemplaza_fbref_de_jornada_29_sin_dos_fuentes(monkeypatch):  # S3, S4 (R3-001)
    base = _base_con_jornada_29_fbref()
    db = _BaseFalsa(base)
    monkeypatch.setitem(sys.modules, "db_supabase", db.modulo())
    _mock_espn(monkeypatch, _eventos_chi())
    assert be.main(["CHI", "2026"]) == 0
    for t in TABLAS_DETALLE:
        d = db.t[t]
        assert set(d[d["fecha"] == "2026-11-29"]["match_id"]) == {"espn_1008"}
        _una_sola_fuente(d)
    for t in ("partidos", "fbref_calendario", "eventos_partido", "estadisticas_equipo_partido"):
        assert _antes_del_corte(db.t[t]) == _antes_del_corte(base[t])


def test_bajar_espn_chile_es_idempotente(monkeypatch):  # S3, S4
    db = _BaseFalsa(_tablas_base())
    monkeypatch.setitem(sys.modules, "db_supabase", db.modulo())
    _mock_espn(monkeypatch, _eventos_chi())
    assert be.main(["CHI", "2026"]) == 0
    snap = {k: _filas(v) for k, v in db.t.items()}
    assert be.main(["CHI", "2026"]) == 0
    assert {k: _filas(v) for k, v in db.t.items()} == snap


def _escrituras(db):
    return [e for e in db.escrituras if e[0] != "insertar"]


def test_bajar_espn_chile_sin_un_partido_posterior_al_corte_no_escribe_nada(monkeypatch, capsys):  # S8 (R4-001)
    base = _tablas_base()
    db = _BaseFalsa(base)
    monkeypatch.setitem(sys.modules, "db_supabase", db.modulo())
    _mock_espn(monkeypatch, [e for e in _eventos_chi() if e["id"] != "1004"])  # falta D (2026-12-01)
    assert be.main(["CHI", "2026"]) == 1
    assert ("CHI 2026: no se escribe nada; ESPN no trajo 1 partidos que ya están en partidos: "
            "U. Católica–Ñublense (2026-12-01)") in capsys.readouterr().out
    assert _escrituras(db) == []
    assert {k: _filas(v) for k, v in db.t.items()} == {k: _filas(v) for k, v in base.items()}


def test_bajar_espn_chile_planilla_2026_que_espn_no_trae_se_conserva(monkeypatch):  # S3, S8 (L44)
    base = _tablas_base()
    db = _BaseFalsa(base)
    monkeypatch.setitem(sys.modules, "db_supabase", db.modulo())
    _mock_espn(monkeypatch, [e for e in _eventos_chi() if e["id"] != "1001"])  # falta A, con planilla FBref
    assert be.main(["CHI", "2026"]) == 0
    jug = db.t["jugadores_partido"]
    a = jug[(jug["fecha"] == "2026-11-20") & (jug["local"] == "Colo-Colo")]
    assert sorted(a["jugador"]) == ["Jugador FB A1", "Jugador FB A2"] and set(a["match_id"]) == {"f0a1c0a1"}
    otras = jug[(jug["temporada"] == 2026) & (jug["fecha"] != "2026-11-20")]
    assert len(otras) and all(str(m).startswith("espn_") for m in otras["match_id"])
    _una_sola_fuente(jug)


def test_bajar_espn_chile_partido_por_jugar_reprogramado_no_frena_la_carga(monkeypatch):  # S8 (L44)
    base = _tablas_base()
    fixture = _cal(2026, "2026-12-13", "Cobresal", "Palestino", None, None)
    base["fbref_calendario"] = pd.concat([base["fbref_calendario"], _df([fixture])], ignore_index=True)
    db = _BaseFalsa(base)
    monkeypatch.setitem(sys.modules, "db_supabase", db.modulo())
    _mock_espn(monkeypatch, _eventos_chi())  # ESPN no trae ese partido por jugar (reprogramado)
    assert be.main(["CHI", "2026"]) == 0
    cal = db.t["fbref_calendario"]
    assert not ((cal["fecha"] == "2026-12-13") & (cal["local"] == "Cobresal")).any()


def test_bajar_espn_chile_partido_jugado_que_falta_sigue_frenando(monkeypatch, capsys):  # S8
    base = _tablas_base()
    db = _BaseFalsa(base)
    monkeypatch.setitem(sys.modules, "db_supabase", db.modulo())
    _mock_espn(monkeypatch, [e for e in _eventos_chi() if e["id"] != "1004"])
    assert be.main(["CHI", "2026"]) == 1
    assert "ESPN no trajo 1 partidos que ya están en partidos: U. Católica–Ñublense (2026-12-01)" in capsys.readouterr().out
    assert _escrituras(db) == []


def test_bajar_espn_chile_descarga_vacia_con_datos_cargados_no_escribe_y_sale_con_1(monkeypatch, capsys):  # S8
    base = _tablas_base()
    db = _BaseFalsa(base)
    monkeypatch.setitem(sys.modules, "db_supabase", db.modulo())
    _mock_espn(monkeypatch, [])
    assert be.main(["CHI", "2026"]) == 1
    assert ("CHI 2026: no se escribe nada; ESPN no trajo 1 partidos que ya están en partidos: "
            "U. Católica–Ñublense (2026-12-01)") in capsys.readouterr().out
    assert _escrituras(db) == []


def test_bajar_espn_chile_mas_de_8_faltantes_lista_8_y_puntos_suspensivos(monkeypatch, capsys):  # S8
    base = _tablas_base()
    extra = _df([_partido(2026, f"2026-12-1{d}", "Everton", "Cobresal", 0, 0) for d in range(10)])
    base["partidos"] = pd.concat([base["partidos"], extra], ignore_index=True)
    db = _BaseFalsa(base)
    monkeypatch.setitem(sys.modules, "db_supabase", db.modulo())
    _mock_espn(monkeypatch, _eventos_chi())
    assert be.main(["CHI", "2026"]) == 1
    linea = next(l for l in capsys.readouterr().out.splitlines() if "ESPN no trajo" in l)
    assert "ESPN no trajo 10 partidos que ya están en partidos: " in linea
    assert linea.count("Everton–Cobresal") == 8 and linea.endswith(", …")
    assert _escrituras(db) == []


def test_bajar_espn_chile_marcador_vacio_cuenta_como_por_jugar(monkeypatch):  # S8 (aviso 1 de F4)
    base = _tablas_base()
    fixture = _cal(2026, "2026-12-13", "Cobresal", "Palestino", "", None)
    base["fbref_calendario"] = pd.concat([base["fbref_calendario"], _df([fixture])], ignore_index=True)
    db = _BaseFalsa(base)
    monkeypatch.setitem(sys.modules, "db_supabase", db.modulo())
    _mock_espn(monkeypatch, _eventos_chi())
    assert be.main(["CHI", "2026"]) == 0
