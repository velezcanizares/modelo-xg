"""Funciones puras (sin red) para convertir las respuestas de OddsPapi v4 en cuotas de nuestros mercados.

Flujo: ``resolver_mercados`` (catálogo ``/markets`` -> ids de nuestros mercados) + ``parsear_cuotas``
(``/odds-by-tournaments`` -> filas largas) + ``parsear_partidos`` (``/fixtures``) + ``unir_partidos``
(nombres homologados y fecha de Chile -> filas finales de ``cuotas_ml``).

NO se escriben ids de mercado a mano: la mayoría no está confirmada en la documentación. Cada mercado
nuestro se busca en el catálogo por (``marketType``, ``period`` = fulltime, ``handicap`` = línea y el
nombre del resultado). Un mercado que no aparece en el catálogo simplemente queda sin cuota.
"""
from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

import equipos

ZONA = ZoneInfo("America/Santiago")
LIGA = "CHI"
PERIODO = "fulltime"

# Nuestros 24 mercados (mismos nombres que ``modelo_app.MERCADOS``): el evento es siempre «más de la
# línea» (over) o «sí» en ambos_marcan, que es lo que estima la probabilidad del modelo.
MERCADOS = [
    "goles_mas_1.5", "goles_mas_2.5", "goles_mas_3.5", "ambos_marcan",
    "goles_local_mas_0.5", "goles_local_mas_1.5", "goles_visita_mas_0.5", "goles_visita_mas_1.5",
    "tarjetas_mas_3.5", "tarjetas_mas_4.5", "tarjetas_mas_5.5",
    "tarjetas_local_mas_1.5", "tarjetas_local_mas_2.5", "tarjetas_visita_mas_1.5", "tarjetas_visita_mas_2.5",
    "corners_mas_8.5", "corners_mas_9.5", "corners_mas_10.5",
    "corners_local_mas_3.5", "corners_local_mas_4.5", "corners_local_mas_5.5",
    "corners_visita_mas_3.5", "corners_visita_mas_4.5", "corners_visita_mas_5.5",
]

# Tabla de mapeo documentada: (objetivo, equipo) -> ``marketType`` del catálogo de OddsPapi.
#  - goles total: «totals» (documentado). Goles por equipo: «teamtotals-team1/2» (id 10224 = team1; team2 inferido).
#  - córners: «totals-corners» (10767) y «teamtotals-corners-team1» (101412) están documentados;
#    «...-team2» es el hermano y NO está confirmado.
#  - tarjetas = «bookings» (inferencia: la documentación dice «bookings», no «cards»; puede ser en puntos
#    de tarjeta y no en cantidad). «teamtotals-bookings-team1/2» tampoco está confirmado.
# Si un tipo no existe en el catálogo real, ese mercado queda sin cuota (no da error).
TIPO_MERCADO = {
    ("goles", None): "totals", ("goles", "local"): "teamtotals-team1", ("goles", "visita"): "teamtotals-team2",
    ("tarjetas", None): "totals-bookings", ("tarjetas", "local"): "teamtotals-bookings-team1",
    ("tarjetas", "visita"): "teamtotals-bookings-team2",
    ("corners", None): "totals-corners", ("corners", "local"): "teamtotals-corners-team1",
    ("corners", "visita"): "teamtotals-corners-team2",
}
# Ambos marcan (BTTS): el catálogo lo lista como «btts» o, según la documentación, como «totals» con
# handicap 0 y resultados Yes/No (los resultados Yes/No lo distinguen de un over/under).
TIPOS_BTTS = ("btts", "bothteamsscore", "bothteamstoscore", "both-teams-score")


def especificacion(slug: str) -> dict:
    """Mapeo de un mercado nuestro: ``{"tipos": (...), "linea": float|None, "lado": "over"|"yes"}``."""
    if slug == "ambos_marcan":
        return {"tipos": TIPOS_BTTS + ("totals",), "linea": None, "lado": "yes"}
    partes = slug.split("_")
    equipo = partes[1] if len(partes) == 4 else None
    return {"tipos": (TIPO_MERCADO[(partes[0], equipo)],), "linea": float(partes[-1]), "lado": "over"}


def tabla_mapeo() -> pd.DataFrame:
    """El mapeo de los 24 mercados como tabla (para documentar o depurar)."""
    filas = []
    for m in MERCADOS:
        e = especificacion(m)
        filas.append({"mercado": m, "marketType": e["tipos"][0], "handicap": e["linea"], "resultado": e["lado"]})
    return pd.DataFrame(filas)


# ---------------------------------------------------------------- utilidades de forma

def _lista(resp, *claves) -> list[dict]:
    """La API puede devolver una lista, un objeto con la lista bajo una clave, o un solo objeto."""
    if isinstance(resp, list):
        return [x for x in resp if isinstance(x, dict)]
    if isinstance(resp, dict):
        for k in claves + ("data", "results"):
            if isinstance(resp.get(k), list):
                return [x for x in resp[k] if isinstance(x, dict)]
        return [resp]
    return []


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if np.isfinite(v) else None


def _instante(valor):
    t = pd.to_datetime(valor, utc=True, errors="coerce")
    return None if pd.isna(t) else t


# ---------------------------------------------------------------- torneos y catálogo

def elegir_torneo_chile(torneos) -> dict | None:
    """El torneo de la Primera División de Chile: categoría que contiene «Chile» y nombre con «Primera»
    (o «Liga de Primera»). Devuelve ``{"id", "nombre", "categoria"}`` o ``None``."""
    candidatos = []
    for t in _lista(torneos, "tournaments"):
        cat, nom = str(t.get("categoryName", "")).lower(), str(t.get("tournamentName", "")).lower()
        if "chile" not in cat or "primera" not in nom:
            continue
        if any(x in nom for x in ("primera b", "segunda", "copa", "femen", "women", "sub-", "u19", "u20", "u21")):
            continue  # otras divisiones o copas
        candidatos.append(t)
    if not candidatos:
        return None
    # OddsPapi lista varios torneos «Primera Division» de Chile (antiguos y vigente): gana el que
    # tiene partidos por jugar o en juego; en empate, el de id más alto (el más nuevo).
    def prioridad(c):
        pendientes = sum(_num(c.get(k)) or 0 for k in ("futureFixtures", "upcomingFixtures", "liveFixtures"))
        return (pendientes, _num(c.get("tournamentId")) or 0)

    t = max(candidatos, key=prioridad)
    return {"id": t.get("tournamentId"), "nombre": t.get("tournamentName"), "categoria": t.get("categoryName")}


def resolver_mercados(catalogo) -> dict[str, dict]:
    """Del catálogo ``/markets`` a ``{marketId: {"mercado", "linea", "lados": {outcomeId: lado}}}``.

    Solo entran los mercados del fútbol a tiempo completo que corresponden a alguno de nuestros 24; el resto
    se ignora. ``lados`` usa ``over``/``under`` o ``yes``/``no`` según el nombre del resultado en el catálogo.
    Si dos mercados del catálogo calzan con el mismo nuestro, gana el de menor ``marketId`` (determinista).
    """
    entradas = [m for m in _lista(catalogo, "markets")
                if m.get("sportId") in (None, 10) and str(m.get("period", PERIODO)).lower() == PERIODO]
    entradas.sort(key=lambda m: (len(str(m.get("marketId"))), str(m.get("marketId"))))
    res: dict[str, dict] = {}
    for slug in MERCADOS:
        esp = especificacion(slug)
        for m in entradas:
            tipo = str(m.get("marketType", "")).lower()
            if tipo not in esp["tipos"]:
                continue
            lados = {}
            for o in m.get("outcomes") or []:
                nombre = str(o.get("outcomeName", "")).strip().lower()
                if nombre in ("over", "under", "yes", "no"):
                    lados[str(o.get("outcomeId"))] = nombre
            if esp["lado"] not in lados.values():
                continue
            h = _num(m.get("handicap"))
            if esp["linea"] is None:  # ambos marcan: sin línea (handicap 0 o ausente)
                if h not in (None, 0.0) or "no" not in lados.values():
                    continue
            elif h is None or abs(h - esp["linea"]) > 1e-9:
                continue
            res[str(m.get("marketId"))] = {"mercado": slug, "linea": esp["linea"], "lados": lados}
            break
    return res


# ---------------------------------------------------------------- partidos y cuotas

def parsear_partidos(resp) -> pd.DataFrame:
    """``/fixtures`` -> ``fixtureId, inicio_utc, fecha_chile, local_api, visita_api, estado``."""
    filas = []
    for f in _lista(resp, "fixtures"):
        t = _instante(f.get("startTime"))
        if f.get("fixtureId") is None or t is None:
            continue
        filas.append({"fixtureId": str(f["fixtureId"]), "inicio_utc": t,
                      "fecha_chile": t.tz_convert(ZONA).date(),
                      "local_api": f.get("participant1Name"), "visita_api": f.get("participant2Name"),
                      "estado": f.get("statusId")})
    return pd.DataFrame(filas, columns=["fixtureId", "inicio_utc", "fecha_chile", "local_api",
                                        "visita_api", "estado"])


COLUMNAS_CUOTAS = ["fixtureId", "casa", "mercado", "linea", "cuota", "prob_implicita", "prob_sin_margen",
                   "obtenido", "inicio_utc", "local_api", "visita_api"]


def parsear_cuotas(resp, resolucion: dict, ahora=None) -> pd.DataFrame:
    """``/odds-by-tournaments`` -> una fila por (partido, casa, mercado nuestro) con el precio del evento.

    ``resp`` puede ser una lista de partidos o un objeto (se maneja ambos). Precio en
    ``bookmakerOdds[casa].markets[marketId].outcomes[outcomeId].players["0"].price``. ``prob_implicita`` = 1 / cuota;
    ``prob_sin_margen`` normaliza con el otro resultado del mismo mercado (over/under o yes/no) y queda vacía
    si falta. Se descartan precios inactivos, mercados inactivos y cuotas <= 1. ``obtenido`` = ``changedAt``
    del precio (o ``ahora``).
    """
    ahora = _instante(ahora) or pd.Timestamp.now(tz="UTC")
    filas = []
    for f in _lista(resp, "fixtures"):
        fid = f.get("fixtureId")
        if fid is None:
            continue
        for casa, bo in (f.get("bookmakerOdds") or {}).items():
            if not isinstance(bo, dict):
                continue
            for mid, mkt in (bo.get("markets") or {}).items():
                info = resolucion.get(str(mid))
                if info is None or not isinstance(mkt, dict) or mkt.get("marketActive") is False:
                    continue
                precios, cambios = {}, {}
                for oid, out in (mkt.get("outcomes") or {}).items():
                    lado = info["lados"].get(str(oid))
                    jug = ((out or {}).get("players") or {}).get("0") or {}
                    p = _num(jug.get("price"))
                    if lado is None or p is None or p <= 1.0 or jug.get("active") is False:
                        continue
                    precios[lado], cambios[lado] = p, jug.get("changedAt")
                evento = "yes" if info["mercado"] == "ambos_marcan" else "over"
                contra = "no" if evento == "yes" else "under"
                if evento not in precios:
                    continue
                inv = 1.0 / precios[evento]
                sin = inv / (inv + 1.0 / precios[contra]) if contra in precios else np.nan
                filas.append({"fixtureId": str(fid), "casa": casa, "mercado": info["mercado"],
                              "linea": info["linea"], "cuota": precios[evento], "prob_implicita": inv,
                              "prob_sin_margen": sin, "obtenido": _instante(cambios[evento]) or ahora,
                              "inicio_utc": _instante(f.get("startTime")),
                              "local_api": f.get("participant1Name"), "visita_api": f.get("participant2Name")})
    return pd.DataFrame(filas, columns=COLUMNAS_CUOTAS)


COLUMNAS_SALIDA = ["fecha", "local", "visita", "mercado", "casa", "cuota", "linea", "prob_implicita",
                   "prob_sin_margen", "obtenido"]


def unir_partidos(cuotas: pd.DataFrame, partidos: pd.DataFrame, equivalencias: dict,
                  nuestros: pd.DataFrame | None = None, tolerancia_dias: int = 1):
    """Une las cuotas con nuestros partidos por nombres homologados y fecha (Chile, ±``tolerancia_dias``).

    ``nuestros``: ``fecha, local, visita`` (y opcionalmente ``temporada``); si es ``None`` se usan los propios
    partidos de OddsPapi. Los nombres de OddsPapi se homologan con ``equipos.normalizar`` (el catálogo de
    ``equivalencia_equipos``). Devuelve ``(filas, sin_equivalencia, sin_partido)``: las filas con las columnas
    de ``COLUMNAS_SALIDA`` (más ``temporada`` si ``nuestros`` la trae), los nombres de OddsPapi sin equivalencia
    y los partidos de OddsPapi que no calzan con ninguno nuestro.
    """
    nombres = {}
    if len(cuotas):
        nombres = {r.fixtureId: (r.local_api, r.visita_api, r.inicio_utc) for r in cuotas.itertuples()}
    for r in partidos.itertuples():  # los nombres de /fixtures mandan sobre los de las cuotas
        nombres[r.fixtureId] = (r.local_api, r.visita_api, r.inicio_utc)
    ours = None
    if nuestros is not None:
        ours = nuestros.copy()
        ours["fecha"] = pd.to_datetime(ours["fecha"]).dt.date
    sin_eq, sin_partido, destino = set(), [], {}
    for fid in set(cuotas["fixtureId"]) if len(cuotas) else set():
        loc, vis, inicio = nombres.get(fid, (None, None, None))
        if not loc or not vis or inicio is None or pd.isna(inicio):
            sin_partido.append(fid)
            continue
        cl, cv = equipos.normalizar(loc, equivalencias), equipos.normalizar(vis, equivalencias)
        if cl is None or cv is None:
            sin_eq |= {n for n, c in ((loc, cl), (vis, cv)) if c is None}
            continue
        fecha = inicio.tz_convert(ZONA).date()
        if ours is None:
            destino[fid] = (fecha, cl, cv, None)
            continue
        cand = ours[(ours["local"] == cl) & (ours["visita"] == cv)]
        cand = cand[[abs((f - fecha).days) <= tolerancia_dias for f in cand["fecha"]]]
        if len(cand) == 0:
            sin_partido.append(f"{loc} - {vis} ({fecha})")
            continue
        mejor = min(cand.itertuples(), key=lambda r: abs((r.fecha - fecha).days))
        destino[fid] = (mejor.fecha, cl, cv, getattr(mejor, "temporada", None))
    filas = []
    for r in cuotas.itertuples():
        d = destino.get(r.fixtureId)
        if d is None:
            continue
        fila = {"fecha": d[0], "local": d[1], "visita": d[2], "mercado": r.mercado, "casa": r.casa,
                "cuota": r.cuota, "linea": r.linea, "prob_implicita": r.prob_implicita,
                "prob_sin_margen": r.prob_sin_margen, "obtenido": r.obtenido}
        if d[3] is not None and not pd.isna(d[3]):
            fila["temporada"] = int(d[3])
        filas.append(fila)
    out = pd.DataFrame(filas, columns=COLUMNAS_SALIDA + (["temporada"] if any("temporada" in f for f in filas) else []))
    if len(out):
        out = out.drop_duplicates(["fecha", "local", "visita", "mercado", "casa"], keep="last")
        out = out.sort_values(["fecha", "local", "mercado", "casa"], kind="mergesort").reset_index(drop=True)
    return out, sorted(sin_eq), sin_partido


def hoy_chile() -> dt.date:
    return dt.datetime.now(ZONA).date()
