"""CLI ``python -m cuotas.bajar`` con cliente y Supabase simulados: sin red, sin clave real."""
import datetime as dt
import sys
import types

import pandas as pd
import pytest

from cuotas import bajar, oddspapi
from _oddspapi_datos import CATALOGO, CLAVE, FIXTURES, TORNEOS, odds_lista

FECHA1, FECHA2 = "2030-03-14", "2030-03-18"


class ClienteFalso:
    """Cuenta solicitudes por endpoint, como el cliente real."""

    def __init__(self, error=None):
        self.llamadas, self.clave, self.error = [], CLAVE, error

    @property
    def solicitudes(self):
        return len(self.llamadas)

    def _pide(self, nombre, valor):
        self.llamadas.append(nombre)
        if self.error is not None:
            raise self.error
        return valor

    def torneos(self):
        return self._pide("tournaments", TORNEOS)

    def mercados(self):
        return self._pide("markets", CATALOGO)

    def partidos(self, torneo, desde, hasta):
        self.args_partidos = (torneo, desde, hasta)
        return self._pide("fixtures", FIXTURES)

    def cuotas(self, torneo, casa="pinnacle"):
        self.args_cuotas = (torneo, casa)
        return self._pide("odds-by-tournaments", odds_lista())


class Consulta:
    def __init__(self, db, tabla):
        self.db, self.tabla, self.acciones = db, tabla, []

    def delete(self):
        self.acciones.append("delete")
        return self

    def lt(self, col, val):
        self.db.borrados.append((self.tabla, col, val))
        return self

    def schema(self, _):
        return self

    def table(self, t):
        return Consulta(self.db, t)

    def execute(self):
        return types.SimpleNamespace(data=[])


@pytest.fixture
def db(monkeypatch, tmp_path):
    m = types.ModuleType("db_supabase")
    m.activa, m.escribe = True, True
    m.subidos, m.borrados = [], []
    m.pron = pd.DataFrame({"fecha": [FECHA1, FECHA1, FECHA2], "local": ["U. de Chile"] * 2 + ["Audax Italiano"],
                           "visita": ["Colo-Colo"] * 2 + ["Ñublense"], "temporada": [2030] * 3,
                           "mercado": ["a", "b", "a"]})
    m.configurado = lambda: m.activa
    m.puede_escribir = lambda: m.escribe

    def leer(tabla, orden=None, columnas="*", **f):
        if tabla == "pronosticos_ml":
            return m.pron.copy()
        return pd.DataFrame(columns=["nombre_fuente", "nombre"])

    m.leer = leer
    m.cliente_escritura = lambda: Consulta(m, None)

    def subir(tabla, df, conflicto=None, lote=500):
        m.subidos.append((tabla, df.copy(), conflicto))
        return len(df)

    m.subir = subir
    monkeypatch.setitem(sys.modules, "db_supabase", m)
    monkeypatch.setattr(bajar, "CACHE", tmp_path / "cache" / "oddspapi.json")
    monkeypatch.delenv("ODDSPAPI_TORNEO_CHILE", raising=False)
    monkeypatch.setattr(bajar.parseo, "hoy_chile", lambda: dt.date(2030, 3, 12))
    return m


def test_sin_clave_avisa_y_sale_con_0(monkeypatch, capsys, db):
    for n in oddspapi.NOMBRES_CLAVE:
        monkeypatch.delenv(n, raising=False)
    monkeypatch.setitem(sys.modules, "streamlit", types.SimpleNamespace(secrets={}))
    assert bajar.main(["--guardar"]) == 0
    assert "No hay clave de OddsPapi" in capsys.readouterr().out
    assert db.subidos == []


def test_simulacion_imprime_tabla_y_no_escribe(db, capsys):
    cli = ClienteFalso()
    assert bajar.main([], cliente=cli) == 0
    out = capsys.readouterr().out
    assert "goles_mas_2.5" in out and "pinnacle" in out and "sin --guardar" in out
    assert "Equipo Desconocido FC" not in out or "sin equivalencia" in out
    assert db.subidos == [] and db.borrados == []
    # primera vez: torneos + mercados + partidos + cuotas
    assert cli.llamadas == ["tournaments", "markets", "fixtures", "odds-by-tournaments"]
    assert "id=85" in out                       # el id descubierto se imprime para fijarlo
    assert cli.args_cuotas == (85, "pinnacle")


def test_segunda_corrida_usa_la_cache_y_gasta_2_solicitudes(db):
    bajar.main([], cliente=ClienteFalso())
    cli = ClienteFalso()
    assert bajar.main([], cliente=cli) == 0
    assert cli.llamadas == ["fixtures", "odds-by-tournaments"]


def test_torneo_por_entorno_ahorra_la_solicitud_de_torneos(db, monkeypatch):
    monkeypatch.setenv("ODDSPAPI_TORNEO_CHILE", "999")
    cli = ClienteFalso()
    assert bajar.main([], cliente=cli) == 0
    assert cli.llamadas == ["markets", "fixtures", "odds-by-tournaments"] and cli.args_cuotas[0] == "999"


def test_sin_partidos_por_jugar_no_pide_nada(db, capsys):
    db.pron = db.pron.iloc[0:0]
    cli = ClienteFalso()
    assert bajar.main(["--guardar"], cliente=cli) == 0
    assert cli.llamadas == [] and "no se pide nada" in capsys.readouterr().out


def test_guardar_borra_pasadas_y_sube_con_el_esquema(db):
    assert bajar.main(["--guardar"], cliente=ClienteFalso()) == 0
    assert db.borrados == [("cuotas_ml", "fecha", "2030-03-12")]
    tabla, df, conflicto = db.subidos[0]
    assert tabla == "cuotas_ml" and conflicto == "liga,fecha,local,visita,mercado,casa"
    assert set(df["liga"]) == {"CHI"} and set(df["temporada"]) == {2030}
    assert set(df["fecha"]) == {FECHA1, FECHA2}
    assert (df["cuota"] > 1).all() and df["obtenido"].map(type).eq(str).all()
    assert list(df.columns) == ["liga", "temporada", "fecha", "local", "visita", "mercado", "casa", "cuota",
                                "linea", "prob_implicita", "prob_sin_margen", "obtenido", "actualizado"]
    assert not df.duplicated(["fecha", "local", "visita", "mercado", "casa"]).any()
    assert "Equipo Desconocido FC" not in set(df["local"])


def test_guardar_sin_clave_secreta_falla_con_1(db, capsys):
    db.escribe = False
    assert bajar.main(["--guardar"], cliente=ClienteFalso()) == 1
    assert "SUPABASE_SECRET_KEY" in capsys.readouterr().out and db.subidos == []


def test_cupo_agotado_sale_con_0_y_avisa(db, capsys):
    cli = ClienteFalso(error=oddspapi.CuotaAgotada("odds: cupo mensual de OddsPapi agotado"))
    assert bajar.main(["--guardar"], cliente=cli) == 0
    assert "AVISO" in capsys.readouterr().out and db.subidos == []


def test_otro_error_sale_con_1_y_no_filtra_la_clave(db, capsys):
    cli = ClienteFalso(error=oddspapi.OddsPapiError(f"HTTP 500 con {CLAVE}"))
    assert bajar.main([], cliente=cli) == 1
    out = capsys.readouterr().out
    assert "ERROR" in out and CLAVE not in out


def test_clave_invalida_sale_con_1(db):
    assert bajar.main([], cliente=ClienteFalso(error=oddspapi.ClaveInvalida("INVALID_API_KEY"))) == 1


def test_sin_supabase_en_simulacion_usa_los_partidos_de_oddspapi(db, capsys):
    db.activa = False
    assert bajar.main([], cliente=ClienteFalso()) == 0
    assert "goles_mas_2.5" in capsys.readouterr().out
