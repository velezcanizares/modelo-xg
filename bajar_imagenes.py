"""Baja los escudos de los equipos y las fotos de los jugadores de la liga chilena que juegan hoy.

Uso (en tu Mac, en la carpeta de este script; solo usa Python estándar, no hay que instalar nada):
    python3 bajar_imagenes.py                      # equipos con partido hoy: escudos + fotos
    python3 bajar_imagenes.py --fecha 2026-12-06   # equipos con partido en otra fecha
    python3 bajar_imagenes.py --todos              # todos los equipos de la liga
    python3 bajar_imagenes.py --solo-escudos       # solo escudos (rápido)
    python3 bajar_imagenes.py --equipo "Colo-Colo" --equipo "U. de Chile"
    python3 bajar_imagenes.py --probar             # muestra qué bajaría, sin guardar imágenes

Fuentes (gratuitas, sin registro):
  * ESPN (site.api.espn.com, liga "chi.1"): partidos del día, escudos, plantel, y la
    formación del partido cuando ya está publicada (~1 hora antes del inicio).
  * TheSportsDB (clave pública "123"): escudo y fotos de jugadores cuando ESPN no las tiene.
    Con una clave Patreon propia se pasa con --clave-tsdb o la variable THESPORTSDB_KEY.

Qué es "juegan hoy": si ESPN ya publicó la formación del partido se usan los convocados
(titulares y suplentes); si no, el plantel completo de cada equipo que juega ese día.

Salida (junto a este script):
    escudos/<equipo>.png
    jugadores/<equipo>/<jugador>.<ext>
    jugadores/indice_jugadores.csv     una fila por jugador: equipo, nombre, dorsal, posición,
                                       titular, fuente de la foto, url y archivo ('' si no hay foto)
Los nombres de equipo son los canónicos de equivalencia_equipos.csv (p. ej. "U. de Chile"),
pasados a un nombre de archivo sin tildes ni espacios (u_de_chile.png).

Lo ya bajado no se vuelve a pedir: las respuestas de las API quedan en cache_imagenes/
(se renuevan cada 12 horas) y una imagen que ya existe no se descarga otra vez (--forzar la
reemplaza). Se espera 2,1 s entre llamadas a TheSportsDB (límite gratis: 30 por minuto) y,
si una API responde 429 o 5xx, se reintenta con espera creciente.

AVISO: los escudos y las fotos tienen derechos de autor de sus dueños (clubes, ligas,
fotógrafos, ESPN, TheSportsDB). Úsalos solo para uso personal y analítico; no los publiques
ni los redistribuyas.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CARPETA = Path(__file__).parent
EQUIVALENCIAS = CARPETA / "equivalencia_equipos.csv"
CACHE = CARPETA / "cache_imagenes"
DIR_ESCUDOS = CARPETA / "escudos"
DIR_JUGADORES = CARPETA / "jugadores"
INDICE = DIR_JUGADORES / "indice_jugadores.csv"

ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer/chi.1"
TSDB = "https://www.thesportsdb.com/api/v1/json/{clave}"
TSDB_LIGA = "Chilean Primera Division"
HORAS_CACHE = 12
ESPERA = {"espn": 0.5, "tsdb": 2.1, "img": 0.3}
AGENTE = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) bajar_imagenes/1.0"

# Nombres de las API que no están en equivalencia_equipos.csv -> nombre canónico.
# (Se comparan sin tildes, mayúsculas ni signos.)
ALIAS = {
    "universidad de chile": "U. de Chile",
    "u de chile": "U. de Chile",
    "universidad catolica": "U. Católica",
    "u catolica": "U. Católica",
    "universidad de concepcion": "U. de Concepción",
    "colo colo": "Colo-Colo",
    "ohiggins": "O'Higgins",
    "o higgins": "O'Higgins",
    "nublense": "Ñublense",
    "curico unido": "Curicó Unido",
    "la serena": "Deportes La Serena",
    "copiapo": "Deportes Copiapó",
    "deportes copiapo": "Deportes Copiapó",
    "iquique": "Deportes Iquique",
    "limache": "Deportes Limache",
    "melipilla": "Deportes Melipilla",
    "everton de vina del mar": "Everton",
    "huachipato": "Huachipato",
    "palestino": "Palestino",
    "magallanes": "Magallanes",
    "cobreloa": "Cobreloa",
    "union espanola": "Unión Española",
    "union la calera": "Unión La Calera",
    "deportes concepcion": "Deportes Concepción",
    "concepcion": "Deportes Concepción",
}
PREFIJOS = ("club de deportes ", "club deportivo ", "cd ", "csd ", "cf ", "fc ", "club ")


# ---------------------------------------------------------------- nombres

def clave(s):
    """Texto comparable: sin tildes, minúsculas, solo letras/números y espacios simples."""
    s = "".join(c for c in unicodedata.normalize("NFD", str(s)) if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9]+", " ", s.lower().replace("'", ""))
    return s.strip()


def archivo(s):
    """Nombre de archivo seguro: 'U. de Chile' -> 'u_de_chile'."""
    return clave(s).replace(" ", "_") or "sin_nombre"


def sin_prefijo(k):
    for p in PREFIJOS:
        if k.startswith(p):
            return k[len(p):]
    return k


class Nombres:
    def __init__(self, ruta=EQUIVALENCIAS):
        self.mapa = {}
        if ruta.exists():
            with open(ruta, encoding="utf-8") as f:
                for fila in csv.DictReader(f):
                    for n in (fila["nombre_fuente"], fila["nombre"]):
                        self.mapa[clave(n)] = fila["nombre"]
        else:
            print(f"Aviso: no encontré {ruta.name}; uso los nombres tal como vienen de la API.")
        for k, v in ALIAS.items():
            self.mapa.setdefault(clave(k), v)
        self.mapa.update({sin_prefijo(k): v for k, v in list(self.mapa.items()) if sin_prefijo(k) != k
                          and sin_prefijo(k) not in self.mapa})
        self.sin_equivalencia = set()

    def canonico(self, nombre):
        k = clave(nombre)
        v = self.mapa.get(k) or self.mapa.get(sin_prefijo(k))
        if v is None:
            self.sin_equivalencia.add(nombre)
            return nombre
        return v


# ---------------------------------------------------------------- red

class Red:
    def __init__(self, refrescar=False):
        self.ultimo = {}
        self.refrescar = refrescar
        CACHE.mkdir(exist_ok=True)

    def _esperar(self, fuente):
        falta = ESPERA[fuente] - (time.time() - self.ultimo.get(fuente, 0))
        if falta > 0:
            time.sleep(falta)
        self.ultimo[fuente] = time.time()

    def bytes(self, url, fuente, intentos=4):
        espera = 5
        for i in range(intentos):
            self._esperar(fuente)
            req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    return r.read(), r.headers.get("Content-Type", "")
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None, ""
                if e.code in (429, 500, 502, 503, 504) and i < intentos - 1:
                    pausa = int(e.headers.get("Retry-After") or espera) if e.headers else espera
                    print(f"  {e.code} en {fuente}; espero {pausa} s y reintento...")
                    time.sleep(pausa)
                    espera *= 2
                    continue
                raise
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if i < intentos - 1:
                    print(f"  error de red ({e}); reintento en {espera} s...")
                    time.sleep(espera)
                    espera *= 2
                    continue
                raise
        return None, ""

    def json(self, url, fuente):
        ruta = CACHE / (fuente + "_" + hashlib.md5(url.encode()).hexdigest()[:16] + ".json")
        if ruta.exists() and not self.refrescar and time.time() - ruta.stat().st_mtime < HORAS_CACHE * 3600:
            return json.loads(ruta.read_text(encoding="utf-8"))
        datos, _ = self.bytes(url, fuente)
        if datos is None:
            return None
        try:
            obj = json.loads(datos.decode("utf-8"))
        except ValueError:
            print(f"  respuesta no es JSON: {url}")
            return None
        ruta.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        return obj


# ---------------------------------------------------------------- ESPN

def espn_partidos(red, fecha):
    d = red.json(f"{ESPN}/scoreboard?dates={fecha:%Y%m%d}", "espn") or {}
    partidos = []
    for ev in d.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        equipos = {c.get("homeAway"): c.get("team", {}) for c in comp.get("competitors", [])}
        if "home" in equipos and "away" in equipos:
            partidos.append({"id": ev.get("id"), "hora": ev.get("date", ""),
                             "local": equipos["home"], "visita": equipos["away"]})
    return partidos


def espn_equipos(red):
    d = red.json(f"{ESPN}/teams", "espn") or {}
    try:
        return [t["team"] for t in d["sports"][0]["leagues"][0]["teams"]]
    except (KeyError, IndexError):
        return []


def espn_logo(team):
    if team.get("logo"):
        return team["logo"]
    logos = team.get("logos") or []
    return logos[0].get("href") if logos else None


def _jugador_espn(a, extra=None):
    extra = extra or {}
    pos = a.get("position") or extra.get("position") or {}
    return {"nombre": a.get("displayName") or a.get("fullName") or "",
            "dorsal": a.get("jersey") or extra.get("jersey") or "",
            "posicion": pos.get("abbreviation") or pos.get("name") or "",
            "titular": extra.get("starter", ""),
            "foto": (a.get("headshot") or {}).get("href"),
            "espn_id": a.get("id")}


def espn_plantel(red, team_id):
    d = red.json(f"{ESPN}/teams/{team_id}/roster", "espn") or {}
    atletas = d.get("athletes") or []
    if atletas and "items" in atletas[0]:          # algunos deportes agrupan por posición
        atletas = [a for g in atletas for a in g.get("items", [])]
    return [_jugador_espn(a) for a in atletas]


def espn_convocados(red, evento_id):
    """{team_id: [jugadores]} si la formación ya está publicada; {} si no."""
    d = red.json(f"{ESPN}/summary?event={evento_id}", "espn") or {}
    salida = {}
    for r in d.get("rosters") or []:
        lista = [_jugador_espn(x.get("athlete", {}), x) for x in r.get("roster") or []]
        if lista:
            salida[str(r.get("team", {}).get("id"))] = lista
    return salida


# ---------------------------------------------------------------- TheSportsDB

class TheSportsDB:
    def __init__(self, red, clave_api):
        self.red = red
        self.base = TSDB.format(clave=clave_api)
        self._equipos = None

    def equipo(self, nombre):
        if self._equipos is None:
            d = self.red.json(f"{self.base}/search_all_teams.php?l={urllib.parse.quote(TSDB_LIGA)}", "tsdb") or {}
            self._equipos = d.get("teams") or []
        k = clave(nombre)
        for t in self._equipos:
            nombres = [t.get("strTeam", "")] + (t.get("strTeamAlternate") or "").split(",")
            if any(clave(n) == k or sin_prefijo(clave(n)) == sin_prefijo(k) for n in nombres if n):
                return t
        d = self.red.json(f"{self.base}/searchteams.php?t={urllib.parse.quote(nombre)}", "tsdb") or {}
        for t in d.get("teams") or []:
            if t.get("strSport") == "Soccer" and (t.get("strCountry") or "").lower() == "chile":
                return t
        return None

    def jugadores(self, id_equipo):
        d = self.red.json(f"{self.base}/lookup_all_players.php?id={id_equipo}", "tsdb") or {}
        salida = {}
        for p in d.get("player") or []:
            foto = p.get("strCutout") or p.get("strThumb") or p.get("strRender")
            if foto:
                salida[clave(p.get("strPlayer", ""))] = foto
        return salida


def buscar_foto(nombre, fotos):
    """Foto de TheSportsDB por nombre: exacto, o mismo apellido e inicial."""
    k = clave(nombre)
    if k in fotos:
        return fotos[k]
    partes = k.split()
    if len(partes) >= 2:
        for kk, url in fotos.items():
            pp = kk.split()
            if len(pp) >= 2 and pp[-1] == partes[-1] and pp[0][0] == partes[0][0]:
                return url
    return None


# ---------------------------------------------------------------- imágenes

EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}


def guardar_imagen(red, url, destino_sin_ext, forzar=False, probar=False):
    """Baja url a destino (.png/.jpg según el tipo). Devuelve la ruta o None."""
    existentes = [p for p in destino_sin_ext.parent.glob(destino_sin_ext.name + ".*")]
    if existentes and not forzar:
        return existentes[0], "ya estaba"
    if probar:
        return destino_sin_ext.with_suffix(".png"), "se bajaría"
    try:
        datos, tipo = red.bytes(url, "img")
    except Exception as e:  # noqa: BLE001 - una imagen mala no detiene todo
        return None, f"error: {e}"
    if not datos:
        return None, "no encontrada"
    ext = EXT.get(tipo.split(";")[0].strip()) or Path(urllib.parse.urlparse(url).path).suffix.lower() or ".png"
    if ext not in EXT.values():
        ext = ".png"
    destino_sin_ext.parent.mkdir(parents=True, exist_ok=True)
    for p in existentes:
        p.unlink()
    ruta = destino_sin_ext.with_suffix(ext)
    ruta.write_bytes(datos)
    return ruta, "bajada"


# ---------------------------------------------------------------- principal

def elegir_equipos(args, red, nombres):
    """Lista de (team ESPN, evento_id o None) según las opciones."""
    if args.todos or args.equipo:
        equipos = espn_equipos(red)
        if not equipos:
            sys.exit("ESPN no devolvió la lista de equipos de la liga chilena.")
        if args.equipo:
            pedidos = {clave(nombres.canonico(e)) for e in args.equipo}
            equipos = [t for t in equipos if clave(nombres.canonico(t.get("displayName", ""))) in pedidos]
            if not equipos:
                sys.exit(f"No encontré {args.equipo} entre los equipos de ESPN.")
        return [(t, None) for t in equipos]

    partidos = espn_partidos(red, args.fecha)
    if not partidos:
        print(f"No hay partidos de la liga chilena el {args.fecha:%d-%m-%Y} según ESPN.")
        print("Prueba con --fecha AAAA-MM-DD (otro día) o --todos (todos los equipos).")
        sys.exit(0)
    print(f"Partidos del {args.fecha:%d-%m-%Y}:")
    salida = []
    for p in partidos:
        hora = p["hora"]
        try:
            hora = dt.datetime.fromisoformat(hora.replace("Z", "+00:00")).astimezone().strftime("%H:%M")
        except ValueError:
            pass
        print(f"  {hora}  {nombres.canonico(p['local'].get('displayName', ''))} vs "
              f"{nombres.canonico(p['visita'].get('displayName', ''))}")
        salida += [(p["local"], p["id"]), (p["visita"], p["id"])]
    return salida


def main():
    ap = argparse.ArgumentParser(description="Escudos y fotos de jugadores de la liga chilena.")
    ap.add_argument("--fecha", type=dt.date.fromisoformat, default=dt.date.today(),
                    help="día de los partidos, AAAA-MM-DD (por defecto hoy)")
    ap.add_argument("--todos", action="store_true", help="todos los equipos de la liga, jueguen o no")
    ap.add_argument("--equipo", action="append", help="solo este equipo (se puede repetir)")
    ap.add_argument("--solo-escudos", action="store_true", help="no bajar fotos de jugadores")
    ap.add_argument("--plantel", action="store_true",
                    help="usar el plantel completo aunque ya esté publicada la formación")
    ap.add_argument("--sin-tsdb", action="store_true", help="no usar TheSportsDB (solo ESPN)")
    ap.add_argument("--clave-tsdb", default=os.environ.get("THESPORTSDB_KEY", "123"),
                    help="clave de TheSportsDB (por defecto la pública '123')")
    ap.add_argument("--forzar", action="store_true", help="volver a bajar imágenes que ya existen")
    ap.add_argument("--refrescar", action="store_true", help="ignorar el cache de las API")
    ap.add_argument("--probar", action="store_true", help="mostrar qué haría, sin guardar imágenes")
    args = ap.parse_args()

    red = Red(refrescar=args.refrescar)
    nombres = Nombres()
    tsdb = None if args.sin_tsdb else TheSportsDB(red, args.clave_tsdb)

    try:
        lista = elegir_equipos(args, red, nombres)
    except urllib.error.URLError as e:
        sys.exit(f"No pude conectarme a ESPN ({e}). Revisa tu conexión a internet.")

    convocados_por_evento = {}
    filas, resumen = [], {"escudos": 0, "fotos": 0, "sin_foto": 0}
    for team, evento in lista:
        equipo = nombres.canonico(team.get("displayName", ""))
        print(f"\n{equipo}")
        t_tsdb = None
        if tsdb:
            try:
                t_tsdb = tsdb.equipo(team.get("displayName", "")) or tsdb.equipo(equipo)
            except Exception as e:  # noqa: BLE001
                print(f"  TheSportsDB no respondió ({e}); sigo solo con ESPN.")
                tsdb = None

        url_escudo = espn_logo(team) or (t_tsdb or {}).get("strBadge")
        if url_escudo:
            ruta, estado = guardar_imagen(red, url_escudo, DIR_ESCUDOS / archivo(equipo), args.forzar, args.probar)
            print(f"  escudo: {estado}" + (f" ({ruta.name})" if ruta else ""))
            resumen["escudos"] += ruta is not None
        else:
            print("  escudo: no hay en ninguna fuente")

        if args.solo_escudos:
            continue

        jugadores = []
        if evento and not args.plantel:
            if evento not in convocados_por_evento:
                convocados_por_evento[evento] = espn_convocados(red, evento)
            jugadores = convocados_por_evento[evento].get(str(team.get("id")), [])
            if jugadores:
                print(f"  formación publicada: {len(jugadores)} convocados")
        if not jugadores:
            jugadores = espn_plantel(red, team.get("id"))
            print(f"  plantel: {len(jugadores)} jugadores" + (" (aún no hay formación)" if evento else ""))

        fotos_tsdb = {}
        if tsdb and t_tsdb and any(not j["foto"] for j in jugadores):
            try:
                fotos_tsdb = tsdb.jugadores(t_tsdb["idTeam"])
            except Exception as e:  # noqa: BLE001
                print(f"  TheSportsDB no respondió ({e}).")

        for j in jugadores:
            url, fuente = j["foto"], "espn"
            if not url:
                url, fuente = buscar_foto(j["nombre"], fotos_tsdb), "thesportsdb"
            ruta, estado = (None, "sin foto")
            if url:
                ruta, estado = guardar_imagen(red, url, DIR_JUGADORES / archivo(equipo) / archivo(j["nombre"]),
                                              args.forzar, args.probar)
            resumen["fotos" if ruta else "sin_foto"] += 1
            filas.append({"fecha": f"{args.fecha:%Y-%m-%d}", "equipo": equipo, "jugador": j["nombre"],
                          "dorsal": j["dorsal"], "posicion": j["posicion"], "titular": j["titular"],
                          "fuente_foto": fuente if url else "", "url_foto": url or "",
                          "archivo": str(ruta.relative_to(CARPETA)) if ruta else ""})
        con = sum(1 for f in filas if f["equipo"] == equipo and f["archivo"])
        print(f"  fotos: {con} de {len(jugadores)}")

    if filas and not args.probar:
        escribir_indice(filas)
    print(f"\nListo: {resumen['escudos']} escudos, {resumen['fotos']} fotos de jugadores, "
          f"{resumen['sin_foto']} jugadores sin foto disponible.")
    if filas and not args.probar:
        print(f"Índice: {INDICE.relative_to(CARPETA)}")
    if nombres.sin_equivalencia:
        print("Equipos sin equivalencia (agrégalos a equivalencia_equipos.csv o a ALIAS):",
              ", ".join(sorted(nombres.sin_equivalencia)))
    print("Recuerda: las imágenes tienen derechos de autor; úsalas solo para uso personal/analítico.")


def escribir_indice(filas):
    """Actualiza el índice: reemplaza las filas de los equipos procesados y conserva las demás."""
    DIR_JUGADORES.mkdir(parents=True, exist_ok=True)
    campos = list(filas[0].keys())
    previas = []
    if INDICE.exists():
        equipos = {f["equipo"] for f in filas}
        with open(INDICE, encoding="utf-8") as f:
            previas = [r for r in csv.DictReader(f) if r.get("equipo") not in equipos]
    with open(INDICE, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        w.writeheader()
        w.writerows(previas + filas)


if __name__ == "__main__":
    main()
