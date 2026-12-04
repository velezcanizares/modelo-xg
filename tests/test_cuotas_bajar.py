"""CLI ``python -m cuotas.bajar`` con cliente y Supabase simulados: sin red, sin clave real."""
import copy
import datetime as dt
import sys
import types

import pandas as pd
import pytest

from cuotas import bajar, oddspapi
from _oddspapi_datos import CATALOGO, CLAVE, FIXTURES, TORNEOS, _mkt, _partido_con_cuotas, odds_lista

FECHA1, FECHA2 = "2030-03-14", "2030-03-18"
CASAS_DEFECTO = ["pinnacle", "bet365"]


def con_casa(lista, casa):
    """Misma respuesta de ``odds-by-tournaments`` pero bajo la clave de otra casa."""
    out = copy.deepcopy(lista)
    for partido in out:
        partido["bookmakerOdds"] = {casa: v for v in partido["bookmakerOdds"].values()}
    return out


def solo_goles():
    """Pinnacle no trae córners; esta respuesta solo tiene goles (1.5, 2.5 y 3.5) y BTTS."""
    return [_partido_con_cuotas("id1", **{"1011": _mkt(1011, 1.80, 2.10), "1012": _mkt(1012, 3.20, 1.36),
                                          "104": _mkt(104, 1.90, 1.95)})]


class ClienteFalso:
    """Cuenta solicitudes por endpoint, como el cliente real.

    ``casas``: casa -> lista a devolver o excepción a lanzar en su ``cuotas``; sin entrada devuelve
    las cuotas de prueba bajo esa casa.
    """

    def __init__(self, error=None, casas=None):
        self.llamadas, self.clave, self.error = [], CLAVE, error
        self.casas = casas or {}
        self.casas_pedidas = []

    @property
    def solicitudes(self):
        return len(self.llamadas)

    def _pide(self, nombre, valor):
        self.llamadas.append(nombre)
        if self.error is not None:
            raise self.error
        if isinstance(valor, Exception):
            raise valor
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
        self.casas_pedidas.append(casa)
        valor = self.casas.get(casa)
        if valor is None:
            valor = con_casa(odds_lista(), casa)
        return self._pide("odds-by-tournaments", valor)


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
    assert "goles_mas_2.5" in out and "pinnacle" in out and "bet365" in out and "sin --guardar" in out
    assert "Equipo Desconocido FC" not in out or "sin equivalencia" in out
    assert db.subidos == [] and db.borrados == []
    # primera vez: torneos + mercados + partidos (una vez) + una cuota por casa
    assert cli.llamadas == ["tournaments", "markets", "fixtures", "odds-by-tournaments", "odds-by-tournaments"]
    assert cli.casas_pedidas == CASAS_DEFECTO
    assert "id=85" in out                       # el id descubierto se imprime para fijarlo


def test_por_defecto_pide_pinnacle_y_bet365_con_3_solicitudes_por_corrida(db):
    bajar.main([], cliente=ClienteFalso())
    cli = ClienteFalso()
    assert bajar.main([], cliente=cli) == 0
    assert cli.llamadas == ["fixtures", "odds-by-tournaments", "odds-by-tournaments"]
    assert cli.casas_pedidas == CASAS_DEFECTO


def test_segunda_corrida_usa_la_cache(db):
    bajar.main([], cliente=ClienteFalso())
    cli = ClienteFalso()
    assert bajar.main([], cliente=cli) == 0
    assert "tournaments" not in cli.llamadas and "markets" not in cli.llamadas


def test_torneo_por_entorno_ahorra_la_solicitud_de_torneos(db, monkeypatch):
    monkeypatch.setenv("ODDSPAPI_TORNEO_CHILE", "999")
    cli = ClienteFalso()
    assert bajar.main([], cliente=cli) == 0
    assert cli.llamadas == ["markets", "fixtures", "odds-by-tournaments", "odds-by-tournaments"]
    assert cli.args_cuotas[0] == "999"


def test_casa_se_elige_con_coma_y_una_sola(db):
    cli = ClienteFalso()
    assert bajar.main(["--casa", "bet365"], cliente=cli) == 0
    assert cli.casas_pedidas == ["bet365"]
    cli = ClienteFalso()
    assert bajar.main(["--casa", " Bet365 , pinnacle,bet365 "], cliente=cli) == 0
    assert cli.casas_pedidas == ["bet365", "pinnacle"]        # normaliza, sin repetir, en orden


def test_casa_vacia_es_error_de_uso(db):
    with pytest.raises(SystemExit):
        bajar.main(["--casa", " , "], cliente=ClienteFalso())


def test_fixtures_se_pide_una_sola_vez(db):
    cli = ClienteFalso()
    bajar.main(["--guardar"], cliente=cli)
    assert cli.llamadas.count("fixtures") == 1


def test_sin_partidos_por_jugar_no_pide_nada(db, capsys):
    db.pron = db.pron.iloc[0:0]
    cli = ClienteFalso()
    assert bajar.main(["--guardar"], cliente=cli) == 0
    assert cli.llamadas == [] and "no se pide nada" in capsys.readouterr().out


def test_guardar_sube_las_dos_casas_en_una_corrida(db):
    assert bajar.main(["--guardar"], cliente=ClienteFalso()) == 0
    assert db.borrados == [("cuotas_ml", "fecha", "2030-03-12")]
    assert [t for t, _, _ in db.subidos] == ["cuotas_ml", "cuotas_archivo"]  # una subida por tabla, ambas casas
    tabla, df, conflicto = db.subidos[0]
    assert tabla == "cuotas_ml" and conflicto == "liga,fecha,local,visita,mercado,casa"
    assert set(df["casa"]) == {"pinnacle", "bet365"}
    # la clave de conflicto incluye casa: los mismos mercados de ambas casas no se pisan
    assert df.groupby(["fecha", "local", "visita", "mercado"])["casa"].nunique().max() == 2
    assert set(df["liga"]) == {"CHI"} and set(df["temporada"]) == {2030}
    assert set(df["fecha"]) == {FECHA1, FECHA2}
    assert (df["cuota"] > 1).all() and df["obtenido"].map(type).eq(str).all()
    assert list(df.columns) == ["liga", "temporada", "fecha", "local", "visita", "mercado", "casa", "cuota",
                                "linea", "prob_implicita", "prob_sin_margen", "obtenido", "actualizado"]
    assert not df.duplicated(["fecha", "local", "visita", "mercado", "casa"]).any()
    assert "Equipo Desconocido FC" not in set(df["local"])


def test_corners_solo_de_bet365_y_goles_de_ambas(db):
    cli = ClienteFalso(casas={"pinnacle": solo_goles()})
    assert bajar.main(["--guardar"], cliente=cli) == 0
    df = db.subidos[0][1]
    corners = df[df["mercado"].str.startswith("corners")]
    assert len(corners) > 0 and set(corners["casa"]) == {"bet365"}
    goles = df[df["mercado"] == "goles_mas_2.5"]
    assert set(goles["casa"]) == {"pinnacle", "bet365"}


def test_una_casa_con_error_no_detiene_a_la_otra(db, capsys):
    cli = ClienteFalso(casas={"pinnacle": oddspapi.OddsPapiError(f"HTTP 500 con {CLAVE}")})
    assert bajar.main(["--guardar"], cliente=cli) == 0
    out = capsys.readouterr().out
    assert "aviso" in out and "pinnacle" in out and CLAVE not in out
    assert cli.casas_pedidas == CASAS_DEFECTO
    assert [t for t, _, _ in db.subidos] == ["cuotas_ml", "cuotas_archivo"] and set(db.subidos[0][1]["casa"]) == {"bet365"}


def test_casa_vacia_avisa_y_sigue_con_la_otra(db, capsys):
    cli = ClienteFalso(casas={"bet365": []})
    assert bajar.main(["--guardar"], cliente=cli) == 0
    assert "no trajo cuotas de bet365" in capsys.readouterr().out
    assert set(db.subidos[0][1]["casa"]) == {"pinnacle"}


def test_todas_las_casas_con_error_sale_con_1_y_no_escribe(db, capsys):
    cli = ClienteFalso(casas={"pinnacle": oddspapi.OddsPapiError("HTTP 500"),
                              "bet365": oddspapi.OddsPapiError("HTTP 503")})
    assert bajar.main(["--guardar"], cliente=cli) == 1
    assert "ERROR" in capsys.readouterr().out and db.subidos == [] and db.borrados == []


def test_todas_vacias_sale_con_0_sin_error(db, capsys):
    cli = ClienteFalso(casas={"pinnacle": [], "bet365": []})
    assert bajar.main(["--guardar"], cliente=cli) == 0
    assert db.subidos == [] and "ERROR" not in capsys.readouterr().out


def test_clave_invalida_en_una_casa_sale_con_1_sin_seguir(db):
    cli = ClienteFalso(casas={"pinnacle": oddspapi.ClaveInvalida("INVALID_API_KEY")})
    assert bajar.main(["--guardar"], cliente=cli) == 1
    assert cli.casas_pedidas == ["pinnacle"] and db.subidos == []


def test_cupo_agotado_en_la_segunda_casa_guarda_lo_ya_bajado(db, capsys):
    cli = ClienteFalso(casas={"bet365": oddspapi.CuotaAgotada("odds: cupo mensual de OddsPapi agotado")})
    assert bajar.main(["--guardar"], cliente=cli) == 0
    out = capsys.readouterr().out
    assert "AVISO" in out and set(db.subidos[0][1]["casa"]) == {"pinnacle"}


def test_cupo_agotado_en_la_primera_casa_no_guarda_nada(db, capsys):
    cli = ClienteFalso(casas={"pinnacle": oddspapi.CuotaAgotada("odds: cupo agotado")})
    assert bajar.main(["--guardar"], cliente=cli) == 0
    assert "AVISO" in capsys.readouterr().out and db.subidos == []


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


# ---------------------------------------------------------------- archivo de cuotas (migración 008)
def test_guardar_archiva_las_mismas_filas(db, capsys):
    assert bajar.main(["--guardar"], cliente=ClienteFalso()) == 0
    (t1, ml, c1), (t2, arch, c2) = db.subidos
    assert t2 == "cuotas_archivo" and c2 == c1
    pd.testing.assert_frame_equal(ml.reset_index(drop=True), arch.reset_index(drop=True))
    assert "cuotas_archivo:" in capsys.readouterr().out


def test_archivar_descarta_partidos_pasados(db):
    base = pd.DataFrame({"fecha": ["2030-03-11", "2030-03-12", "2030-03-13"], "mercado": ["a", "b", "c"]})
    assert bajar.archivar(db, base, dt.date(2030, 3, 12)) == 2
    assert list(db.subidos[0][1]["fecha"]) == ["2030-03-12", "2030-03-13"]
    db.subidos.clear()
    assert bajar.archivar(db, base.iloc[:1], dt.date(2030, 3, 12)) == 0 and db.subidos == []


def test_sin_tabla_de_archivo_solo_avisa(db, capsys):
    original = db.subir

    def subir(tabla, df, conflicto=None, lote=500):
        if tabla == "cuotas_archivo":
            raise Exception({"code": "PGRST205", "message": "Could not find the table 'public.cuotas_archivo'"})
        return original(tabla, df, conflicto, lote)
    db.subir = subir
    assert bajar.main(["--guardar"], cliente=ClienteFalso()) == 0
    assert "no existe cuotas_archivo" in capsys.readouterr().out
    assert [t for t, _, _ in db.subidos] == ["cuotas_ml"]


def test_otro_error_del_archivo_sale_con_1(db, capsys):
    def subir(tabla, df, conflicto=None, lote=500):
        if tabla == "cuotas_archivo":
            raise Exception({"code": "42501", "message": "permission denied"})
        db.subidos.append((tabla, df, conflicto))
        return len(df)
    db.subir = subir
    assert bajar.main(["--guardar"], cliente=ClienteFalso()) == 1
    assert "permission denied" in capsys.readouterr().out
