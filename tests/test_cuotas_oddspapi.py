"""Cliente de OddsPapi (cuotas/oddspapi.py) con HTTP simulado: sin red ni clave real."""
import sys
import types

import pytest
import requests

from cuotas import oddspapi as op

CLAVE = "clave-secreta-12345"


class Resp:
    def __init__(self, status=200, cuerpo=None):
        self.status_code, self._cuerpo = status, cuerpo

    def json(self):
        if self._cuerpo is None:
            raise ValueError("sin json")
        return self._cuerpo


class Sesion:
    """Sesión falsa: sirve las respuestas en orden (o levanta si son excepciones) y guarda las llamadas."""

    def __init__(self, *respuestas):
        self.respuestas, self.llamadas = list(respuestas), []

    def get(self, url, params=None, timeout=None):
        self.llamadas.append((url, dict(params), timeout))
        r = self.respuestas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


class Reloj:
    def __init__(self):
        self.t, self.dormido = 100.0, []

    def __call__(self):
        return self.t

    def dormir(self, s):
        self.dormido.append(s)
        self.t += s


def _cliente(*resp):
    reloj = Reloj()
    ses = Sesion(*resp)
    return op.ClienteOddsPapi(CLAVE, sesion=ses, dormir=reloj.dormir, reloj=reloj), ses, reloj


def test_get_envia_la_clave_solo_por_parametro_y_devuelve_json():
    c, ses, _ = _cliente(Resp(200, [{"a": 1}]))
    assert c.torneos() == [{"a": 1}]
    url, params, timeout = ses.llamadas[0]
    assert url == "https://api.oddspapi.io/v4/tournaments"
    assert params == {"sportId": 10, "apiKey": CLAVE} and timeout == op.TIMEOUT
    assert c.solicitudes == 1


def test_parametros_nulos_no_se_envian():
    c, ses, _ = _cliente(Resp(200, []))
    c.get("fixtures", tournamentId=5, sportId=None)
    assert "sportId" not in ses.llamadas[0][1]


def test_espera_minima_por_endpoint():
    c, _, reloj = _cliente(Resp(200, []), Resp(200, []), Resp(200, []))
    c.partidos(1, "a", "b")
    c.partidos(1, "a", "b")      # mismo endpoint: espera los 2 s
    c.cuotas(1)                   # otro endpoint: no espera
    assert reloj.dormido == [pytest.approx(2.0)]


def test_rate_limited_reintenta_una_vez_con_retryms_y_tope():
    limite = Resp(429, {"error": {"code": "RATE_LIMITED", "message": "x", "retryMs": 60000}})
    c, ses, reloj = _cliente(limite, Resp(200, [1]))
    assert c.mercados() == [1]
    assert len(ses.llamadas) == 2 and c.solicitudes == 2
    assert reloj.dormido[0] == op.TOPE_REINTENTO_S


def test_rate_limited_dos_veces_falla():
    limite = Resp(429, {"error": {"code": "RATE_LIMITED", "retryMs": 100}})
    c, ses, _ = _cliente(limite, limite)
    with pytest.raises(op.OddsPapiError, match="RATE_LIMITED"):
        c.mercados()
    assert len(ses.llamadas) == 2


def test_cuota_agotada_no_se_reintenta():
    c, ses, _ = _cliente(Resp(429, {"error": {"code": "REQUEST_LIMIT_EXCEEDED", "message": "mes"}}))
    with pytest.raises(op.CuotaAgotada):
        c.mercados()
    assert len(ses.llamadas) == 1


@pytest.mark.parametrize("codigo", ["MISSING_API_KEY", "INVALID_API_KEY"])
def test_401_es_clave_invalida(codigo):
    c, _, _ = _cliente(Resp(401, {"error": {"code": codigo, "message": "no"}}))
    with pytest.raises(op.ClaveInvalida, match=codigo):
        c.torneos()


def test_error_de_red_no_filtra_la_clave():
    exc = requests.ConnectionError(f"HTTPSConnectionPool: /v4/markets?sportId=10&apiKey={CLAVE} falló")
    c, _, _ = _cliente(exc)
    with pytest.raises(op.OddsPapiError) as e:
        c.mercados()
    assert CLAVE not in str(e.value) and "apiKey=***" in str(e.value)
    assert e.value.__cause__ is None and CLAVE not in repr(c)


def test_mensaje_de_error_de_la_api_enmascara_la_clave():
    c, _, _ = _cliente(Resp(500, {"error": {"code": "X", "message": f"la clave {CLAVE} es mala"}}))
    with pytest.raises(op.OddsPapiError) as e:
        c.mercados()
    assert CLAVE not in str(e.value)


def test_enmascarar():
    assert op.enmascarar(f"https://x/v4/a?b=1&apiKey={CLAVE}&c=2", CLAVE) == "https://x/v4/a?b=1&apiKey=***&c=2"
    assert op.enmascarar(f"clave {CLAVE}", CLAVE) == "clave ***"
    assert op.enmascarar("?apikey=zzz") == "?apikey=***"


def test_sin_clave_levanta(monkeypatch):
    for n in op.NOMBRES_CLAVE:
        monkeypatch.delenv(n, raising=False)
    monkeypatch.setitem(sys.modules, "streamlit", types.SimpleNamespace(secrets={}))
    with pytest.raises(op.SinClave):
        op.ClienteOddsPapi()


@pytest.mark.parametrize("nombre", ["ODDSPAPI_API_KEY", "ODDSPAPI_KEY"])
def test_clave_desde_el_entorno_con_ambos_nombres(monkeypatch, nombre):
    for n in op.NOMBRES_CLAVE:
        monkeypatch.delenv(n, raising=False)
    monkeypatch.setenv(nombre, "  k123 ")
    assert op.obtener_clave() == "k123"


@pytest.mark.parametrize("nombre", ["ODDSPAPI_API_KEY", "ODDSPAPI_KEY"])
def test_clave_desde_streamlit_secrets(monkeypatch, nombre):
    for n in op.NOMBRES_CLAVE:
        monkeypatch.delenv(n, raising=False)
    monkeypatch.setitem(sys.modules, "streamlit", types.SimpleNamespace(secrets={nombre: "desde-secrets"}))
    assert op.obtener_clave() == "desde-secrets"


def test_cuota_restante_acepta_objeto_o_lista():
    c, _, _ = _cliente(Resp(200, {"request_limit": 250, "request_count": 40}),
                       Resp(200, [{"request_limit": 250, "request_count": 300}]),
                       Resp(200, {"otro": 1}))
    assert op.cuota_restante(c) == {"limite": 250, "usadas": 40, "restantes": 210}
    assert op.cuota_restante(c)["restantes"] == 0
    assert op.cuota_restante(c) == {"limite": None, "usadas": None, "restantes": None}


def test_dos_casas_seguidas_esperan_el_minimo_de_odds_by_tournaments():
    c, _, reloj = _cliente(Resp(200, []), Resp(200, []))
    c.cuotas(1, "pinnacle")
    c.cuotas(1, "bet365")         # mismo endpoint: espera el mínimo antes de la segunda
    assert reloj.dormido == [pytest.approx(op.ESPERA_MINIMA["odds-by-tournaments"])]
    assert c.solicitudes == 2
