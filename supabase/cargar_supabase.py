"""Carga inicial (o recarga completa) de todos los CSV del proyecto a Supabase.

Se corre una vez desde la carpeta "Modelo XG/supabase" del Mac, con la clave secreta:
    export SUPABASE_URL="https://<ref>.supabase.co"
    export SUPABASE_KEY="<clave secreta, sb_secret_... o service_role>"
    python3 cargar_supabase.py

Es idempotente: se puede volver a correr y actualiza en lugar de duplicar.
"""
import sys
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI))
import db_supabase as db  # noqa: E402

BASE = AQUI.parent                    # carpeta Modelo XG
INICIALES = AQUI / "datos_iniciales"  # clima, estadios y backtest (generados en la nube)

RENOMBRE_FBREF = {"Wk": "wk", "Day": "dia", "Date": "fecha", "Time": "hora", "Home": "local",
                  "Score": "marcador", "Away": "visita", "Attendance": "asistencia",
                  "Venue": "estadio", "Referee": "arbitro", "Match Report": "match_report",
                  "Notes": "notas", "xG_local": "xg_local", "xG_visita": "xg_visita"}


def tabla_calendario(f: pd.DataFrame, temporada: int) -> pd.DataFrame:
    """Calendario con columnas de FBref (Wk, Date, Home, Score...) -> filas de fbref_calendario."""
    f = f.dropna(subset=["Home"]).rename(columns=RENOMBRE_FBREF)
    f = f[[c for c in RENOMBRE_FBREF.values() if c in f]].copy()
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


def calendario_fbref(ruta: Path) -> pd.DataFrame:
    return tabla_calendario(pd.read_csv(ruta, dtype=str), int(ruta.stem.split("_")[-1]))


def subir_calendarios(carpeta_fuentes: Path):
    for ruta in sorted(carpeta_fuentes.glob("fbref_chile_20*.csv")):
        f = calendario_fbref(ruta)
        n = db.reemplazar("fbref_calendario", f, temporada=int(f.temporada.iloc[0]))
        print(f"  fbref_calendario {ruta.stem[-4:]}: {n} filas")


def subir_partidos(ruta: Path):
    r = pd.read_csv(ruta)
    print(f"  partidos: {db.subir('partidos', r, 'fecha,local,visita')} filas")


def subir_jugadores(ruta: Path):
    j = pd.read_csv(ruta, dtype={"jugador_id": str, "edad": str, "match_id": str})
    for t, g in j.groupby("temporada"):
        print(f"  jugadores_partido {t}: {db.reemplazar('jugadores_partido', g, temporada=int(t))} filas")


def main():
    if not db.configurado():
        sys.exit("Faltan SUPABASE_URL y SUPABASE_KEY (ver encabezado de este archivo).")
    print("Subiendo a Supabase...")
    subir_partidos(BASE / "resultados_chile.csv")
    subir_calendarios(BASE / "fuentes")
    print(f"  equivalencia_equipos: "
          f"{db.subir('equivalencia_equipos', pd.read_csv(BASE / 'equivalencia_equipos.csv'), 'nombre_fuente')} filas")
    if (BASE / "fuentes" / "fbref_jugadores_partido.csv").exists():
        subir_jugadores(BASE / "fuentes" / "fbref_jugadores_partido.csv")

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
