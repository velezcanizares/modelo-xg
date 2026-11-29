"""Baja de FBref los minutos, goles y asistencias de cada jugador en cada partido de la liga chilena.

Uso (en tu Mac, en la carpeta de este script):
    python3 bajar_jugadores_fbref.py --probar          # baja 1 calendario y 1 partido y muestra lo leído
    python3 bajar_jugadores_fbref.py                   # temporadas 2024, 2025 y 2026
    python3 bajar_jugadores_fbref.py 2026              # solo una temporada

Cada página bajada se guarda en cache_fbref/ y no se vuelve a pedir, así que si se corta
basta con correrlo de nuevo. FBref permite unas 10 páginas por minuto: se espera 7 s entre
páginas y ~720 partidos tardan cerca de hora y media.

FBref protege el sitio con Cloudflare. El script prueba, en orden:
  1. curl_cffi (pip install curl_cffi): imita un Chrome real, suele bastar.
  2. seleniumbase (pip install seleniumbase): abre Chrome de verdad; más lento pero casi siempre pasa.
  3. urllib, sin nada instalado (probablemente bloqueado).

Escribe fuentes/fbref_jugadores_partido.csv con una fila por jugador que jugó en cada partido.
"""
import argparse
import re
import sys
import time
import urllib.request
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup, Comment

CARPETA = Path(__file__).parent
CACHE = CARPETA / "cache_fbref"
SALIDA = CARPETA / "fuentes" / "fbref_jugadores_partido.csv"
BASE = "https://fbref.com"
CALENDARIO = BASE + "/en/comps/35/{t}/schedule/{t}-Primera-Division-Scores-and-Fixtures"
ESPERA = 7
COLUMNAS = ["minutes", "goals", "assists", "pens_made", "pens_att", "shots", "shots_on_target",
            "cards_yellow", "cards_red", "xg", "npxg", "xg_assist"]


class Bajador:
    def __init__(self):
        self.modo = None
        self.ultimo = 0.0
        self.sb = None

    def _esperar(self):
        falta = ESPERA - (time.time() - self.ultimo)
        if falta > 0:
            time.sleep(falta)
        self.ultimo = time.time()

    def _curl(self, url):
        from curl_cffi import requests as cr
        r = cr.get(url, impersonate="chrome", timeout=60)
        return r.status_code, r.text

    def _selenium(self, url):
        if self.sb is None:
            from seleniumbase import Driver
            self.sb = Driver(uc=True, headless=False)
        self.sb.uc_open_with_reconnect(url, 4)
        return 200, self.sb.page_source

    def _urllib(self, url):
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh) Chrome/124"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, ""

    def _valida(self, html):
        return "fbref" in html.lower() and "just a moment" not in html.lower() and "<table" in html

    def get(self, url):
        archivo = CACHE / (re.sub(r"[^A-Za-z0-9]+", "_", url.replace(BASE, ""))[:150] + ".html")
        if archivo.exists():
            return archivo.read_text(encoding="utf-8")
        modos = [self.modo] if self.modo else ["curl_cffi", "seleniumbase", "urllib"]
        for modo in modos:
            fn = {"curl_cffi": self._curl, "seleniumbase": self._selenium, "urllib": self._urllib}[modo]
            for intento in range(3):
                self._esperar()
                try:
                    codigo, html = fn(url)
                except ImportError:
                    break
                except Exception as e:  # red, Chrome, etc.
                    print(f"   {modo}: error {e!r}")
                    continue
                if codigo == 429:
                    print("   FBref pidió esperar (429), pausa de 70 s...")
                    time.sleep(70)
                    continue
                if codigo == 200 and self._valida(html):
                    if self.modo != modo:
                        print(f"   usando {modo}")
                    self.modo = modo
                    CACHE.mkdir(exist_ok=True)
                    archivo.write_text(html, encoding="utf-8")
                    return html
                print(f"   {modo}: respuesta {codigo} sin datos (¿Cloudflare?)")
                break
        sys.exit("No se pudo bajar " + url + "\nInstala curl_cffi o seleniumbase (ver arriba) y vuelve a correr.")

    def cerrar(self):
        if self.sb is not None:
            self.sb.quit()


def sopa(html):
    """FBref esconde varias tablas dentro de comentarios HTML: se destapan antes de leer."""
    s = BeautifulSoup(html, "lxml")
    for c in s.find_all(string=lambda t: isinstance(t, Comment) and "<table" in t):
        c.replace_with(BeautifulSoup(c, "lxml"))
    return s


def texto(fila, stat):
    c = fila.find(attrs={"data-stat": stat})
    return c.get_text(" ", strip=True) if c else ""


def leer_calendario(html, temporada):
    s = sopa(html)
    tabla = next((t for t in s.find_all("table") if (t.get("id") or "").startswith("sched")), None)
    if tabla is None:
        sys.exit(f"No encontré la tabla de calendario de {temporada}")
    partidos = []
    for fila in tabla.find("tbody").find_all("tr"):
        celda = fila.find(attrs={"data-stat": "match_report"})
        enlace = celda.find("a") if celda else None
        if not enlace or "/matches/" not in enlace.get("href", "") or not texto(fila, "score"):
            continue
        partidos.append({"temporada": temporada, "fecha": texto(fila, "date"),
                         "local": texto(fila, "home_team"), "visita": texto(fila, "away_team"),
                         "marcador": texto(fila, "score"), "url": BASE + enlace["href"],
                         "match_id": enlace["href"].split("/")[3]})
    return partidos


def leer_partido(html, p):
    s = sopa(html)
    tablas = [t for t in s.find_all("table") if re.fullmatch(r"stats_[0-9a-f]+_summary", t.get("id") or "")]
    if len(tablas) != 2:
        print(f"   aviso: {p['local']} vs {p['visita']} ({p['fecha']}) trae {len(tablas)} tablas de jugadores")
    filas = []
    for i, tabla in enumerate(tablas[:2]):
        equipo = p["local"] if i == 0 else p["visita"]
        for fila in tabla.find("tbody").find_all("tr"):
            th = fila.find(attrs={"data-stat": "player"})
            if th is None or "thead" in (fila.get("class") or []):
                continue
            a = th.find("a")
            nombre_crudo = th.get_text()
            r = {k: p[k] for k in ("temporada", "fecha", "local", "visita", "marcador", "match_id")}
            r.update({"equipo": equipo, "condicion": "local" if i == 0 else "visita",
                      "jugador": nombre_crudo.strip(),
                      "jugador_id": a["href"].split("/")[3] if a else "",
                      # los que entraron desde la banca vienen con sangría en el nombre
                      "titular": int(not nombre_crudo.startswith("\xa0")),
                      "posicion": texto(fila, "position"), "edad": texto(fila, "age")})
            for col in COLUMNAS:
                r[col] = texto(fila, col)
            filas.append(r)
    return filas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("temporadas", nargs="*", default=["2024", "2025", "2026"])
    ap.add_argument("--probar", action="store_true", help="solo 1 calendario y 1 partido")
    args = ap.parse_args()

    b = Bajador()
    try:
        partidos = []
        for t in args.temporadas[:1] if args.probar else args.temporadas:
            print(f"Calendario {t}...")
            cal = leer_calendario(b.get(CALENDARIO.format(t=t)), t)
            print(f"   {len(cal)} partidos jugados con informe")
            partidos += cal
        if args.probar:
            partidos = partidos[:1]

        filas = []
        for n, p in enumerate(partidos, 1):
            print(f"[{n}/{len(partidos)}] {p['fecha']} {p['local']} {p['marcador']} {p['visita']}")
            filas += leer_partido(b.get(p["url"]), p)
    finally:
        b.cerrar()

    df = pd.DataFrame(filas)
    if args.probar:
        pd.set_option("display.width", 200)
        print(df[["equipo", "jugador", "titular", "posicion", "minutes", "goals", "assists", "xg"]].to_string())
        print("\nColumnas con datos:", [c for c in COLUMNAS if df[c].astype(str).str.len().gt(0).any()])
        return
    SALIDA.parent.mkdir(exist_ok=True)
    df.to_csv(SALIDA, index=False)
    print(f"\nListo: {len(df)} filas, {df['match_id'].nunique()} partidos -> {SALIDA}")


if __name__ == "__main__":
    main()
