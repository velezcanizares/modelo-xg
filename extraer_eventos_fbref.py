"""Extrae eventos y estadísticas de equipo de las páginas de partido de FBref ya guardadas.

Lee ~/soccerdata/data/FBref/match_<id>.html (o la carpeta de --cache) y NUNCA descarga nada.
Genera dos tablas en Supabase (esquema en supabase/esquema.sql, que hay que crear antes):
    eventos_partido               una fila por gol, penal, gol en contra, amarilla, segunda amarilla y roja
    estadisticas_equipo_partido   una fila por equipo y partido: posesión, faltas, córners, centros,
                                  intercepciones, fueras de juego, tiros, tiros al arco y atajadas

Los nombres de equipo se homologan con el catálogo equivalencia_equipos de la base. Todas las páginas se
leen y validan antes de escribir: un equipo desconocido aborta con código 1 sin guardar nada.
Control de consistencia: los goles por equipo que salen de los eventos deben coincidir con el marcador de
la página; los partidos que no cuadran se informan y no se suben (ni van al --csv).

Antes de escribir, define la clave SECRETA del proyecto en el entorno:
    export SUPABASE_URL="https://<proyecto>.supabase.co"
    export SUPABASE_KEY="sb_secret_..."

Uso (en la carpeta de este script):
    python3 extraer_eventos_fbref.py --simular            # primero: lee, valida y muestra conteos; no escribe
    python3 extraer_eventos_fbref.py                      # después: reemplaza cada temporada en la base
    python3 extraer_eventos_fbref.py --csv respaldo/      # además, copia en CSV en esa carpeta
    python3 extraer_eventos_fbref.py --cache /otra/ruta   # carpeta de páginas distinta
"""
import argparse
import re
import sys
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

CARPETA = Path(__file__).parent
for _p in (CARPETA / "supabase", CARPETA.parent / "supabase"):  # db_supabase.py
    if _p.exists():
        sys.path.insert(0, str(_p))
sys.path.insert(0, str(CARPETA))
import armar_base_chile  # noqa: E402
import equipos  # noqa: E402

CACHE = Path("~/soccerdata/data/FBref")
TIPOS_ICONO = {
    "goal": "gol",
    "penalty_goal": "penal",
    "own_goal": "gol_en_contra",
    "yellow_card": "amarilla",
    "yellow_red_card": "segunda_amarilla",
    "red_card": "roja",
}
TIPOS_GOL = {"gol", "penal", "gol_en_contra"}
CAMPOS_STATS = ("posesion", "faltas", "corners", "centros", "intercepciones",
                "fueras_de_juego", "tiros", "tiros_al_arco", "atajadas")
ETIQUETAS_EXTRA = {"fouls": "faltas", "corners": "corners", "crosses": "centros",
                   "interceptions": "intercepciones", "offsides": "fueras_de_juego"}
COLS_EVENTOS = ["temporada", "fecha", "match_id", "local", "visita", "equipo", "jugador", "tipo",
                "minuto", "minuto_extra"]
COLS_STATS = ["temporada", "fecha", "match_id", "local", "visita", "equipo", "condicion", *CAMPOS_STATS]


def parse_minuto(texto):
    """'45+1’' -> (45, 1); '10’' -> (10, 0). ValueError si no es un minuto."""
    m = re.fullmatch(r"(\d+)(?:\+(\d+))?\s*[’']?", str(texto).strip())
    if not m:
        raise ValueError(f"minuto inválido: {texto!r}")
    return int(m.group(1)), int(m.group(2) or 0)


def _soup(html):
    # FBref esconde varias tablas dentro de comentarios HTML: se quitan los marcadores
    return BeautifulSoup(html.replace("<!--", "").replace("-->", ""), "lxml")


def _entero(texto):
    m = re.search(r"\d+", texto or "")
    return int(m.group()) if m else None


def _eventos(soup, equipo_por_lado):
    eventos = []
    for lado in ("a", "b"):
        for ev in soup.select(f"div.event.{lado}"):
            icono = next((c for d in ev.select("div.event_icon") for c in d.get("class", [])
                          if c in TIPOS_ICONO), None)
            if icono is None:
                continue  # sustituciones, penales errados, etc.
            hijos = ev.find_all("div", recursive=False)
            m = re.search(r"\d+(?:\+\d+)?\s*[’']", hijos[0].get_text(" ", strip=True)) if hijos else None
            if not m:
                continue
            minuto, extra = parse_minuto(m.group())
            jugador = ev.find("a", href=re.compile(r"/players/"))
            eventos.append({
                "equipo": equipo_por_lado[lado],
                "jugador": jugador.get_text(strip=True) if jugador else None,
                "tipo": TIPOS_ICONO[icono],
                "minuto": minuto,
                "minuto_extra": extra,
            })
    return eventos


def _stats_principales(soup):
    """{'posesion': (l, v), 'tiros': .., 'tiros_al_arco': .., 'atajadas': ..} desde #team_stats."""
    out = {}
    bloque = soup.select_one("#team_stats")
    if bloque is None:
        return out
    for th in bloque.find_all("th"):
        etiqueta = th.get_text(strip=True).lower()
        fila = th.find_parent("tr").find_next_sibling("tr")
        celdas = fila.find_all("td") if fila else []
        if len(celdas) != 2:
            continue
        textos = [c.get_text(" ", strip=True) for c in celdas]
        if etiqueta == "possession":
            out["posesion"] = tuple(_entero(t) for t in textos)
        elif etiqueta == "shots on target":
            pares = [re.search(r"(\d+)\s+of\s+(\d+)", t) for t in textos]
            if all(pares):
                out["tiros_al_arco"] = tuple(int(p.group(1)) for p in pares)
                out["tiros"] = tuple(int(p.group(2)) for p in pares)
        elif etiqueta == "saves":
            pares = [re.search(r"(\d+)\s+of\s+(\d+)", t) for t in textos]
            if all(pares):
                out["atajadas"] = tuple(int(p.group(1)) for p in pares)
    return out


def _stats_extra(soup):
    out = {}
    bloque = soup.select_one("#team_stats_extra")
    if bloque is None:
        return out
    for grupo in bloque.find_all("div", recursive=False):
        celdas = [d for d in grupo.find_all("div", recursive=False) if "th" not in d.get("class", [])]
        for i in range(0, len(celdas) - 2, 3):
            campo = ETIQUETAS_EXTRA.get(celdas[i + 1].get_text(strip=True).lower())
            if campo:
                out[campo] = (_entero(celdas[i].get_text()), _entero(celdas[i + 2].get_text()))
    return out


def leer_partido(html, match_id):
    """Dict con cabecera, marcador de la página, eventos y estadísticas de un partido."""
    soup = _soup(html)
    nombres, goles = {}, {}
    for i, lado in ((0, "a"), (1, "b")):
        caja = soup.select_one(f"div#sb_team_{i}")
        nombres[lado] = caja.find("a").get_text(strip=True)
        goles[lado] = _entero(caja.select_one("div.score").get_text())
    meta = soup.select_one(".scorebox_meta [data-venue-date]")
    eventos = _eventos(soup, nombres)
    stats = {**_stats_principales(soup), **_stats_extra(soup)}
    estadisticas = []
    for i, (lado, condicion) in enumerate((("a", "local"), ("b", "visita"))):
        fila = {"equipo": nombres[lado], "condicion": condicion}
        for campo in CAMPOS_STATS:
            fila[campo] = stats[campo][i] if campo in stats else None
        estadisticas.append(fila)
    return {
        "match_id": match_id,
        "fecha": meta["data-venue-date"] if meta else None,
        "local": nombres["a"],
        "visita": nombres["b"],
        "goles_local": goles["a"],
        "goles_visita": goles["b"],
        "eventos": eventos,
        "estadisticas": estadisticas,
    }


def es_consistente(partido):
    """True si los goles por equipo de los eventos coinciden con el marcador de la página."""
    def contar(equipo):
        return sum(1 for e in partido["eventos"] if e["tipo"] in TIPOS_GOL and e["equipo"] == equipo)
    return (contar(partido["local"]) == partido["goles_local"]
            and contar(partido["visita"]) == partido["goles_visita"])


def _df(filas, columnas):
    df = pd.DataFrame(filas, columns=columnas)
    for c in df.columns:  # enteros con vacíos: object para no convertirlos a float
        if c not in ("temporada",) and df[c].map(lambda v: isinstance(v, int)).any():
            df[c] = df[c].astype(object).where(df[c].notna(), None)
    return df


def construir_tablas(partidos, equivalencias):
    """(eventos_df, estadisticas_df, ids_inconsistentes). Homologa todos los equipos; ninguno desconocido."""
    ev_filas, st_filas = [], []
    for p in partidos:
        cab = {"temporada": armar_base_chile.temporada(pd.Timestamp(p["fecha"])), "fecha": p["fecha"],
               "match_id": p["match_id"], "local": p["local"], "visita": p["visita"]}
        ev_filas += [{**cab, **e} for e in p["eventos"]]
        st_filas += [{**cab, **s} for s in p["estadisticas"]]
    ev = equipos.homologar(pd.DataFrame(ev_filas, columns=COLS_EVENTOS), ["local", "visita", "equipo"], equivalencias)
    st = equipos.homologar(pd.DataFrame(st_filas, columns=COLS_STATS), ["local", "visita", "equipo"], equivalencias)
    # los equipos de partidos sin eventos también se validan
    cab_df = pd.DataFrame([{"local": p["local"], "visita": p["visita"]} for p in partidos],
                          columns=["local", "visita"])
    equipos.homologar(cab_df, ["local", "visita"], equivalencias)
    malos = [p["match_id"] for p in partidos if not es_consistente(p)]
    ev = ev[~ev["match_id"].isin(malos)].reset_index(drop=True)
    st = st[~st["match_id"].isin(malos)].reset_index(drop=True)
    return _df(ev.to_dict("records"), COLS_EVENTOS), _df(st.to_dict("records"), COLS_STATS), malos


def main(argv=None):
    ap = argparse.ArgumentParser(description="Extrae eventos y estadísticas de las páginas FBref guardadas (no descarga).")
    ap.add_argument("--cache", help="carpeta con match_<id>.html (por defecto ~/soccerdata/data/FBref)")
    ap.add_argument("--simular", action="store_true", help="lee y valida, muestra conteos y no escribe")
    ap.add_argument("--csv", metavar="CARPETA", help="además, guarda eventos_partido.csv y estadisticas_equipo_partido.csv")
    args = ap.parse_args(argv)

    import db_supabase  # al llamar, para poder reemplazarlo en pruebas

    if not args.simular and not db_supabase.configurado():
        print("Faltan SUPABASE_URL y SUPABASE_KEY (clave secreta) en el entorno; no se escribió nada.", file=sys.stderr)
        return 1

    cache = Path(args.cache).expanduser() if args.cache else CACHE.expanduser()
    paginas = sorted(cache.glob("match_*.html"))
    try:
        partidos = [leer_partido(f.read_text(encoding="utf-8"), f.stem.removeprefix("match_")) for f in paginas]
        eq = equipos.cargar_equivalencias("base")
        ev, st, malos = construir_tablas(partidos, eq)
    except equipos.EquipoSinEquivalencia as e:
        print(f"{e}\nAgrégalos al catálogo equivalencia_equipos; no se escribió nada.", file=sys.stderr)
        return 1

    print(f"Páginas leídas: {len(paginas)}; partidos: {len(partidos)}; consistentes: {len(partidos) - len(malos)}")
    print("Eventos por tipo:", ev["tipo"].value_counts().to_dict())
    for t in sorted(set(ev["temporada"]) | set(st["temporada"])):
        print(f"  {t}: {int((ev['temporada'] == t).sum())} eventos, {int((st['temporada'] == t).sum())} filas de estadísticas")
    print(f"Partidos inconsistentes (no se suben): {len(malos)}" + (f" {malos}" if malos else ""))

    if args.csv:
        destino = Path(args.csv)
        destino.mkdir(parents=True, exist_ok=True)
        ev.to_csv(destino / "eventos_partido.csv", index=False, encoding="utf-8")
        st.to_csv(destino / "estadisticas_equipo_partido.csv", index=False, encoding="utf-8")
        print(f"CSV en {destino}")
    if args.simular:
        print("Simulación: no se escribió nada.")
        return 0
    for t in sorted(set(ev["temporada"]) | set(st["temporada"])):
        t = int(t)
        db_supabase.reemplazar("eventos_partido", ev[ev["temporada"] == t], temporada=t, liga="CHI")
        db_supabase.reemplazar("estadisticas_equipo_partido", st[st["temporada"] == t], temporada=t, liga="CHI")
    print("Listo: tablas reemplazadas por temporada.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
