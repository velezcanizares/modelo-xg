"""S16 de odd/tasks/app-estadisticas.md (E4): extracción de eventos y estadísticas desde páginas FBref.

Las páginas son sintéticas (tests/fixtures/fbref/). Sin red ni Supabase: db_supabase se inyecta
como módulo falso en sys.modules y el catálogo sale de la semilla CSV. Los scratch van en tmp_path.
"""
import copy
import sys
import types
from pathlib import Path

import pandas as pd
import pytest

import equipos
import extraer_eventos_fbref as ex

RAIZ = Path(__file__).resolve().parent.parent
FIXTURES = RAIZ / "tests" / "fixtures" / "fbref"
SEMILLA = RAIZ / "equivalencia_equipos.csv"

A = "f0a1c001"  # 2025-03-08 Universidad de Chile 2-1 Huachipato (goles, penal, roja, segunda amarilla, nominal de tiempo extra)
B = "f0a1c002"  # 2024-08-17 Cobresal 2-1 Universidad de Chile (penal, gol en contra; team_stats_extra dentro de comentario)
C = "f0a1c003"  # 2025-04-26 Everton 2-0 Palestino (marcador no coincide con eventos: inconsistente)


def _html(match_id):
    return (FIXTURES / f"match_{match_id}.html").read_text(encoding="utf-8")


def _partido(match_id):
    return ex.leer_partido(_html(match_id), match_id)


def _ev(p):
    """Eventos como tuplas comparables, sin depender del orden de la página."""
    return sorted(
        (e["equipo"], e["jugador"], e["tipo"], e["minuto"], e["minuto_extra"]) for e in p["eventos"]
    )


CAMPOS = ("posesion", "faltas", "corners", "centros", "intercepciones",
          "fueras_de_juego", "tiros", "tiros_al_arco", "atajadas")


def _stat(p, equipo):
    return next(s for s in p["estadisticas"] if s["equipo"] == equipo)


# --------------------------------------------------------------------------- parse_minuto


@pytest.mark.parametrize(
    "texto, esperado",
    [("10’", (10, 0)), ("45+1’", (45, 1)), ("90+4’", (90, 4)), ("1’", (1, 0))],
)
def test_parse_minuto_valido(texto, esperado):
    assert ex.parse_minuto(texto) == esperado


@pytest.mark.parametrize("texto", ["", "abc", "’", "45+’", "+3’"])
def test_parse_minuto_invalido_lanza_valueerror(texto):
    with pytest.raises(ValueError):
        ex.parse_minuto(texto)


# --------------------------------------------------------------------------- leer_partido


def test_leer_partido_cabecera_y_marcador_de_la_pagina():
    p = _partido(A)
    assert p["match_id"] == A
    assert p["fecha"] == "2025-03-08"
    assert p["local"] == "Universidad de Chile"
    assert p["visita"] == "Huachipato"
    assert (p["goles_local"], p["goles_visita"]) == (2, 1)


def test_leer_partido_eventos_sin_sustituciones_y_con_minuto_extra():
    p = _partido(A)
    assert _ev(p) == sorted([
        ("Universidad de Chile", "Lucas Ortiz", "gol", 10, 0),
        ("Huachipato", "Tomás Vega", "amarilla", 32, 0),
        ("Huachipato", "Diego Ramos", "penal", 45, 1),
        ("Universidad de Chile", "Matías Soto", "amarilla", 67, 0),
        ("Universidad de Chile", "Benjamín Ferrer", "roja", 78, 0),
        ("Huachipato", "Felipe Araya", "segunda_amarilla", 90, 2),
        ("Universidad de Chile", "Ignacio Mora", "gol", 90, 4),
    ])
    assert all(isinstance(e["minuto"], int) and isinstance(e["minuto_extra"], int) for e in p["eventos"])
    assert {e["tipo"] for e in p["eventos"]} <= {"gol", "gol_en_contra", "penal", "amarilla", "segunda_amarilla", "roja"}


def test_leer_partido_gol_en_contra_lo_suma_el_equipo_beneficiado():
    """En FBref el evento viene en el lado (a/b) del equipo que suma; el logo muestra al jugador."""
    p = _partido(B)
    assert p["local"] == "Cobresal" and p["visita"] == "Universidad de Chile"
    assert (p["goles_local"], p["goles_visita"]) == (2, 1)
    assert _ev(p) == sorted([
        ("Cobresal", "Ángel Robles", "penal", 23, 0),
        ("Universidad de Chile", "Sebastián Lara", "gol", 51, 0),
        ("Cobresal", "Gonzalo Pino", "gol_en_contra", 69, 0),
    ])


def test_leer_partido_estadisticas_dos_equipos_con_condicion():
    p = _partido(A)
    assert len(p["estadisticas"]) == 2
    loc = _stat(p, "Universidad de Chile")
    vis = _stat(p, "Huachipato")
    assert loc["condicion"] == "local" and vis["condicion"] == "visita"
    assert {k: loc[k] for k in CAMPOS} == {
        "posesion": 58, "faltas": 11, "corners": 5, "centros": 12, "intercepciones": 9,
        "fueras_de_juego": 2, "tiros": 15, "tiros_al_arco": 6, "atajadas": 3,
    }
    assert {k: vis[k] for k in CAMPOS} == {
        "posesion": 42, "faltas": 14, "corners": 3, "centros": 18, "intercepciones": 13,
        "fueras_de_juego": 1, "tiros": 9, "tiros_al_arco": 4, "atajadas": 4,
    }


def test_leer_partido_lee_tablas_dentro_de_comentarios_html():
    p = _partido(B)
    cob = _stat(p, "Cobresal")
    uch = _stat(p, "Universidad de Chile")
    assert (cob["faltas"], cob["corners"], cob["centros"], cob["intercepciones"], cob["fueras_de_juego"]) == (12, 7, 15, 11, 1)
    assert (uch["faltas"], uch["corners"], uch["centros"], uch["intercepciones"], uch["fueras_de_juego"]) == (10, 4, 9, 14, 3)
    assert (cob["posesion"], cob["tiros"], cob["tiros_al_arco"], cob["atajadas"]) == (52, 11, 5, 1)
    assert (uch["posesion"], uch["tiros"], uch["tiros_al_arco"], uch["atajadas"]) == (48, 8, 2, 4)


def test_leer_partido_sin_team_stats_extra_deja_none():
    p = _partido(C)
    for s in p["estadisticas"]:
        for campo in ("faltas", "corners", "centros", "intercepciones", "fueras_de_juego"):
            assert s[campo] is None
    assert _stat(p, "Everton")["posesion"] == 61
    assert _stat(p, "Everton")["tiros_al_arco"] == 4
    assert _stat(p, "Palestino")["atajadas"] == 3


# --------------------------------------------------------------------------- es_consistente


def test_es_consistente_true_cuando_eventos_cuadran_con_marcador():
    assert ex.es_consistente(_partido(A)) is True
    assert ex.es_consistente(_partido(B)) is True


def test_es_consistente_false_cuando_el_marcador_no_coincide():
    p = _partido(C)  # marcador 2-0, eventos muestran un solo gol
    assert ex.es_consistente(p) is False


def test_es_consistente_cuenta_el_gol_en_contra_para_el_beneficiado():
    p = _partido(B)
    p2 = copy.deepcopy(p)
    p2["goles_local"] = 1  # el gol en contra debe contar para Cobresal, así que deja de cuadrar
    assert ex.es_consistente(p2) is False


# --------------------------------------------------------------------------- construir_tablas


@pytest.fixture
def equivalencias():
    d = pd.read_csv(SEMILLA, encoding="utf-8")
    return dict(zip(d["nombre_fuente"], d["nombre"]))


def test_construir_tablas_homologa_temporada_y_excluye_inconsistentes(equivalencias):
    partidos = [_partido(A), _partido(B), _partido(C)]
    eventos_df, est_df, inconsistentes = ex.construir_tablas(partidos, equivalencias)

    assert inconsistentes == [C]
    assert set(eventos_df["match_id"]) == {A, B}
    assert set(est_df["match_id"]) == {A, B}

    assert {"temporada", "fecha", "match_id", "local", "visita", "equipo", "jugador", "tipo", "minuto", "minuto_extra"} <= set(eventos_df.columns)
    assert {"temporada", "match_id", "equipo", "condicion", "posesion", "faltas", "corners", "centros",
            "intercepciones", "fueras_de_juego", "tiros", "tiros_al_arco", "atajadas"} <= set(est_df.columns)

    fila_a = eventos_df[eventos_df["match_id"] == A]
    assert set(fila_a["temporada"]) == {2025}
    assert set(fila_a["local"]) == {"U. de Chile"}
    assert set(fila_a["visita"]) == {"Huachipato"}
    assert set(fila_a["equipo"]) == {"U. de Chile", "Huachipato"}

    fila_b = eventos_df[eventos_df["match_id"] == B]
    assert set(fila_b["temporada"]) == {2024}
    gol_contra = fila_b[fila_b["tipo"] == "gol_en_contra"]
    assert len(gol_contra) == 1
    assert gol_contra.iloc[0]["equipo"] == "Cobresal"
    assert gol_contra.iloc[0]["jugador"] == "Gonzalo Pino"

    assert set(est_df["temporada"]) == {2024, 2025}
    assert set(est_df.loc[est_df["match_id"] == B, "temporada"]) == {2024}


def test_construir_tablas_cuenta_filas_esperadas(equivalencias):
    eventos_df, est_df, inconsistentes = ex.construir_tablas([_partido(A), _partido(B), _partido(C)], equivalencias)
    assert len(eventos_df) == 7 + 3   # A: siete eventos, B: tres; C queda fuera
    assert len(est_df) == 2 + 2       # una fila por equipo y partido consistente
    assert inconsistentes == [C]


def test_construir_tablas_no_muta_la_entrada(equivalencias):
    partidos = [_partido(A), _partido(B), _partido(C)]
    antes = copy.deepcopy(partidos)
    ex.construir_tablas(partidos, equivalencias)
    assert partidos == antes


def test_construir_tablas_temporada_usa_armar_base_chile(equivalencias):
    """Antes del 15 de marzo de 2021 la temporada cuenta como 2020 (armar_base_chile.temporada)."""
    p = _partido(B)
    p["fecha"] = "2021-02-10"
    eventos_df, _, _ = ex.construir_tablas([p], equivalencias)
    assert set(eventos_df["temporada"]) == {2020}


def test_construir_tablas_equipo_sin_equivalencia_aborta_con_mensaje_exacto(equivalencias):
    p = _partido(A)
    p["visita"] = "Club Fantasma"
    for e in p["eventos"]:
        if e["equipo"] == "Huachipato":
            e["equipo"] = "Club Fantasma"
    for s in p["estadisticas"]:
        if s["equipo"] == "Huachipato":
            s["equipo"] = "Club Fantasma"
    with pytest.raises(equipos.EquipoSinEquivalencia) as info:
        ex.construir_tablas([p], equivalencias)
    assert str(info.value) == "Equipos sin equivalencia: ['Club Fantasma']"


# --------------------------------------------------------------------------- main


class _DbFalsa:
    """Módulo db_supabase falso: registra cada escritura; el catálogo sale de la semilla."""

    def __init__(self, configurada=True):
        self.configurada = configurada
        self.escrituras = []  # (tabla, df, filtros)
        self.lecturas = []
        self.modulo = types.ModuleType("db_supabase")
        self.modulo.configurado = lambda: self.configurada
        self.modulo.leer = self._leer
        self.modulo.reemplazar = self._reemplazar
        self.modulo.subir = self._sin_red
        self.modulo.cliente = self._sin_red

    def _leer(self, tabla, orden=None, **filtros):
        self.lecturas.append(tabla)
        if tabla != "equivalencia_equipos":
            raise AssertionError(f"tabla no esperada: {tabla}")
        return pd.read_csv(SEMILLA, encoding="utf-8")

    def _reemplazar(self, tabla, df, **filtros):
        self.escrituras.append((tabla, df.copy(), dict(filtros)))
        return len(df)

    @staticmethod
    def _sin_red(*a, **k):
        raise AssertionError("las pruebas no deben escribir con subir/cliente")


@pytest.fixture
def db(monkeypatch):
    falsa = _DbFalsa()
    monkeypatch.setitem(sys.modules, "db_supabase", falsa.modulo)
    return falsa


def test_main_simular_no_escribe_y_muestra_conteos_e_inconsistentes(db, capsys):
    codigo = ex.main(["--cache", str(FIXTURES), "--simular"])
    salida = capsys.readouterr().out
    assert codigo == 0
    assert db.escrituras == []
    assert "2024" in salida and "2025" in salida
    assert C in salida


def test_main_simular_funciona_sin_credenciales(db, capsys):
    db.configurada = False
    codigo = ex.main(["--cache", str(FIXTURES), "--simular"])
    assert codigo == 0
    assert db.escrituras == []


def test_main_sin_credenciales_sale_con_1_y_no_escribe(db, capsys):
    db.configurada = False
    codigo = ex.main(["--cache", str(FIXTURES)])
    salida = capsys.readouterr()
    assert codigo == 1
    assert "Faltan SUPABASE_URL y SUPABASE_KEY" in salida.out + salida.err
    assert db.escrituras == []


def test_main_reemplaza_cada_temporada_con_las_tablas_homologadas(db, capsys):
    codigo = ex.main(["--cache", str(FIXTURES)])
    assert codigo == 0

    por_tabla = {}
    for tabla, df, filtros in db.escrituras:
        assert filtros["liga"] == "CHI"
        por_tabla.setdefault(tabla, {})[filtros["temporada"]] = (df, set(filtros))

    assert set(por_tabla) == {"eventos_partido", "estadisticas_equipo_partido"}
    for tabla in por_tabla:
        assert set(por_tabla[tabla]) == {2024, 2025}
        for temporada, (df, claves) in por_tabla[tabla].items():
            assert claves == {"temporada", "liga"}  # solo Chile: las tablas tienen otras ligas (E12)
            assert set(df["temporada"]) == {temporada}

    ev_2024 = por_tabla["eventos_partido"][2024][0]
    ev_2025 = por_tabla["eventos_partido"][2025][0]
    assert len(ev_2024) == 3 and len(ev_2025) == 7   # C (inconsistente) no se sube
    assert set(ev_2025["match_id"]) == {A}
    assert set(ev_2025["local"]) == {"U. de Chile"}
    assert "gol_en_contra" in set(ev_2024["tipo"])


def test_main_equipo_desconocido_aborta_sin_escribir(db, tmp_path, capsys):
    """Un nombre que no está en el catálogo cancela toda la carga (ninguna escritura)."""
    cache = tmp_path / "FBref"
    cache.mkdir()
    for f in FIXTURES.glob("match_*.html"):
        (cache / f.name).write_text(f.read_text(encoding="utf-8").replace("Huachipato", "Club Fantasma"), encoding="utf-8")

    codigo = ex.main(["--cache", str(cache)])
    salida = capsys.readouterr()
    assert codigo == 1
    assert "Equipos sin equivalencia: ['Club Fantasma']" in salida.out + salida.err
    assert db.escrituras == []


def test_main_csv_escribe_los_dos_archivos_en_el_directorio_indicado(db, tmp_path, capsys):
    destino = tmp_path / "csv"
    codigo = ex.main(["--cache", str(FIXTURES), "--csv", str(destino)])
    assert codigo == 0
    eventos = pd.read_csv(destino / "eventos_partido.csv")
    estad = pd.read_csv(destino / "estadisticas_equipo_partido.csv")
    assert len(eventos) == 10 and len(estad) == 4
    assert C not in set(eventos["match_id"])
    assert {"temporada", "fecha", "match_id", "local", "visita", "equipo", "jugador", "tipo", "minuto", "minuto_extra"} <= set(eventos.columns)
    assert {"temporada", "match_id", "equipo", "condicion"} <= set(estad.columns)


def test_main_cache_por_defecto_es_soccerdata_fbref_en_home(db, tmp_path, monkeypatch, capsys):
    """Sin --cache lee ~/soccerdata/data/FBref. Se apunta HOME a tmp_path: no se toca el caché real."""
    cache = tmp_path / "soccerdata" / "data" / "FBref"
    cache.mkdir(parents=True)
    for f in FIXTURES.glob("match_*.html"):
        (cache / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("HOME", str(tmp_path))
    codigo = ex.main(["--simular"])
    assert codigo == 0
    assert C in capsys.readouterr().out
    assert db.escrituras == []
