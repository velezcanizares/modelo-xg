"""S5 de odd/tasks/homologacion-equipos.md (T2): homologar al escribir, sin red ni Supabase.

La base (db_supabase) y soccerdata se inyectan como módulos falsos en sys.modules. El fake
registra cada leer/subir/reemplazar; las pruebas miran esas llamadas, no almacenamiento interno.
"""
import importlib
import shutil
import sys
import types
from pathlib import Path

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parent.parent
SEMILLA = RAIZ / "equivalencia_equipos.csv"

# Los 11 nombres crudos que hoy hay en la base (S7)
CRUDOS = ["CD Limache", "D. Concepción", "Dep. Copiapó", "Deportes Concepción", "Iquique",
          "La Serena", "U Concepción", "Univ. de Chile", "Universidad Católica",
          "Universidad de Chile", "Universidad de Concepción"]

# Canónico esperado de cada nombre crudo (S7), escrito a mano para no depender de equipos.normalizar
ESPERADO = {
    "CD Limache": "Deportes Limache",
    "D. Concepción": "Deportes Concepción",
    "Dep. Copiapó": "Deportes Copiapó",
    "Deportes Concepción": "Deportes Concepción",
    "Iquique": "Deportes Iquique",
    "La Serena": "Deportes La Serena",
    "U Concepción": "U. de Concepción",
    "Univ. de Chile": "U. de Chile",
    "Universidad Católica": "U. Católica",
    "Universidad de Chile": "U. de Chile",
    "Universidad de Concepción": "U. de Concepción",
}

FBREF_COLS = ["Wk", "Day", "Date", "Time", "Home", "Score", "Away", "Attendance", "Venue",
              "Referee", "Match Report", "Notes"]

JUGADORES_COLS = ["temporada", "fecha", "local", "visita", "marcador", "match_id", "equipo",
                  "condicion", "jugador", "jugador_id", "titular", "posicion", "edad", "minutes",
                  "goals", "assists", "pens_made", "pens_att", "shots", "shots_on_target",
                  "cards_yellow", "cards_red", "xg", "npxg", "xg_assist"]


# ---------------------------------------------------------------- fakes

def _seed():
    d = pd.read_csv(SEMILLA, encoding="utf-8")
    return d


@pytest.fixture
def seed_dict():
    return dict(zip(_seed()["nombre_fuente"], _seed()["nombre"]))


@pytest.fixture
def db_falsa(monkeypatch):
    """Módulo db_supabase falso. llamadas: lista de dicts {op, tabla, df, conflicto, filtros}."""
    modulo = types.ModuleType("db_supabase")
    modulo.llamadas = []
    seed = _seed()

    def leer(tabla, orden=None, **filtros):
        modulo.llamadas.append({"op": "leer", "tabla": tabla, "filtros": filtros})
        if tabla == "equivalencia_equipos":
            return seed.copy()
        return pd.DataFrame()

    def subir(tabla, df, conflicto=None, lote=500):
        modulo.llamadas.append({"op": "subir", "tabla": tabla, "df": df.copy(),
                                "conflicto": conflicto})
        return len(df)

    def reemplazar(tabla, df, **filtros):
        modulo.llamadas.append({"op": "reemplazar", "tabla": tabla, "df": df.copy(),
                                "filtros": filtros})
        return len(df)

    modulo.leer = leer
    modulo.subir = subir
    modulo.reemplazar = reemplazar
    modulo.configurado = lambda: True

    def cliente():
        raise AssertionError("las pruebas no deben usar la red")

    modulo.cliente = cliente
    monkeypatch.setitem(sys.modules, "db_supabase", modulo)
    return modulo


@pytest.fixture
def soccerdata_falsa(monkeypatch):
    """Módulo soccerdata falso: _config.LEAGUE_DICT y la clase FBref (subclasificada en el código)."""
    sd = types.ModuleType("soccerdata")
    cfg = types.ModuleType("soccerdata._config")
    cfg.LEAGUE_DICT = {}
    sd._config = cfg

    class FBref:
        def __init__(self, *a, **k):
            raise AssertionError("sin red")

    sd.FBref = FBref
    monkeypatch.setitem(sys.modules, "soccerdata", sd)
    monkeypatch.setitem(sys.modules, "soccerdata._config", cfg)
    return sd


def _limpiar_modulos_propios(monkeypatch):
    # Se fuerza reimportar para que tomen los fakes de este test
    for nombre in ("cargar_supabase", "bajar_soccerdata", "completar_base_chile", "equipos"):
        monkeypatch.delitem(sys.modules, nombre, raising=False)


@pytest.fixture
def cargar(db_falsa, monkeypatch):
    _limpiar_modulos_propios(monkeypatch)
    return importlib.import_module("cargar_supabase")


@pytest.fixture
def bajar(db_falsa, soccerdata_falsa, monkeypatch):
    _limpiar_modulos_propios(monkeypatch)
    return importlib.import_module("bajar_soccerdata")


@pytest.fixture
def base_tmp(tmp_path, monkeypatch, cargar):
    """Copia mínima de la carpeta Modelo XG con fixtures; apunta cargar_supabase a ella."""
    base = tmp_path / "Modelo XG"
    (base / "fuentes").mkdir(parents=True)
    shutil.copy(SEMILLA, base / "equivalencia_equipos.csv")
    pd.DataFrame([
        {"temporada": 2025, "fecha": "2025-01-30", "local": "Univ. de Chile", "visita": "Audax Italiano",
         "goles_local": 0, "goles_visita": 0, "neutral": 0, "fin_partido": "F", "total_goles": 0},
    ]).to_csv(base / "resultados_chile.csv", index=False)
    pd.DataFrame([
        {"Wk": 1.0, "Day": "Fri", "Date": "2025-01-30", "Time": "20:00", "Home": "Univ. de Chile",
         "Score": "0–0", "Away": "Audax Italiano", "Attendance": None, "Venue": "Estadio Nacional",
         "Referee": None, "Match Report": None, "Notes": None},
        {"Wk": 2.0, "Day": "Sat", "Date": "2025-02-07", "Time": "18:00", "Home": "CD Limache",
         "Score": "2–1", "Away": "Universidad de Concepción", "Attendance": 1500.0, "Venue": "Limache",
         "Referee": None, "Match Report": None, "Notes": None},
    ], columns=FBREF_COLS).to_csv(base / "fuentes" / "fbref_chile_2025.csv", index=False)
    pd.DataFrame([
        {"temporada": 2025, "fecha": "2025-01-30", "local": "Univ. de Chile", "visita": "Audax Italiano",
         "marcador": "0–0", "match_id": "abc", "equipo": "Univ. de Chile", "condicion": "local",
         "jugador": "Jugador Uno", "jugador_id": None, "titular": 1, "posicion": "MF", "edad": "25-100",
         "minutes": 90, "goals": 0, "assists": 0, "pens_made": 0, "pens_att": 0, "shots": 1,
         "shots_on_target": 0, "cards_yellow": 0, "cards_red": 0, "xg": 0.1, "npxg": 0.1,
         "xg_assist": 0.0},
    ], columns=JUGADORES_COLS).to_csv(base / "fuentes" / "fbref_jugadores_partido.csv", index=False)
    inexistente = tmp_path / "no_existe"
    monkeypatch.setattr(cargar, "BASE", base)
    monkeypatch.setattr(cargar, "INICIALES", inexistente)
    return base


def _escrituras(db):
    return [c for c in db.llamadas if c["op"] in ("subir", "reemplazar")]


def _calendario_fbref(local, visita, wk=1.0):
    return pd.DataFrame([{"Wk": wk, "Day": "Fri", "Date": "2026-01-30", "Time": "20:00",
                          "Home": local, "Score": "1–0", "Away": visita, "Attendance": None,
                          "Venue": None, "Referee": None, "Match Report": None, "Notes": None}],
                        columns=FBREF_COLS)


# ---------------------------------------------------------------- cargar_supabase.tabla_calendario

def test_tabla_calendario_homologa_local_y_visita(cargar, seed_dict):
    f = _calendario_fbref("Univ. de Chile", "CD Limache")
    salida = cargar.tabla_calendario(f, 2026, seed_dict)
    assert salida.loc[0, "local"] == "U. de Chile"
    assert salida.loc[0, "visita"] == "Deportes Limache"


@pytest.mark.parametrize("crudo", CRUDOS)
def test_tabla_calendario_cada_nombre_crudo_queda_canonico(cargar, seed_dict, crudo):
    f = _calendario_fbref(crudo, "Audax Italiano")
    salida = cargar.tabla_calendario(f, 2026, seed_dict)
    assert salida.loc[0, "local"] == ESPERADO[crudo]
    assert salida.loc[0, "visita"] == "Audax Italiano"


def test_tabla_calendario_conserva_columnas_y_wk_entero(cargar, seed_dict):
    # Wk llega como float (1.0) desde pandas; debe salir como "1", sin ".0"
    f = pd.concat([_calendario_fbref("Univ. de Chile", "Audax Italiano", wk=1.0),
                   _calendario_fbref("CD Limache", "Universidad de Concepción", wk=2.0)],
                  ignore_index=True)
    salida = cargar.tabla_calendario(f, 2026, seed_dict)
    assert list(salida.columns[:8]) == ["temporada", "wk", "dia", "fecha", "hora", "local",
                                        "marcador", "visita"]
    assert salida["wk"].tolist() == ["1", "2"]
    assert salida["temporada"].tolist() == [2026, 2026]


# ---------------------------------------------------------------- cargar_supabase.homologar_jugadores

def test_homologar_jugadores_local_visita_y_equipo_canonicos(cargar, seed_dict):
    df = pd.DataFrame([{"local": "Univ. de Chile", "visita": "CD Limache", "equipo": "CD Limache"},
                       {"local": "Dep. Copiapó", "visita": "Iquique", "equipo": "Iquique"}])
    salida = cargar.homologar_jugadores(df, seed_dict)
    assert salida["local"].tolist() == ["U. de Chile", seed_dict["Dep. Copiapó"]]
    assert salida["visita"].tolist() == ["Deportes Limache", seed_dict["Iquique"]]
    assert salida["equipo"].tolist() == ["Deportes Limache", seed_dict["Iquique"]]


# ---------------------------------------------------------------- cargar_supabase.main (orden y escritura)

def test_main_primera_escritura_es_la_semilla_completa(cargar, db_falsa, base_tmp):
    cargar.main()
    escrituras = _escrituras(db_falsa)
    primera = escrituras[0]
    assert primera["op"] == "subir"
    assert primera["tabla"] == "equivalencia_equipos"
    assert primera["conflicto"] == "nombre_fuente"
    assert len(primera["df"]) == len(_seed())


def test_main_solo_escribe_nombres_canonicos(cargar, db_falsa, base_tmp, seed_dict):
    cargar.main()
    canonicos = set(seed_dict.values())
    for c in _escrituras(db_falsa):
        if c["tabla"] == "equivalencia_equipos":
            continue
        for col in ("local", "visita", "equipo"):
            if col in c["df"].columns:
                no_canon = set(c["df"][col].dropna()) - canonicos
                assert not no_canon, f"{c['tabla']}.{col} con nombres no canónicos: {no_canon}"


def test_main_calendario_y_partidos_reciben_nombres_canonicos(cargar, db_falsa, base_tmp):
    cargar.main()
    cal = [c for c in _escrituras(db_falsa) if c["tabla"] == "fbref_calendario"]
    assert cal, "debe escribir fbref_calendario"
    df = cal[0]["df"]
    assert df["local"].tolist() == ["U. de Chile", "Deportes Limache"]
    assert df["visita"].tolist() == ["Audax Italiano", "U. de Concepción"]
    partidos = [c for c in _escrituras(db_falsa) if c["tabla"] == "partidos"]
    assert partidos and partidos[0]["df"]["local"].tolist() == ["U. de Chile"]


def test_main_jugadores_partido_recibe_local_visita_equipo_canonicos(cargar, db_falsa, base_tmp):
    cargar.main()
    jug = [c for c in _escrituras(db_falsa) if c["tabla"] == "jugadores_partido"]
    assert jug, "debe escribir jugadores_partido"
    df = jug[0]["df"]
    assert df["local"].tolist() == ["U. de Chile"]
    assert df["visita"].tolist() == ["Audax Italiano"]
    assert df["equipo"].tolist() == ["U. de Chile"]


# ---------------------------------------------------------------- S5: validación previa a toda escritura

def test_main_equipo_sin_equivalencia_sale_con_codigo_1_sin_escribir(cargar, db_falsa, base_tmp,
                                                                     capsys):
    # Se agrega un calendario con un equipo que no está en el catálogo
    pd.DataFrame([_calendario_fbref("Equipo Inventado", "Audax Italiano").iloc[0].to_dict()],
                 columns=FBREF_COLS).to_csv(base_tmp / "fuentes" / "fbref_chile_2025.csv", index=False)
    with pytest.raises(SystemExit) as salida:
        cargar.main()
    assert salida.value.code == 1
    texto = capsys.readouterr()
    assert "Equipos sin equivalencia: ['Equipo Inventado']" in texto.out + texto.err
    assert _escrituras(db_falsa) == [], "no debe haber ninguna escritura en Supabase"


def test_main_valida_todas_las_temporadas_antes_de_escribir(cargar, db_falsa, base_tmp):
    # 2025 está bien; el error está en 2024, la última temporada que se procesa
    pd.DataFrame([_calendario_fbref("Equipo Inventado", "Audax Italiano").iloc[0].to_dict()],
                 columns=FBREF_COLS).to_csv(base_tmp / "fuentes" / "fbref_chile_2024.csv", index=False)
    with pytest.raises(SystemExit) as salida:
        cargar.main()
    assert salida.value.code == 1
    assert _escrituras(db_falsa) == []


# ---------------------------------------------------------------- bajar_soccerdata (S5, sin red)

def test_bajar_cargar_catalogo_lee_la_base(bajar, db_falsa, seed_dict):
    catalogo = bajar.cargar_catalogo()
    assert {"op": "leer", "tabla": "equivalencia_equipos", "filtros": {}} in db_falsa.llamadas
    assert catalogo["Univ. de Chile"] == "U. de Chile"


def test_bajar_validar_y_homologar_devuelve_canonicos(bajar, seed_dict):
    cal = [_calendario_fbref("Univ. de Chile", "CD Limache"),
           _calendario_fbref("Universidad de Concepción", "Iquique", wk=2.0)]
    salida = bajar.validar_y_homologar(cal, seed_dict)
    assert len(salida) == 2
    assert salida[0]["Home"].tolist() == ["U. de Chile"]
    assert salida[0]["Away"].tolist() == ["Deportes Limache"]
    assert salida[1]["Home"].tolist() == ["U. de Concepción"]
    assert salida[1]["Away"].tolist() == [seed_dict["Iquique"]]
    # columnas de formato FBref intactas
    assert list(salida[0].columns) == FBREF_COLS


def test_bajar_validar_y_homologar_error_exacto_y_entrada_intacta(bajar, eq, seed_dict):
    buenos = _calendario_fbref("Univ. de Chile", "Audax Italiano")
    malos = _calendario_fbref("Equipo Inventado", "Audax Italiano")
    cal = [buenos, malos]
    antes = [c.copy() for c in cal]
    with pytest.raises(eq.EquipoSinEquivalencia) as exc:
        bajar.validar_y_homologar(cal, seed_dict)
    assert str(exc.value) == "Equipos sin equivalencia: ['Equipo Inventado']"
    for a, b in zip(antes, cal):
        pd.testing.assert_frame_equal(a, b)


def test_bajar_jugadores_homologados_local_visita_equipo(bajar, seed_dict):
    df = pd.DataFrame([{"local": "Univ. de Chile", "visita": "CD Limache", "equipo": "Univ. de Chile"}])
    salida = bajar.jugadores_homologados(df, seed_dict)
    assert salida.loc[0, "local"] == "U. de Chile"
    assert salida.loc[0, "visita"] == "Deportes Limache"
    assert salida.loc[0, "equipo"] == "U. de Chile"


# ---------------------------------------------------------------- fuente-espn S9: Chile desde el corte es de ESPN

def test_main_no_toca_chile_desde_el_corte_ni_calendario_ni_planillas_2026(cargar, db_falsa, base_tmp, capsys):
    fuentes = base_tmp / "fuentes"
    pd.DataFrame([
        {"temporada": 2025, "fecha": "2025-01-30", "local": "Univ. de Chile", "visita": "Audax Italiano",
         "goles_local": 0, "goles_visita": 0, "neutral": 0, "fin_partido": "F", "total_goles": 0},
        {"temporada": 2026, "fecha": "2026-11-28", "local": "Audax Italiano", "visita": "Univ. de Chile",
         "goles_local": 1, "goles_visita": 0, "neutral": 0, "fin_partido": "F", "total_goles": 1},
        {"temporada": 2026, "fecha": "2026-11-29", "local": "Univ. de Chile", "visita": "Audax Italiano",
         "goles_local": 2, "goles_visita": 0, "neutral": 0, "fin_partido": "F", "total_goles": 2},
    ]).to_csv(base_tmp / "resultados_chile.csv", index=False)
    cal26 = _calendario_fbref("Univ. de Chile", "Audax Italiano")
    cal26["Date"] = "2026-11-29"
    cal26.to_csv(fuentes / "fbref_chile_2026.csv", index=False)
    j = pd.read_csv(fuentes / "fbref_jugadores_partido.csv")
    j26 = j.copy()
    j26["temporada"], j26["fecha"] = 2026, "2026-11-28"
    pd.concat([j, j26]).to_csv(fuentes / "fbref_jugadores_partido.csv", index=False)

    cargar.main()

    esc = _escrituras(db_falsa)
    partidos = pd.concat([c["df"] for c in esc if c["tabla"] == "partidos"])
    assert sorted(partidos["fecha"]) == ["2025-01-30", "2026-11-28"]
    cal = [c for c in esc if c["tabla"] == "fbref_calendario"]
    assert [c["filtros"]["temporada"] for c in cal] == [2025]
    jug = [c for c in esc if c["tabla"] == "jugadores_partido"]
    assert [c["filtros"]["temporada"] for c in jug] == [2025]
    assert ("  Chile desde el 2026-11-29 es de ESPN (FECHA_CORTE_CHI): se omiten 1 partidos, "
            "el calendario 2026 y las planillas 2026") in capsys.readouterr().out
