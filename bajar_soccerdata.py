"""Baja de FBref, con la biblioteca soccerdata, los datos de la liga chilena y los guarda en Supabase.

Ya no escribe CSV: todo queda en la base (proyecto goles-chile):
    fbref_calendario     calendario y resultados crudos de FBref, se reemplaza por temporada
    partidos             base final: agrega los partidos nuevos y actualiza los ya cargados
    jugadores_partido    una fila por jugador y partido (con --jugadores), se reemplaza por temporada

Los nombres de equipo se homologan con el catálogo equivalencia_equipos de la base; antes de escribir
se validan todas las temporadas y, si algún equipo no tiene equivalencia, sale con código 1 sin guardar.

Antes de usarlo (una vez), define las variables con la clave SECRETA del proyecto
(Supabase > Project Settings > API Keys), por ejemplo en ~/.zshrc:
    export SUPABASE_URL="https://hytahhpvixllmciwzybc.supabase.co"
    export SUPABASE_KEY="sb_secret_..."

Uso (en tu Mac, en la carpeta de este script):
    pip install soccerdata supabase              # una vez
    python3 bajar_soccerdata.py --probar         # solo calendario 2026, muestra lo leído, no guarda
    python3 bajar_soccerdata.py                  # temporada 2026 a la base
    python3 bajar_soccerdata.py 2024 2025 2026   # varias temporadas
    python3 bajar_soccerdata.py --jugadores      # además, estadísticas por jugador (lento)
    python3 bajar_soccerdata.py --csv            # además, copia de respaldo en CSV (fuentes/)

soccerdata abre Chrome (seleniumbase) para pasar Cloudflare y espera 7 s entre páginas.
Guarda cada página en ~/soccerdata/data/FBref, así que si se corta basta con volver a
correrlo; el calendario de la temporada en curso se vuelve a bajar siempre.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd
import soccerdata as sd
from soccerdata import _config

CARPETA = Path(__file__).parent
for _p in (CARPETA / "supabase", CARPETA.parent / "supabase"):  # db_supabase.py y cargar_supabase.py
    if _p.exists():
        sys.path.insert(0, str(_p))
sys.path.insert(0, str(CARPETA))
import cargar_supabase  # noqa: E402
import completar_base_chile  # noqa: E402
import db_supabase  # noqa: E402
import equipos  # noqa: E402
FUENTES = CARPETA / "fuentes"
LIGA = "CHI-Primera Division"
# Página de temporadas de la liga chilena en FBref (competición 35). Se fija la URL a mano porque
# soccerdata busca la liga por nombre y "Primera División" lo usan varios países.
URL_TEMPORADAS = "/en/comps/35/history/Primera-Division-Seasons"

# soccerdata no trae la liga chilena: se registra aquí (temporada = año calendario)
_config.LEAGUE_DICT[LIGA] = {
    "FBref": "Primera División",
    "season_start": "Jan",
    "season_end": "Dec",
    "season_code": "single-year",
}

COLUMNAS_JUGADOR = {  # nombre en FBref -> nombre en fbref_jugadores_partido.csv
    "Min": "minutes", "Gls": "goals", "Ast": "assists", "PK": "pens_made", "PKatt": "pens_att",
    "Sh": "shots", "SoT": "shots_on_target", "CrdY": "cards_yellow", "CrdR": "cards_red",
    "xG": "xg", "npxG": "npxg", "xAG": "xg_assist",
}


class FBrefChile(sd.FBref):
    def read_leagues(self, split_up_big5=False):
        return pd.DataFrame({"url": [URL_TEMPORADAS]}, index=pd.Index([LIGA], name="league"))


FBrefChile.__name__ = "FBref"  # soccerdata busca la liga en LEAGUE_DICT por el nombre de la clase


def calendario_formato_fbref(cal):
    """Deja el calendario con las columnas del CSV exportado de FBref que lee completar_base_chile.py."""
    c = cal.reset_index()
    salida = pd.DataFrame({
        "Wk": c.get("week"), "Day": c.get("day"),
        "Date": pd.to_datetime(c["date"]).dt.strftime("%Y-%m-%d"), "Time": c.get("time"),
        "Home": c["home_team"], "Score": c["score"], "Away": c["away_team"],
        "Attendance": c.get("attendance"), "Venue": c.get("venue"), "Referee": c.get("referee"),
        "Match Report": c.get("match_report"), "Notes": c.get("notes"),
    })
    for col, nuevo in (("home_xg", "xG_local"), ("away_xg", "xG_visita")):
        if col in c:
            salida[nuevo] = c[col]
    return salida


def aplanar(df):
    """Columnas de dos niveles de FBref ("Performance", "Gls") -> un nivel ("Gls")."""
    if df.columns.nlevels > 1:
        df.columns = [b if b and not str(b).startswith("Unnamed") else a for a, b in df.columns]
    return df


def jugadores(fb, cal) -> pd.DataFrame:
    print("Estadísticas por jugador (una página por partido, ~7 s cada una)...")
    stats = aplanar(fb.read_player_match_stats(stat_type="summary").reset_index())
    # read_lineup reutiliza las mismas páginas ya guardadas: no hace pedidos nuevos
    lineup = fb.read_lineup().reset_index()
    # en cada partido el primer equipo de la alineación es el local
    local_de = lineup.groupby("game", sort=False)["team"].first()
    titular = lineup.dropna(subset=["is_starter"]).set_index(["game", "team", "player"])["is_starter"]

    partidos = cal.reset_index().dropna(subset=["game_id"]).set_index("game")
    s = stats.join(partidos[["date", "home_team", "away_team", "score"]], on="game")
    s["titular"] = [int(bool(titular.get(k, False))) for k in zip(s.game, s.team, s.player)]
    df = pd.DataFrame({
        "temporada": s.season, "fecha": pd.to_datetime(s.date).dt.strftime("%Y-%m-%d"),
        "local": s.home_team, "visita": s.away_team, "marcador": s.score, "match_id": s.game_id,
        "equipo": s.team,
        "condicion": ["local" if local_de.get(g) == t else "visita" for g, t in zip(s.game, s.team)],
        "jugador": s.player,
        "jugador_id": "",  # soccerdata no entrega el id de FBref del jugador
        "titular": s.titular, "posicion": s.get("pos"), "edad": s.get("age"),
    })
    for fbref, nuevo in COLUMNAS_JUGADOR.items():
        col = fbref.lower() if fbref == "Min" else fbref
        df[nuevo] = s[col] if col in s else None
    df["jugador_id"] = None
    return df


def cargar_catalogo():
    return equipos.cargar_equivalencias("base")


def validar_y_homologar(calendarios, equivalencias):
    """Calendarios FBref con Home/Away canónicos; EquipoSinEquivalencia si algún nombre no está."""
    return [equipos.homologar(c, ["Home", "Away"], equivalencias) for c in calendarios]


def jugadores_homologados(df, equivalencias):
    return equipos.homologar(df, ["local", "visita", "equipo"], equivalencias)


def guardar_partidos(calendarios: list[pd.DataFrame], equivalencias=None):
    """Agrega a la tabla partidos los jugados que faltan y actualiza el marcador de los que ya están.

    El cruce se identifica por temporada+local+visita, porque 2020-2025 viene con fechas UTC
    (partidos nocturnos quedan un día después que en FBref); se conserva la fecha ya guardada.
    """
    jugados = pd.concat([completar_base_chile.leer_fbref(c) for c in calendarios], ignore_index=True)
    if jugados.empty:
        print("  partidos: no hay partidos jugados")
        return
    nuevos = completar_base_chile.normalizar_partidos(jugados, equivalencias)
    clave = ["temporada", "local", "visita"]
    existentes = pd.concat([db_supabase.leer("partidos", temporada=int(t))
                            for t in nuevos.temporada.unique()], ignore_index=True)
    if not existentes.empty:
        fechas = existentes.drop_duplicates(clave).set_index(clave)["fecha"]
        guardada = pd.Series([fechas.get(k) for k in zip(nuevos.temporada, nuevos.local, nuevos.visita)],
                             index=nuevos.index)
        nuevos["fecha"] = guardada.fillna(nuevos["fecha"])
        n_nuevos = int(guardada.isna().sum())
    else:
        n_nuevos = len(nuevos)
    nuevos["actualizado"] = pd.Timestamp.now(tz="UTC").isoformat()
    db_supabase.subir("partidos", nuevos, "fecha,local,visita")
    print(f"  partidos: {n_nuevos} nuevos, {len(nuevos) - n_nuevos} actualizados")
    print(nuevos.groupby("temporada").agg(jugados=("fecha", "size"), hasta=("fecha", "max"),
                                          goles=("total_goles", "mean")).round(3).to_string())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("temporadas", nargs="*", default=["2026"])
    ap.add_argument("--probar", action="store_true", help="solo calendario 2026, sin guardar nada")
    ap.add_argument("--jugadores", action="store_true", help="también estadísticas por jugador")
    ap.add_argument("--csv", action="store_true", help="además guarda copia CSV en fuentes/")
    args = ap.parse_args()
    temporadas = ["2026"] if args.probar else args.temporadas

    if not args.probar and not db_supabase.configurado():
        sys.exit("Faltan SUPABASE_URL y SUPABASE_KEY (clave secreta). Ver el encabezado de este archivo.")

    fb = FBrefChile(leagues=LIGA, seasons=[int(t) for t in temporadas])
    cal = fb.read_schedule()
    catalogo = None if args.probar else cargar_catalogo()
    tablas = []
    for t, grupo in cal.groupby(level="season"):
        tabla = calendario_formato_fbref(grupo)
        jugados = tabla.Score.astype(str).str.contains(r"\d\D+\d", regex=True).sum()
        print(f"Temporada {t}: {len(tabla)} filas, {jugados} partidos jugados, "
              f"hasta {tabla.loc[tabla.Score.notna(), 'Date'].max()}")
        if args.probar:
            print(tabla.head(10).to_string())
            continue
        tablas.append((int(str(t)[:4]), tabla))
    if args.probar:
        return

    try:  # se valida todo antes de la primera escritura
        homologados = validar_y_homologar([t for _, t in tablas], catalogo)
        df = jugadores_homologados(jugadores(fb, cal), catalogo) if args.jugadores else None
    except equipos.EquipoSinEquivalencia as e:
        print(e)
        sys.exit(1)

    calendarios = []
    for (temporada, _), tabla in zip(tablas, homologados):
        n = db_supabase.reemplazar("fbref_calendario",
                                   cargar_supabase.tabla_calendario(tabla, temporada), temporada=temporada,
                                   liga="CHI")  # solo Chile: la tabla tiene otras ligas (E12)
        print(f"  fbref_calendario {temporada}: {n} filas guardadas")
        if args.csv:
            FUENTES.mkdir(exist_ok=True)
            tabla.to_csv(FUENTES / f"fbref_chile_{temporada}.csv", index=False)
        calendarios.append(tabla)

    guardar_partidos(calendarios, catalogo)

    if df is not None:
        for t, g in df.groupby("temporada"):
            n = db_supabase.reemplazar("jugadores_partido", g, temporada=int(str(t)[:4]), liga="CHI")
            print(f"  jugadores_partido {t}: {n} filas, {g.match_id.nunique()} partidos")
        if args.csv:
            df.to_csv(FUENTES / "fbref_jugadores_partido.csv", index=False)
    print("Listo: datos guardados en Supabase.")


if __name__ == "__main__":
    sys.exit(main())
