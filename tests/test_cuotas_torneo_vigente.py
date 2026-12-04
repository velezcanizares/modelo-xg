"""Regresiones: torneo antiguo de Chile, 404 sin partidos, cupo de la v4 y nombres de OddsPapi."""
import equipos
from cuotas import oddspapi, parseo


def test_gana_el_torneo_con_partidos_por_jugar():
    base = {"categoryName": "Chile", "tournamentName": "Primera Division"}
    torneos = [{**base, "tournamentId": 244, "futureFixtures": 0},
               {**base, "tournamentId": 27665, "futureFixtures": 16}]
    assert parseo.elegir_torneo_chile(torneos)["id"] == 27665


class _Resp:
    def __init__(self, codigo, cuerpo):
        self.status_code, self._c = codigo, cuerpo

    def json(self):
        return self._c


class _Sesion:
    def __init__(self, r):
        self.r = r

    def get(self, url, params=None, timeout=None):
        return self.r


def test_sin_partidos_no_es_error():
    r = _Resp(404, {"error": {"code": "FIXTURE_NOT_FOUND"}})
    assert oddspapi.ClienteOddsPapi("x", sesion=_Sesion(r)).cuotas(1) == []


def test_cupo_desde_la_suscripcion_activa():
    r = _Resp(200, {"subscriptions": [{"is_active": True, "request_limit": 250, "request_count": 8}]})
    cli = oddspapi.ClienteOddsPapi("x", sesion=_Sesion(r))
    assert oddspapi.cuota_restante(cli) == {"limite": 250, "usadas": 8, "restantes": 242}


def test_nombres_de_oddspapi():
    eq = equipos.cargar_equivalencias("csv")
    esperados = {"CD Everton Vina del Mar": "Everton", "CD O´Higgins": "O'Higgins",
                 "CD Universidad Catolica": "U. Católica", "Deportes Union La Calera": "Unión La Calera"}
    assert {n: equipos.normalizar(n, eq) for n in esperados} == esperados
