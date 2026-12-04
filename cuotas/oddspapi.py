"""Cliente mínimo de la API v4 de OddsPapi (plan gratuito: 250 solicitudes al mes).

La clave va solo por el parámetro ``apiKey`` de la URL, así que NUNCA se imprime ni se registra:
todo texto de error pasa por ``enmascarar``. La clave se lee de la variable de entorno
``ODDSPAPI_API_KEY`` (o ``ODDSPAPI_KEY``) y, si no está, de ``st.secrets`` con los mismos nombres.

Cada llamada gasta una solicitud del cupo mensual. Entre llamadas al mismo endpoint se espera el
mínimo que exige la API (``ESPERA_MINIMA``); ante ``RATE_LIMITED`` se espera ``retryMs`` (tope de 10 s)
y se reintenta una vez; ``REQUEST_LIMIT_EXCEEDED`` (cupo mensual agotado) no se reintenta.
"""
from __future__ import annotations

import os
import re
import time

import requests

BASE = "https://api.oddspapi.io/v4"
NOMBRES_CLAVE = ("ODDSPAPI_API_KEY", "ODDSPAPI_KEY")
TIMEOUT = 30            # segundos por solicitud
TOPE_REINTENTO_S = 10.0  # espera máxima ante RATE_LIMITED
# Espera mínima (segundos) entre llamadas al mismo endpoint, según la documentación de la API.
ESPERA_MINIMA = {"odds-by-tournaments": 1.0, "tournaments": 1.0, "markets": 1.0, "account": 1.0,
                 "fixtures": 2.0}
ESPERA_POR_DEFECTO = 1.0


class OddsPapiError(Exception):
    """Error de la API o de la red (el mensaje nunca contiene la clave)."""


class SinClave(OddsPapiError):
    """No hay clave de OddsPapi configurada."""


class ClaveInvalida(OddsPapiError):
    """401: clave ausente o inválida."""


class CuotaAgotada(OddsPapiError):
    """429 REQUEST_LIMIT_EXCEEDED: se acabó el cupo mensual; no se reintenta."""


def enmascarar(texto, clave: str | None = None) -> str:
    """Quita la clave de ``texto`` (la clave exacta y cualquier ``apiKey=...`` de una URL)."""
    s = str(texto)
    if clave:
        s = s.replace(clave, "***")
    return re.sub(r"(?i)(api_?key=)[^&\s'\"]+", r"\1***", s)


def obtener_clave() -> str | None:
    """Clave de OddsPapi desde el entorno o ``st.secrets`` (``ODDSPAPI_API_KEY`` u ``ODDSPAPI_KEY``)."""
    for nombre in NOMBRES_CLAVE:
        v = os.environ.get(nombre)
        if v and v.strip():
            return v.strip()
    try:
        import streamlit as st
        for nombre in NOMBRES_CLAVE:
            v = st.secrets.get(nombre)
            if v and str(v).strip():
                return str(v).strip()
    except Exception:  # noqa: BLE001  (sin streamlit o sin secrets.toml)
        pass
    return None


class ClienteOddsPapi:
    """Cliente con espera por endpoint y reintento ante ``RATE_LIMITED``.

    ``sesion`` (objeto con ``get(url, params=, timeout=)``), ``dormir`` y ``reloj`` se inyectan en las pruebas.
    """

    def __init__(self, clave: str | None = None, sesion=None, dormir=time.sleep, reloj=time.monotonic):
        self.clave = clave or obtener_clave()
        if not self.clave:
            raise SinClave("Falta la clave de OddsPapi (ODDSPAPI_API_KEY u ODDSPAPI_KEY)")
        self.sesion = sesion or requests.Session()
        self._dormir, self._reloj = dormir, reloj
        self._ultima: dict[str, float] = {}
        self.solicitudes = 0  # llamadas hechas (cada una cuenta contra el cupo mensual)

    def __repr__(self) -> str:  # la clave no sale ni en un repr
        return f"ClienteOddsPapi(solicitudes={self.solicitudes})"

    def _esperar(self, endpoint: str) -> None:
        minimo = ESPERA_MINIMA.get(endpoint, ESPERA_POR_DEFECTO)
        previa = self._ultima.get(endpoint)
        if previa is not None:
            falta = minimo - (self._reloj() - previa)
            if falta > 0:
                self._dormir(falta)

    def _una_vez(self, endpoint: str, params: dict):
        self._esperar(endpoint)
        self._ultima[endpoint] = self._reloj()
        self.solicitudes += 1
        try:
            r = self.sesion.get(f"{BASE}/{endpoint}", params={**params, "apiKey": self.clave}, timeout=TIMEOUT)
        except requests.RequestException as e:
            raise OddsPapiError(f"Falla de red en {endpoint}: {enmascarar(e, self.clave)}") from None
        self._ultima[endpoint] = self._reloj()
        return r

    @staticmethod
    def _error(r) -> dict:
        try:
            e = r.json().get("error")
            return e if isinstance(e, dict) else {}
        except Exception:  # noqa: BLE001
            return {}

    def get(self, endpoint: str, **params):
        """GET ``/v4/<endpoint>`` y devuelve el JSON. Levanta ``OddsPapiError`` (o una subclase)."""
        params = {k: v for k, v in params.items() if v is not None}
        for intento in (1, 2):
            r = self._una_vez(endpoint, params)
            if r.status_code == 200:
                try:
                    return r.json()
                except ValueError:
                    raise OddsPapiError(f"{endpoint}: la respuesta no es JSON") from None
            err = self._error(r)
            codigo = str(err.get("code", ""))
            msg = enmascarar(err.get("message", ""), self.clave)
            if r.status_code == 404 and codigo == "FIXTURE_NOT_FOUND":
                return []  # la API responde así cuando no hay partidos o cuotas: no es una falla
            if r.status_code == 401:
                raise ClaveInvalida(f"{endpoint}: {codigo or 'clave no válida'} {msg}".strip())
            if r.status_code == 429 and codigo == "REQUEST_LIMIT_EXCEEDED":
                raise CuotaAgotada(f"{endpoint}: cupo mensual de OddsPapi agotado {msg}".strip())
            if r.status_code == 429 and intento == 1:
                try:
                    espera = min(float(err.get("retryMs", 1000)) / 1000.0, TOPE_REINTENTO_S)
                except (TypeError, ValueError):
                    espera = 1.0
                self._dormir(max(espera, 0.0))
                continue
            raise OddsPapiError(f"{endpoint}: HTTP {r.status_code} {codigo} {msg}".strip())
        raise OddsPapiError(f"{endpoint}: sin respuesta")  # inalcanzable

    def torneos(self, sport_id: int = 10):
        return self.get("tournaments", sportId=sport_id)

    def mercados(self, sport_id: int = 10):
        return self.get("markets", sportId=sport_id)

    def partidos(self, torneo_id, desde: str, hasta: str):
        return self.get("fixtures", tournamentId=torneo_id, **{"from": desde, "to": hasta})

    def cuotas(self, torneo_id, casa: str = "pinnacle"):
        return self.get("odds-by-tournaments", tournamentIds=torneo_id, bookmaker=casa)


def cuota_restante(cliente: ClienteOddsPapi) -> dict:
    """Consulta ``/v4/account`` (no gasta cupo) y devuelve ``{"limite", "usadas", "restantes"}``
    (``None`` en lo que la respuesta no traiga). Acepta un objeto o una lista de suscripciones."""
    d = cliente.get("account")
    if isinstance(d, list):
        d = d[0] if d else {}
    if not isinstance(d, dict):
        d = {}
    cuerpo = d.get("data") if isinstance(d.get("data"), dict) else d
    subs = [s for s in cuerpo.get("subscriptions") or [] if isinstance(s, dict)]
    if subs:  # forma real de la v4: el cupo viene en la suscripción activa
        cuerpo = next((s for s in subs if s.get("is_active")), subs[0])
    lim = cuerpo.get("request_limit", cuerpo.get("requestLimit"))
    usadas = cuerpo.get("request_count", cuerpo.get("requestCount"))
    try:
        lim, usadas = int(lim), int(usadas)
        return {"limite": lim, "usadas": usadas, "restantes": max(lim - usadas, 0)}
    except (TypeError, ValueError):
        return {"limite": None, "usadas": None, "restantes": None}
