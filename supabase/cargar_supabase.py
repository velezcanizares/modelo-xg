"""Carga inicial (o recarga completa) de todos los CSV del proyecto a Supabase.

Se corre una vez desde la carpeta "Modelo XG/supabase" del Mac, con la clave secreta:
    export SUPABASE_URL="https://<ref>.supabase.co"
    export SUPABASE_KEY="<clave secreta, sb_secret_... o service_role>"
    python3 cargar_supabase.py

Es idempotente: se puede volver a correr y actualiza en lugar de duplicar.
Desde FECHA_CORTE_CHI (2026-11-29, ver fuente_chile.py) Chile es de ESPN: no sube partidos con fecha >= corte
ni reemplaza el calendario ni las planillas de 2026.
Sube primero la semilla equivalencia_equipos.csv a la base y homologa los nombres de equipo
(local, visita, equipo) antes de escribir; si algún equipo no tiene equivalencia, sale con
código 1 sin escribir nada.
"""
import sys
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI))
import db_supabase as db  # noqa: E402

BASE = AQUI.parent                    # carpeta Modelo XG
sys.path.insert(0, str(BASE))
import equipos  # noqa: E402
from fuente_chile import FECHA_CORTE_CHI, TEMPORADA_PLANILLAS_ESPN_CHI  # noqa: E402
INICIALES = AQUI / "datos_iniciales"  # clima, estadios y backtest (generados en la nube)

RENOMBRE_FBREF = {"Wk": "wk", "Day": "dia", "Date": "fecha", "Time": "hora", "Home": "local",
                  "Score": "marcador", "Away": "visita", "Attendance": "asistencia",
                  "Venue": "estadio", "Referee": "arbitro", "Match Report": "match_report",
                  "Notes": "notas", "xG_local": "xg_local", "xG_visita": "xg_visita"}


def tabla_calendario(f: pd.DataFrame, temporada: int, equivalencias=None) -> pd.DataFrame:
    """Calendario con columnas de FBref (Wk, Date, Home, Score...) -> filas de fbref_calendario."""
    f = f.dropna(subset=["Home"]).rename(columns=RENOMBRE_FBREF)
    f = f[[c for c in RENOMBRE_FBREF.values() if c in f]].copy()
    if equivalencias is not None:
        f = equipos.homologar(f, ["local", "visita"], equivalencias)
    for c in f.columns:
        if c in ("xg_local", "xg_visita"):
            f[c] = pd.to_numeric(f[c], errors="coerce")
        else:  # texto; números enteros sin ".0"
            num = pd.to_numeric(f[c], errors="coerce")
            entero = num.notna() & (num == num.round()) & c.startswith(("wk", "asistencia"))
            f[c] = f[c].astype(object).where(~entero, num.astype("Int64").astype(str))
            f[c] = f[c].where(f[c].notna(), None).map(lambda v: None if v is None else str(v))
    f.insert(0, "temporada", int(temporada))
    return f


def calendario_fbref(ruta: Path, equivalencias=None) -> pd.DataFrame:
    return tabla_calendario(pd.read_csv(ruta, dtype=str), int(ruta.stem.split("_")[-1]), equivalencias)


def homologar_jugadores(df: pd.DataFrame, equivalencias) -> pd.DataFrame:
    return equipos.homologar(df, ["local", "visita", "equipo"], equivalencias)


def leer_jugadores(ruta: Path) -> pd.DataFrame:
    return pd.read_csv(ruta, dtype={"jugador_id": str, "edad": str, "match_id": str})


def subir_calendarios(calendarios):
    for f in calendarios:
        n = db.reemplazar("fbref_calendario", f, temporada=int(f.temporada.iloc[0]), liga="CHI")
        print(f"  fbref_calendario {int(f.temporada.iloc[0])}: {n} filas")


def subir_partidos(r: pd.DataFrame):
    print(f"  partidos: {db.subir('partidos', r, 'fecha,local,visita')} filas")


def subir_jugadores(j: pd.DataFrame):
    for t, g in j.groupby("temporada"):
        print(f"  jugadores_partido {t}: {db.reemplazar('jugadores_partido', g, temporada=int(t), liga='CHI')} filas")


def sin_chile_espn(partidos: pd.DataFrame, calendarios: list, jugadores):
    """Desde FECHA_CORTE_CHI Chile es de ESPN: se omiten los partidos con fecha >= corte, el calendario de esa
    temporada y las planillas de TEMPORADA_PLANILLAS_ESPN_CHI, para no pisar ni borrar filas de ESPN."""
    corte = FECHA_CORTE_CHI.isoformat()
    post = partidos["fecha"].astype(str) >= corte
    partidos = partidos[~post]
    calendarios = [f for f in calendarios if int(f.temporada.iloc[0]) < FECHA_CORTE_CHI.year]
    if jugadores is not None:
        jugadores = jugadores[jugadores["temporada"].astype(int) < TEMPORADA_PLANILLAS_ESPN_CHI]
    print(f"  Chile desde el {corte} es de ESPN (FECHA_CORTE_CHI): se omiten {int(post.sum())} partidos, "
          f"el calendario {FECHA_CORTE_CHI.year} y las planillas {TEMPORADA_PLANILLAS_ESPN_CHI}")
    return partidos, calendarios, jugadores


def main():
    if not db.configurado():
        sys.exit("Faltan SUPABASE_URL y SUPABASE_KEY (ver encabezado de este archivo).")
    semilla = pd.read_csv(BASE / "equivalencia_equipos.csv")
    try:
        eqv = equipos.cargar_equivalencias("csv")
        partidos = equipos.homologar(pd.read_csv(BASE / "resultados_chile.csv"), ["local", "visita"], eqv)
        calendarios = [calendario_fbref(r, eqv) for r in sorted((BASE / "fuentes").glob("fbref_chile_20*.csv"))]
        ruta_j = BASE / "fuentes" / "fbref_jugadores_partido.csv"
        jugadores = homologar_jugadores(leer_jugadores(ruta_j), eqv) if ruta_j.exists() else None
    except equipos.EquipoSinEquivalencia as e:
        print(e)
        sys.exit(1)
    partidos, calendarios, jugadores = sin_chile_espn(partidos, calendarios, jugadores)
    print("Subiendo a Supabase...")
    print(f"  equivalencia_equipos: {db.subir('equivalencia_equipos', semilla, 'nombre_fuente')} filas")
    subir_partidos(partidos)
    subir_calendarios(calendarios)
    if jugadores is not None:
        subir_jugadores(jugadores)

    if INICIALES.exists():
        for tabla, archivo, clave in [
            ("estadios", "estadios.csv", "estadio"),
            ("estadio_habitual", "estadio_habitual.csv", "equipo,desde"),
            ("clima_partidos", "clima_partidos.csv", "fecha,local,visita"),
        ]:
            print(f"  {tabla}: {db.subir(tabla, pd.read_csv(INICIALES / archivo), clave)} filas")
        for ruta in sorted(INICIALES.glob("pronosticos_20*.csv")):
            n = db.subir("pronosticos_backtest", pd.read_csv(ruta), "temporada,fecha,local,visita")
            print(f"  pronosticos_backtest {ruta.stem[-4:]}: {n} filas")
        for ruta in sorted(INICIALES.glob("metricas_20*.csv")):
            m = pd.read_csv(ruta, index_col=0)
            m.index.name = "metrica"
            m = m.reset_index().melt(id_vars="metrica", var_name="modelo", value_name="valor")
            m.insert(0, "temporada", int(ruta.stem[-4:]))
            print(f"  metricas_backtest {ruta.stem[-4:]}: "
                  f"{db.subir('metricas_backtest', m, 'temporada,metrica,modelo')} filas")
    print("Listo.")


if __name__ == "__main__":
    main()
