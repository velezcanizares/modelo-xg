"""Baja de la API pública de ESPN los partidos de otras ligas y los guarda en Supabase (E12).

Ligas (tabla ``ligas`` de la base, migración 002): ARG, BRA, ENG, ESP, ITA, GER, FRA y Chile (CHI).
Chile: FBref hasta el 2026-11-28 y ESPN desde ``FECHA_CORTE_CHI`` (2026-11-29, ver ``fuente_chile.py``). Para CHI
solo se escriben los partidos con fecha >= corte, más ``jugadores_partido`` de 2026 partido a partido (se borran
las planillas de los partidos que trae ESPN, de cualquier fuente, y se insertan las de ESPN; las de partidos que ESPN
descarta se conservan). Una temporada anterior al corte no escribe nada.
Los scripts FBref (``bajar_soccerdata.py``, ``extraer_eventos_fbref.py``) quedaron solo para consulta.

Por liga y temporada llena, con la columna ``liga``:
    partidos                      un partido jugado por fila (marcador final, torneo y fase)
    fbref_calendario              calendario completo con jornada, árbitro, estadio y partidos por jugar
    eventos_partido               goles, penales, goles en contra, amarillas, segundas amarillas y rojas
    estadisticas_equipo_partido   posesión, faltas, córners, centros, intercepciones, fueras de juego,
                                  tiros, tiros al arco y atajadas
    jugadores_partido             minutos, goles, asistencias, penales, tiros y tarjetas por jugador
    equivalencia_equipos          nombre de ESPN -> nombre canónico (el mismo nombre de ESPN)

Definiciones:
- Temporada = año en que empieza: en Europa, 2025 es la 2025-26. Fechas en hora local de la liga.
- Jornada (``wk``): ESPN no la publica. Es el número de partido de cada equipo en la fase regular del
  torneo; un partido toma el mayor de sus dos equipos. Un partido postergado queda en una jornada posterior.
- Argentina: ``torneo`` = Apertura o Clausura; los playoffs quedan con ``fase`` = Octavos, Cuartos, Semifinal
  o Final (desde el código de temporada de ESPN). Cuando el año tiene torneos, ``temporada`` = año*10 + torneo
  (1 Apertura, 2 sus playoffs, 3 Clausura, 4 sus playoffs; ver ``codigo_temporada``), para que la clave
  temporada-local-visita de la app no se repita.
- Minutos por jugador: titular desde el 0 o suplente desde su minuto de ingreso, hasta su salida, su roja
  o el 90. El alargue de playoffs se anota como 90+n.
- Control: los goles de los eventos de cada equipo deben coincidir con el marcador; los partidos que no
  cuadran se informan y no se suben.

Uso (la clave SECRETA solo hace falta para escribir; ESPN no pide clave):
    python3 bajar_espn.py ARG 2025 --simular        # baja, valida y muestra conteos; no escribe
    python3 bajar_espn.py ARG 2024 2025 2026        # reemplaza esas temporadas de ARG en la base
    python3 bajar_espn.py --todas 2025 2026         # todas las ligas ESPN
    python3 bajar_espn.py ARG 2026 --escudos        # además, guarda en escudos/ los escudos que falten
Las respuestas se guardan en ``cache_espn/`` (no se vuelven a pedir los partidos terminados).
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

CARPETA = Path(__file__).parent
for _p in (CARPETA / "supabase", CARPETA.parent / "supabase"):
    if _p.exists():
        sys.path.insert(0, str(_p))
sys.path.insert(0, str(CARPETA))
from fuente_chile import FECHA_CORTE_CHI, TEMPORADA_PLANILLAS_ESPN_CHI  # noqa: E402

BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer"
CACHE = CARPETA / "cache_espn"

LIGAS = {
    # código: (código ESPN, zona horaria, temporada cruzada)
    "ARG": ("arg.1", "America/Argentina/Buenos_Aires", False),
    "BRA": ("bra.1", "America/Sao_Paulo", False),
    "ENG": ("eng.1", "Europe/London", True),
    "ESP": ("esp.1", "Europe/Madrid", True),
    "ITA": ("ita.1", "Europe/Rome", True),
    "GER": ("ger.1", "Europe/Berlin", True),
    "FRA": ("fra.1", "Europe/Paris", True),
    # Chile: ESPN desde FECHA_CORTE_CHI (antes, FBref)
    "CHI": ("chi.1", "America/Santiago", False),
}
LIGAS_ESPN = list(LIGAS)
# Nombres que chocan con un equipo de otra liga de la base (la app identifica equipos y escudos por nombre)
RENOMBRES = {("ENG", "Everton"): "Everton FC"}
TERMINADOS = {"STATUS_FULL_TIME", "STATUS_FINAL", "STATUS_FINAL_AET", "STATUS_FINAL_PEN", "STATUS_FINAL_ET"}
FIN = {"STATUS_FINAL_AET": "AET", "STATUS_FINAL_ET": "AET", "STATUS_FINAL_PEN": "PEN"}
TIPO_GOL = {"penalty---scored": "penal", "own-goal": "gol_en_contra"}
STATS = {"possessionPct": "posesion", "foulsCommitted": "faltas", "wonCorners": "corners",
         "totalCrosses": "centros", "interceptions": "intercepciones", "offsides": "fueras_de_juego",
         "totalShots": "tiros", "shotsOnTarget": "tiros_al_arco", "saves": "atajadas"}

COLS_PARTIDOS = ["liga", "temporada", "fecha", "local", "visita", "goles_local", "goles_visita", "neutral",
                 "fin_partido", "total_goles", "torneo", "fase"]
COLS_CAL = ["liga", "temporada", "wk", "dia", "fecha", "hora", "local", "marcador", "visita", "asistencia",
            "estadio", "arbitro", "match_report", "notas", "torneo", "fase"]
COLS_EVENTOS = ["liga", "temporada", "fecha", "match_id", "local", "visita", "equipo", "jugador", "tipo",
                "minuto", "minuto_extra"]
COLS_STATS = ["liga", "temporada", "fecha", "match_id", "local", "visita", "equipo", "condicion",
              *STATS.values()]
COLS_JUG = ["liga", "temporada", "fecha", "local", "visita", "marcador", "match_id", "equipo", "condicion",
            "jugador", "jugador_id", "titular", "posicion", "minutes", "goals", "assists", "pens_made",
            "pens_att", "shots", "shots_on_target", "cards_yellow", "cards_red"]


# ------------------------------------------------------------------ descarga
def _get(url: str, intentos: int = 4) -> dict:
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (modelo-xg)",
                                                       "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            if i == intentos - 1:
                raise
            time.sleep(2 * (i + 1))
    raise RuntimeError("inalcanzable")


def _cacheado(ruta: Path, url: str, guardar) -> dict:
    if ruta.is_file():
        return json.loads(ruta.read_text(encoding="utf-8"))
    d = _get(url)
    if guardar(d):
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(d), encoding="utf-8")
    return d


def fecha_sonda(temporada: int, cruzada: bool) -> str:
    """Una fecha dentro de la temporada, para pedir su calendario a ESPN."""
    return f"{temporada}1101" if cruzada else f"{temporada}0601"


def calendario_fechas(liga: str, temporada: int) -> list[str]:
    espn, _, cruzada = LIGAS[liga]
    d = _get(f"{BASE}/{espn}/scoreboard?dates={fecha_sonda(temporada, cruzada)}")
    lg = d["leagues"][0]
    if int(lg["season"]["year"]) != temporada:
        raise RuntimeError(f"{liga} {temporada}: ESPN devolvió la temporada {lg['season']['year']}")
    return sorted({c[:10].replace("-", "") for c in lg.get("calendar", []) if isinstance(c, str)})


def eventos_temporada(liga: str, temporada: int, hilos: int = 8) -> list[dict]:
    """Eventos (resumen del scoreboard) de la temporada, sin repetir."""
    espn = LIGAS[liga][0]
    fechas = calendario_fechas(liga, temporada)

    def uno(f):
        return _get(f"{BASE}/{espn}/scoreboard?dates={f}").get("events", [])

    vistos = {}
    with cf.ThreadPoolExecutor(hilos) as ex:
        for evs in ex.map(uno, fechas):
            for e in evs:
                if int(e.get("season", {}).get("year", -1)) == temporada:
                    vistos[e["id"]] = e
    return sorted(vistos.values(), key=lambda e: e["date"])


def resumenes(liga: str, eventos: list[dict], hilos: int = 8) -> dict[str, dict]:
    espn = LIGAS[liga][0]
    terminados = [e for e in eventos if e["status"]["type"]["name"] in TERMINADOS]

    def uno(e):
        ruta = CACHE / liga / f"{e['id']}.json"
        d = _cacheado(ruta, f"{BASE}/{espn}/summary?event={e['id']}",
                      lambda d: d.get("header", {}).get("competitions", [{}])[0]
                      .get("status", {}).get("type", {}).get("completed", False))
        return e["id"], d

    def seguro(e):
        try:
            return uno(e)
        except Exception as err:  # noqa: BLE001 - ESPN a veces responde vacío; se informa y se sigue
            print(f"  sin resumen para el partido {e['id']} ({e.get('name', '')}): {err}")
            return e["id"], None

    with cf.ThreadPoolExecutor(hilos) as ex:
        return {k: v for k, v in ex.map(seguro, terminados) if v is not None}


# ------------------------------------------------------------------ lectura (pura)
def parse_minuto(texto: str | None) -> tuple[int | None, int]:
    """"45'+3'" -> (45, 3); "105'" -> (90, 15) (alargue como 90+n); "" -> (None, 0)."""
    if not texto:
        return None, 0
    m = re.match(r"\s*(\d+)'?\s*(?:\+\s*(\d+))?", str(texto))
    if not m:
        return None, 0
    minuto, extra = int(m.group(1)), int(m.group(2) or 0)
    if minuto > 90:
        return 90, minuto - 90 + extra
    return minuto, extra


RONDAS = {"round-of-32": "Dieciseisavos", "round-of-16": "Octavos", "quarterfinals": "Cuartos",
          "semifinals": "Semifinal", "final": "Final", "playoff": "Playoff", "relegation": "Promoción"}


def _torneo_fase(evento: dict, liga: str) -> tuple[str | None, str]:
    """Torneo (Apertura/Clausura en Argentina) y fase, desde el código de temporada de ESPN.

    ESPN marca las rondas eliminatorias en el código: «apertura---round-of-16», «clausura---final».
    """
    slug = (evento.get("season", {}).get("slug") or "").lower()
    torneo = None
    if "apertura" in slug:
        torneo = "Apertura"
    elif "clausura" in slug:
        torneo = "Clausura"
    if "---" not in slug:
        return torneo, "regular"
    ronda = slug.split("---", 1)[1]
    return torneo, RONDAS.get(ronda, ronda.replace("-", " ").capitalize())


CODIGO_TORNEO = {("Apertura", False): 1, ("Apertura", True): 2, ("Clausura", False): 3, ("Clausura", True): 4}
NOMBRE_TORNEO = {1: "Apertura", 2: "Apertura (playoffs)", 3: "Clausura", 4: "Clausura (playoffs)"}


def codigo_temporada(temporada: int, torneo: str | None, fase: str) -> int:
    """Año, o año*10 + torneo cuando la liga juega dos torneos (Argentina: 20251 = 2025 Apertura).

    Así la clave temporada-local-visita, que usa toda la app, no se repite: en un mismo año dos equipos
    pueden jugar dos veces con la misma localía (Apertura y Clausura, o fase regular y playoffs).
    """
    if torneo is None:
        return int(temporada)
    return int(temporada) * 10 + CODIGO_TORNEO[(torneo, fase != "regular")]


def nombre_temporada(codigo: int) -> str:
    """20251 -> «2025 Apertura»; 2025 -> «2025»."""
    c = int(codigo)
    return f"{c // 10} {NOMBRE_TORNEO[c % 10]}" if c > 9999 else str(c)


def _fecha_local(iso: str, zona: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ZoneInfo(zona))


def fecha_evento(evento: dict, liga: str):
    """Fecha local (``date``) del partido en la zona de la liga."""
    return _fecha_local(evento["date"], LIGAS[liga][1]).date()


def leer_partido(evento: dict, resumen: dict | None, liga: str, temporada: int) -> dict:
    """Todas las filas de un partido. Sin resumen (partido por jugar) solo trae la del calendario."""
    zona = LIGAS[liga][1]
    comp = evento["competitions"][0]
    lados = {c["homeAway"]: c for c in comp["competitors"]}
    def nombre(t):
        return RENOMBRES.get((liga, t["displayName"]), t["displayName"])

    local, visita = nombre(lados["home"]["team"]), nombre(lados["away"]["team"])
    ids = {lados["home"]["team"]["id"]: local, lados["away"]["team"]["id"]: visita}
    fl = _fecha_local(evento["date"], zona)
    fecha = fl.date().isoformat()
    torneo, fase = _torneo_fase(evento, liga)
    estado = evento["status"]["type"]["name"]
    jugado = estado in TERMINADOS and resumen is not None
    gl = int(lados["home"].get("score") or 0) if jugado else None
    gv = int(lados["away"].get("score") or 0) if jugado else None
    gi = (resumen or {}).get("gameInfo", {})
    arbitros = [o.get("fullName") for o in gi.get("officials", []) if o.get("fullName")]
    base = {"liga": liga, "temporada": codigo_temporada(temporada, torneo, fase), "fecha": fecha, "local": local,
            "visita": visita}
    out = {
        "id": evento["id"], "jugado": jugado, "local": local, "visita": visita, "torneo": torneo, "fase": fase,
        "calendario": {**base, "wk": None, "dia": fl.strftime("%a"), "hora": fl.strftime("%H:%M"),
                       "marcador": f"{gl}–{gv}" if jugado else None, "asistencia": gi.get("attendance") or None,
                       "estadio": (gi.get("venue") or comp.get("venue") or {}).get("fullName"),
                       "arbitro": arbitros[0] if arbitros else None,
                       "match_report": f"https://www.espn.com/soccer/match/_/gameId/{evento['id']}",
                       "notas": None, "torneo": torneo, "fase": fase},
        "partido": None, "eventos": [], "stats": [], "jugadores": [],
    }
    if not jugado:
        return out
    out["partido"] = {**base, "goles_local": gl, "goles_visita": gv, "neutral": int(bool(comp.get("neutralSite"))),
                      "fin_partido": FIN.get(estado, "F"), "total_goles": gl + gv, "torneo": torneo, "fase": fase}
    mid = f"espn_{evento['id']}"
    ev_base = {**base, "match_id": mid}
    amarillas = set()
    for e in resumen.get("keyEvents", []):
        t = (e.get("type") or {}).get("type") or ""
        jug = [p["athlete"]["displayName"] for p in e.get("participants", []) if p.get("athlete")]
        equipo = ids.get(str((e.get("team") or {}).get("id")))
        minuto, extra = parse_minuto((e.get("clock") or {}).get("displayValue"))
        if minuto is None or equipo is None:
            continue
        if t.startswith("goal") or t in TIPO_GOL:
            tipo = TIPO_GOL.get(t, "gol")
            if t.startswith("penalty") and t != "penalty---scored":
                continue
            # en el autogol ESPN ya pone el equipo que se beneficia, igual que FBref
            out["eventos"].append({**ev_base, "equipo": equipo, "jugador": jug[0] if jug else None, "tipo": tipo,
                                   "minuto": minuto, "minuto_extra": extra})
        elif t == "yellow-card":
            clave = (equipo, jug[0] if jug else None)
            tipo = "segunda_amarilla" if clave in amarillas else "amarilla"
            amarillas.add(clave)
            out["eventos"].append({**ev_base, "equipo": equipo, "jugador": clave[1], "tipo": tipo,
                                   "minuto": minuto, "minuto_extra": extra})
        elif t == "red-card":
            clave = (equipo, jug[0] if jug else None)
            texto = (e.get("text") or "").lower()
            doble = clave in amarillas or "second yellow" in texto
            if doble and any(x["tipo"] == "segunda_amarilla" and x["jugador"] == clave[1] for x in out["eventos"]):
                continue  # la segunda amarilla ya quedó anotada
            out["eventos"].append({**ev_base, "equipo": equipo, "jugador": clave[1],
                                   "tipo": "segunda_amarilla" if doble else "roja",
                                   "minuto": minuto, "minuto_extra": extra})
    for t in (resumen.get("boxscore") or {}).get("teams", []):
        equipo = ids.get(str(t["team"]["id"]))
        if equipo is None:
            continue
        vals = {s["name"]: s.get("displayValue") for s in t.get("statistics", [])}
        fila = {**ev_base, "equipo": equipo, "condicion": "local" if equipo == local else "visita"}
        for k, col in STATS.items():
            v = pd.to_numeric(vals.get(k), errors="coerce")
            fila[col] = None if pd.isna(v) else (int(round(v)) if col == "posesion" else int(v))
        out["stats"].append(fila)
    penales = {}
    for x in out["eventos"]:
        if x["tipo"] == "penal":
            penales[(x["equipo"], x["jugador"])] = penales.get((x["equipo"], x["jugador"]), 0) + 1
    marcador = f"{gl}–{gv}"
    for r in resumen.get("rosters", []):
        equipo = ids.get(str(r.get("team", {}).get("id")))
        if equipo is None:
            continue
        for p in r.get("roster", []):
            st = {s["name"]: s.get("value") for s in p.get("stats", [])}
            if not (st.get("appearances") or p.get("starter") or p.get("subbedIn")):
                continue
            nombre = p["athlete"]["displayName"]
            out["jugadores"].append({
                **ev_base, "marcador": marcador, "equipo": equipo,
                "condicion": "local" if equipo == local else "visita", "jugador": nombre,
                "jugador_id": str(p["athlete"].get("id") or ""), "titular": int(bool(p.get("starter"))),
                "posicion": (p.get("position") or {}).get("abbreviation"), "minutes": minutos_jugador(p),
                "goals": int(st.get("totalGoals") or 0), "assists": int(st.get("goalAssists") or 0),
                "pens_made": penales.get((equipo, nombre), 0), "pens_att": penales.get((equipo, nombre), 0),
                "shots": int(st.get("totalShots") or 0), "shots_on_target": int(st.get("shotsOnTarget") or 0),
                "cards_yellow": int(st.get("yellowCards") or 0), "cards_red": int(st.get("redCards") or 0),
            })
    return out


def minutos_jugador(p: dict, fin: int = 90) -> int:
    """Minutos jugados según titularidad, cambios y roja (ver definiciones del módulo)."""
    entrada = 0 if p.get("starter") else None
    salida = None
    for jugada in p.get("plays", []) or []:
        m, _ = parse_minuto((jugada.get("clock") or {}).get("displayValue"))
        if m is None:
            continue
        if jugada.get("substitution"):
            if entrada is None and p.get("subbedIn"):
                entrada = m
            elif p.get("subbedOut"):
                salida = m
        if jugada.get("redCard"):
            salida = m if salida is None else min(salida, m)
    if entrada is None:
        return 0 if not p.get("subbedIn") else 1
    return max(1 if p.get("subbedIn") or p.get("starter") else 0, (salida if salida is not None else fin) - entrada)


def es_consistente(partido: dict) -> bool:
    """Los goles de los eventos de cada equipo coinciden con el marcador."""
    if not partido["jugado"]:
        return True
    p = partido["partido"]
    goles = {partido["local"]: 0, partido["visita"]: 0}
    for e in partido["eventos"]:
        if e["tipo"] in ("gol", "penal", "gol_en_contra") and e["equipo"] in goles:
            goles[e["equipo"]] += 1
    return goles[partido["local"]] == p["goles_local"] and goles[partido["visita"]] == p["goles_visita"]


def jornadas(partidos: list[dict]) -> dict[str, int]:
    """Jornada aproximada por partido (id -> n) en la fase regular de cada torneo (ver definiciones)."""
    cuenta: dict[tuple, int] = {}
    out = {}
    for p in sorted(partidos, key=lambda x: (x["calendario"]["fecha"], x["calendario"]["hora"] or "", x["id"])):
        if p["fase"] != "regular":
            continue
        t = p["torneo"]
        kl = cuenta[(t, p["local"])] = cuenta.get((t, p["local"]), 0) + 1
        kv = cuenta[(t, p["visita"])] = cuenta.get((t, p["visita"]), 0) + 1
        out[p["id"]] = max(kl, kv)
    return out


def construir_tablas(partidos: list[dict]) -> tuple[dict[str, pd.DataFrame], list[dict]]:
    """DataFrames por tabla, sin los partidos inconsistentes (que se devuelven aparte)."""
    malos = [p for p in partidos if not es_consistente(p)]
    ids_malos = {p["id"] for p in malos}
    buenos = [p for p in partidos if p["id"] not in ids_malos]
    wk = jornadas(buenos)
    cal = []
    for p in buenos:
        fila = dict(p["calendario"])
        fila["wk"] = str(wk[p["id"]]) if p["id"] in wk else None
        cal.append(fila)
    tablas = {
        "partidos": pd.DataFrame([p["partido"] for p in buenos if p["partido"]], columns=COLS_PARTIDOS),
        "fbref_calendario": pd.DataFrame(cal, columns=COLS_CAL),
        "eventos_partido": pd.DataFrame([e for p in buenos for e in p["eventos"]], columns=COLS_EVENTOS),
        "estadisticas_equipo_partido": pd.DataFrame([s for p in buenos for s in p["stats"]], columns=COLS_STATS),
        "jugadores_partido": pd.DataFrame([j for p in buenos for j in p["jugadores"]], columns=COLS_JUG),
    }
    # un mismo partido no puede repetirse (clave única fecha, local, visita)
    tablas["partidos"] = tablas["partidos"].drop_duplicates(["fecha", "local", "visita"])
    tablas["fbref_calendario"] = tablas["fbref_calendario"].drop_duplicates(["fecha", "local", "visita"])
    return tablas, malos


def catalogo(tablas: dict[str, pd.DataFrame], liga: str) -> pd.DataFrame:
    nombres = sorted(set(tablas["fbref_calendario"]["local"]) | set(tablas["fbref_calendario"]["visita"]))
    return pd.DataFrame({"nombre_fuente": nombres, "nombre": nombres, "liga": liga})


# ------------------------------------------------------------------ escudos
ESCUDOS = CARPETA / "escudos"
LADO_ESCUDO = 160


def logos(eventos: list[dict], liga: str | None = None) -> dict[str, str]:
    """{nombre del equipo: URL del escudo} según los eventos del scoreboard."""
    out = {}
    for e in eventos:
        for c in e.get("competitions", [{}])[0].get("competitors", []):
            t = c.get("team", {})
            url = t.get("logo") or (f"https://a.espncdn.com/i/teamlogos/soccer/500/{t['id']}.png" if t.get("id") else None)
            if t.get("displayName") and url:
                out[RENOMBRES.get((liga, t["displayName"]), t["displayName"])] = url
    return out


def bajar_escudos(urls: dict[str, str], carpeta: Path = ESCUDOS) -> int:
    """Guarda los escudos que faltan como PNG de ``LADO_ESCUDO`` px, con el nombre que usa la app."""
    sys.path.insert(0, str(CARPETA / "app"))
    import io  # noqa: PLC0415

    import escudos  # noqa: PLC0415
    from PIL import Image  # noqa: PLC0415
    nuevos = 0
    for equipo, url in sorted(urls.items()):
        destino = carpeta / escudos.nombre_archivo(equipo)
        if destino.is_file():
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (modelo-xg)"})
            img = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())).convert("RGBA")
        except Exception as e:  # noqa: BLE001 - un escudo que falta no frena la carga
            print(f"  sin escudo para {equipo}: {e}")
            continue
        img.thumbnail((LADO_ESCUDO, LADO_ESCUDO))
        carpeta.mkdir(exist_ok=True)
        img.save(destino, optimize=True)
        nuevos += 1
    return nuevos


# ------------------------------------------------------------------ programa
ULTIMOS_EVENTOS: list[dict] = []


def homologar_partido(p: dict, nombres: dict[str, str]) -> dict | None:
    """Pone los nombres del catálogo en todas las filas del partido; None si algún equipo no está."""
    if p["local"] not in nombres or p["visita"] not in nombres:
        return None
    m = nombres
    p = {**p, "local": m[p["local"]], "visita": m[p["visita"]]}
    for clave in ("partido", "calendario"):
        if p.get(clave):
            p[clave] = {**p[clave], "local": m.get(p[clave]["local"], p[clave]["local"]),
                        "visita": m.get(p[clave]["visita"], p[clave]["visita"])}
    for clave in ("eventos", "stats", "jugadores"):
        p[clave] = [{**f, "local": p["local"], "visita": p["visita"], "equipo": m.get(f["equipo"], f["equipo"])}
                    for f in p[clave]]
    return p


def homologar_partidos(partidos: list[dict], catalogo: dict[str, str]) -> list[dict]:
    """Chile: nombres canónicos del catálogo en todas las filas (local, visita, equipo). Si algún equipo no
    está, ``EquipoSinEquivalencia`` («Equipos sin equivalencia: [...]») y no se devuelve nada."""
    import equipos  # noqa: PLC0415
    mapa = {n: equipos.normalizar(n, catalogo) for p in partidos for n in (p["local"], p["visita"])}
    faltan = sorted(n for n, c in mapa.items() if c is None)
    if faltan:
        raise equipos.EquipoSinEquivalencia(f"Equipos sin equivalencia: {faltan}")
    return [homologar_partido(p, mapa) for p in partidos]


def procesar(liga: str, temporada: int) -> tuple[dict[str, pd.DataFrame], list[dict]]:
    evs = eventos_temporada(liga, temporada)
    ULTIMOS_EVENTOS[:] = evs
    res = resumenes(liga, evs)
    partidos = [leer_partido(e, res.get(e["id"]), liga, temporada) for e in evs]
    if liga == "CHI":  # mismos nombres que la historia FBref, para que los partidos crucen
        import equipos  # noqa: PLC0415
        partidos = homologar_partidos(partidos, equipos.cargar_equivalencias("csv"))
    return construir_tablas(partidos)


def borrar_desde_corte(db, tabla: str, liga: str, temporada: int, fechas_nuevas) -> None:
    """Borra de Chile las filas con fecha >= corte de la temporada (cualquier fuente), incluidas las de
    ``fechas_nuevas``. Nunca toca una fecha anterior al corte."""
    corte = FECHA_CORTE_CHI.isoformat()
    previas = db.leer(tabla, liga=liga, temporada=int(temporada), columnas="fecha")
    fechas = {str(f)[:10] for f in list(previas.get("fecha", [])) + list(fechas_nuevas)}
    fechas = sorted(f for f in fechas if f >= corte)
    if fechas:
        db.borrar(tabla, "fecha", fechas, liga=liga, temporada=int(temporada))


def alinear_columnas(db, tabla: str, df: pd.DataFrame, liga: str, temporada: int) -> pd.DataFrame:
    """``df`` solo con columnas que la tabla ya tiene para esa liga y temporada (con la base real son todas;
    así las filas escritas no agregan columnas a las que ya estaban)."""
    previas = db.leer(tabla, liga=liga, temporada=int(temporada))
    if not len(previas):
        return df
    return df[[c for c in df.columns if c in previas.columns]]


def recortar_chile(tablas: dict[str, pd.DataFrame], temporada: int) -> dict[str, pd.DataFrame]:
    """Lo que se escribe de Chile: filas con fecha >= corte; planillas de 2026 sin recortar."""
    corte = FECHA_CORTE_CHI.isoformat()
    out = {}
    for nombre, df in tablas.items():
        entera = nombre == "jugadores_partido" and int(temporada) == TEMPORADA_PLANILLAS_ESPN_CHI
        out[nombre] = df if entera else df[df["fecha"].astype(str) >= corte].reset_index(drop=True)
    return out


class CargaIncompleta(Exception):
    """ESPN no trajo partidos que ya están en la base: escribir borraría datos que no se reponen."""


def _claves(df: pd.DataFrame) -> set[tuple[str, str, str]]:
    if not len(df):
        return set()
    return {(str(f)[:10], l, v) for f, l, v in df[["fecha", "local", "visita"]].itertuples(index=False)}


def revisar_carga_completa(db, tablas: dict[str, pd.DataFrame], temporada: int) -> None:
    """Antes de borrar nada: todo partido jugado de Chile que ya está en la base desde el corte tiene que venir en
    ``tablas`` (los por jugar del calendario pueden reprogramarse; las planillas de la temporada de planillas ESPN se
    reemplazan partido a partido y no se revisan). Si no, ``CargaIncompleta``."""
    corte = FECHA_CORTE_CHI.isoformat()
    revisar = ["partidos", "fbref_calendario", "eventos_partido", "estadisticas_equipo_partido",
               "jugadores_partido"]
    for tabla in revisar:
        if tabla == "jugadores_partido" and int(temporada) == TEMPORADA_PLANILLAS_ESPN_CHI:
            continue  # se reemplazan partido a partido: lo que ESPN no trae se conserva (L44)
        calendario = tabla == "fbref_calendario"
        previas = db.leer(tabla, liga="CHI", temporada=int(temporada),
                          columnas="fecha,local,visita" + (",marcador" if calendario else ""))
        if calendario and "marcador" in previas:  # un partido por jugar puede reprogramarse (L44)
            previas = previas[previas["marcador"].fillna("").astype(str).str.strip() != ""]
        previas = {k for k in _claves(previas) if k[0] >= corte}
        faltan = sorted(previas - _claves(tablas[tabla]))
        if faltan:
            raise CargaIncompleta(
                f"CHI {temporada}: no se escribe nada; ESPN no trajo {len(faltan)} partidos que ya están en "
                f"{tabla}: " + ", ".join(f"{l}–{v} ({f})" for f, l, v in faltan[:8]) + (", …" if len(faltan) > 8 else ""))


def reemplazar_planillas_por_partido(db, jug: pd.DataFrame, temporada: int) -> int:
    """Planillas de Chile de la temporada: borra las de los partidos que trae ``jug`` (de cualquier fuente,
    por ``match_id``) e inserta las de ESPN. Las de partidos que ESPN no trae (por ejemplo, los que no cuadran
    con su marcador) se conservan, así cada partido queda con una sola fuente y no se pierde nada (L44)."""
    previas = db.leer("jugadores_partido", liga="CHI", temporada=int(temporada),
                      columnas="fecha,local,visita,match_id")
    nuevas = _claves(jug)
    if len(previas):
        de_nuevas = [(str(f)[:10], l, v) in nuevas
                     for f, l, v in previas[["fecha", "local", "visita"]].itertuples(index=False)]
        ids = sorted(set(previas.loc[de_nuevas, "match_id"].astype(str)))
        if ids:
            db.borrar("jugadores_partido", "match_id", ids, liga="CHI", temporada=int(temporada))
    return db.subir("jugadores_partido", jug)


def escribir_chile(tablas: dict[str, pd.DataFrame], temporada: int) -> None:
    """``tablas`` ya recortadas con ``recortar_chile``. Antes de escribir, ``revisar_carga_completa``."""
    import db_supabase as db  # noqa: PLC0415
    revisar_carga_completa(db, tablas, temporada)
    for tabla in ("partidos", "fbref_calendario", "eventos_partido", "estadisticas_equipo_partido"):
        df = tablas[tabla]
        borrar_desde_corte(db, tabla, "CHI", temporada, df["fecha"])
        if len(df):
            if tabla in ("fbref_calendario", "estadisticas_equipo_partido"):
                df = alinear_columnas(db, tabla, df, "CHI", temporada)
            db.subir(tabla, df, "fecha,local,visita" if tabla == "partidos" else None)
        print(f"  {tabla}: {len(df)} filas desde {FECHA_CORTE_CHI}")
    jug = tablas["jugadores_partido"]
    if len(jug) and int(temporada) == TEMPORADA_PLANILLAS_ESPN_CHI:
        n = reemplazar_planillas_por_partido(db, jug, temporada)
    elif len(jug):
        borrar_desde_corte(db, "jugadores_partido", "CHI", temporada, jug["fecha"])
        n = db.subir("jugadores_partido", jug)
    else:
        n = 0
    print(f"  jugadores_partido: {n} filas")


def escribir(tablas: dict[str, pd.DataFrame], liga: str, temporada: int) -> None:
    import db_supabase as db  # noqa: PLC0415
    if liga == "CHI":
        return escribir_chile(recortar_chile(tablas, temporada), temporada)
    codigos = sorted(set(tablas["fbref_calendario"]["temporada"]) | {temporada})
    for tabla in ("partidos", "fbref_calendario", "eventos_partido", "estadisticas_equipo_partido",
                  "jugadores_partido"):
        df = tablas[tabla]
        n = 0
        for c in codigos:  # el año y, en Argentina, sus códigos por torneo (20251...20254)
            n += db.reemplazar(tabla, df[df["temporada"] == c], liga=liga, temporada=int(c))
        print(f"  {tabla}: {n} filas")
    db.subir("equivalencia_equipos", catalogo(tablas, liga), conflicto="nombre_fuente")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("args", nargs="*", help="LIGA TEMPORADA [TEMPORADA ...]")
    ap.add_argument("--todas", action="store_true", help="todas las ligas ESPN")
    ap.add_argument("--simular", action="store_true", help="no escribe en Supabase")
    ap.add_argument("--escudos", action="store_true", help="además, guarda en escudos/ los que falten")
    a = ap.parse_args(argv)
    if a.todas:
        ligas, temporadas = list(LIGAS_ESPN), [int(x) for x in a.args]
    else:
        if len(a.args) < 2 or a.args[0].upper() not in LIGAS_ESPN:
            ap.error(f"uso: LIGA TEMPORADA ...  (ligas: {', '.join(LIGAS_ESPN)})")
        ligas, temporadas = [a.args[0].upper()], [int(x) for x in a.args[1:]]
    errores = 0
    for liga in ligas:
        for t in temporadas:
            t0 = time.time()
            try:
                tablas, malos = procesar(liga, t)
            except Exception as e:  # noqa: BLE001 - se informa y sigue con la próxima
                print(f"{liga} {t}: error al bajar: {e}")
                errores += 1
                continue
            n = {k: len(v) for k, v in tablas.items()}
            por_jugar = tablas["fbref_calendario"]["marcador"].isna().sum()
            print(f"{liga} {t}: {n['partidos']} jugados, {por_jugar} por jugar, {n['eventos_partido']} eventos, "
                  f"{n['estadisticas_equipo_partido']} filas de estadísticas, {n['jugadores_partido']} jugadores "
                  f"({time.time() - t0:.0f} s)")
            if malos:
                print(f"  {len(malos)} partidos no cuadran con su marcador y no se suben: "
                      + ", ".join(f"{p['local']}–{p['visita']} ({p['calendario']['fecha']})" for p in malos[:8]))
            if a.escudos:
                print(f"  escudos nuevos: {bajar_escudos(logos(ULTIMOS_EVENTOS, liga))}")
            if liga == "CHI":
                rec = recortar_chile(tablas, t)
                if not any(len(df) for df in rec.values()):
                    if not a.simular and t >= FECHA_CORTE_CHI.year:  # ESPN vacío con datos ya cargados (S8)
                        import db_supabase as db  # noqa: PLC0415
                        try:
                            revisar_carga_completa(db, rec, t)
                        except CargaIncompleta as e:
                            print(e)
                            errores += 1
                            continue
                    print(f"  CHI {t}: nada que escribir; antes del {FECHA_CORTE_CHI} Chile es de FBref")
                    continue
                print(f"  CHI {t}: se escribe solo desde el {FECHA_CORTE_CHI} ({len(rec['partidos'])} partidos)"
                      + (", más las planillas de toda la temporada" if t == TEMPORADA_PLANILLAS_ESPN_CHI else ""))
                if not a.simular:
                    try:
                        escribir(tablas, liga, t)
                    except CargaIncompleta as e:
                        print(e)
                        errores += 1
            elif not a.simular and n["partidos"]:
                escribir(tablas, liga, t)
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
