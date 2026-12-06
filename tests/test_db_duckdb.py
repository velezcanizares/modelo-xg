"""Base DuckDB local (supabase/db_duckdb.py) y su uso a través de db_supabase."""
import importlib
import sys
from datetime import date, timedelta

import pandas as pd
import pytest

duckdb = pytest.importorskip("duckdb")


@pytest.fixture
def dk(tmp_path, monkeypatch):
    monkeypatch.setenv("GOLES_DB", str(tmp_path / "goles.duckdb"))
    monkeypatch.setenv("GOLES_BACKEND", "duckdb")
    import db_duckdb
    db_duckdb = importlib.reload(db_duckdb)
    monkeypatch.setattr(db_duckdb, "CONFIG", tmp_path / "no_existe.txt")
    return db_duckdb


@pytest.fixture
def db(dk, monkeypatch):
    """db_supabase real, que con GOLES_BACKEND=duckdb delega en db_duckdb."""
    monkeypatch.delitem(sys.modules, "db_supabase", raising=False)
    import db_supabase
    assert db_supabase.BACKEND == "duckdb"
    yield db_supabase
    sys.modules.pop("db_supabase", None)  # que las demás pruebas importen el de Supabase


def _partidos():
    return pd.DataFrame({"temporada": [2026, 2026], "fecha": ["2026-11-29", "2026-11-30"],
                         "local": ["Colo-Colo", "Everton"], "visita": ["U. de Chile", "Cobresal"],
                         "goles_local": [2, None], "goles_visita": [1, None], "liga": ["CHI", "CHI"]})


def test_leer_vacio_crea_la_base(db, tmp_path):
    d = db.leer("ligas", orden="orden")
    assert list(d["codigo"])[:2] == ["CHI", "ARG"]
    assert (tmp_path / "goles.duckdb").exists()


def test_subir_upsert_y_tipos_como_supabase(db):
    assert db.subir("partidos", _partidos(), "fecha,local,visita") == 2
    nuevo = _partidos().iloc[[1]].assign(goles_local=3, goles_visita=0)
    db.subir("partidos", nuevo, "fecha,local,visita")
    d = db.leer("partidos", orden="fecha")
    assert len(d) == 2
    assert d["fecha"].tolist() == ["2026-11-29", "2026-11-30"]  # texto, como la API de Supabase
    assert d["goles_local"].tolist() == [2, 3]
    assert d["fase"].tolist() == ["regular", "regular"]
    assert isinstance(d["actualizado"].iloc[0], str)
    assert db.leer("partidos", local="Everton")["visita"].tolist() == ["Cobresal"]
    assert db.leer("partidos", columnas="local,visita").columns.tolist() == ["local", "visita"]


def test_reemplazar_y_borrar(db):
    db.subir("partidos", _partidos(), "fecha,local,visita")
    db.reemplazar("partidos", _partidos().iloc[[0]], liga="CHI", temporada=2026)
    assert len(db.leer("partidos")) == 1
    db.borrar("partidos", "fecha", ["2026-11-29"], liga="CHI")
    assert db.leer("partidos").empty


def test_insertar_actualizar_y_rpc(db):
    fila = db.insertar("actualizaciones", {"origen": "manual", "estado": "en_curso"})
    assert isinstance(fila["id"], int)
    assert db.actualizar("actualizaciones", {"estado": "ok"}, id=fila["id"]) == 1
    r = db.rpc("reservar_actualizacion", {"p_origen": "app", "p_espera_min": 15, "p_en_curso_max": 60})
    assert r[0]["id"] is None and "espera 15 min" in r[0]["motivo"]
    r = db.rpc("reservar_actualizacion", {"p_origen": "rutina", "p_espera_min": 15, "p_en_curso_max": 60})
    assert isinstance(r[0]["id"], int) and r[0]["motivo"] is None
    r = db.rpc("reservar_actualizacion", {"p_origen": "rutina", "p_espera_min": 15, "p_en_curso_max": 60})
    assert r[0]["id"] is None and "en curso" in r[0]["motivo"]


def test_cliente_al_estilo_supabase(db):
    """Las cadenas que usan modelo/pronosticar.py y modelo/archivo.py."""
    hoy = date.today()
    filas = pd.DataFrame({"version_modelo": "v1", "fecha": [hoy.isoformat(), (hoy + timedelta(1)).isoformat()],
                          "local": "A", "visita": "B", "mercado": "goles_mas_2.5", "prob": 0.5, "modelo": "poisson"})
    db.subir("pronosticos_ml", filas)
    t = db.cliente_escritura().schema("public").table("pronosticos_ml")
    t.delete().gte("fecha", (hoy + timedelta(1)).isoformat()).execute()
    assert len(db.leer("pronosticos_ml")) == 1
    db.cliente_escritura().schema("public").table("validacion_ml").delete().neq("mercado", "").execute()

    manana = (hoy + timedelta(2)).isoformat()
    foto = {"version_modelo": "v1", "liga": "CHI", "fecha": manana, "local": "A", "visita": "B",
            "mercados": {"goles_mas_2.5": {"prob": 0.5}}, "huella": "a" * 64}
    res = db.cliente_escritura().schema("public").table("pronosticos_archivo").insert([foto]).execute()
    assert len(res.data) == 1 and res.data[0]["mercados"] == {"goles_mas_2.5": {"prob": 0.5}}
    leidas = (db.cliente().schema("public").table("pronosticos_archivo").select("liga,fecha,huella,generado")
              .gte("fecha", manana).lte("fecha", manana).order("generado", desc=False).execute().data)
    assert leidas[0]["fecha"] == manana and leidas[0]["huella"] == "a" * 64
    with pytest.raises(RuntimeError, match="no se modifica"):
        db.cliente_escritura().table("pronosticos_archivo").delete().eq("liga", "CHI").execute()
    with pytest.raises(RuntimeError, match="ya pasados"):
        db.cliente_escritura().table("pronosticos_archivo").insert(
            [foto | {"fecha": (hoy - timedelta(3)).isoformat()}]).execute()


def test_disco_no_conectado(monkeypatch, dk):
    monkeypatch.setenv("GOLES_DB", "/Volumes/DiscoQueNoExiste123/goles.duckdb")
    assert dk.configurado() is False
    with pytest.raises(dk.DiscoNoConectado, match="no está conectado"):
        dk.leer("partidos")


def test_ruta_guardada_y_eleccion(tmp_path, monkeypatch, dk):
    monkeypatch.delenv("GOLES_DB")
    monkeypatch.delenv("GOLES_BACKEND")
    assert dk.usar_duckdb() is False
    monkeypatch.setattr(dk, "CONFIG", tmp_path / "ruta.txt")
    assert dk.main(["--ruta", str(tmp_path / "disco")]) == 0
    assert dk.ruta() == str(tmp_path / "disco" / "goles.duckdb")
    assert dk.usar_duckdb() is True
    monkeypatch.setenv("GOLES_BACKEND", "supabase")
    assert dk.usar_duckdb() is False
