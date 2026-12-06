"""Copia todas las tablas de Supabase a la base DuckDB local (una sola vez, o cuando quieras rehacerla).

Requiere el proyecto de Supabase activo (no pausado) y las mismas variables de siempre:
    export SUPABASE_URL="https://<ref>.supabase.co"
    export SUPABASE_KEY="sb_secret_..."          # o la publicable: alcanza para leer
y la ruta de la base DuckDB ya guardada (python3 supabase/db_duckdb.py --ruta ...) o en GOLES_DB.

Uso, desde la carpeta del proyecto:
    python3 supabase/migrar_a_duckdb.py                    # todas las tablas
    python3 supabase/migrar_a_duckdb.py --tablas partidos ligas
    python3 supabase/migrar_a_duckdb.py --respaldo-csv respaldos/supabase   # además deja un CSV por tabla

Cada tabla se reemplaza entera en DuckDB y al final se comparan las filas de ambos lados.
Si Supabase tiene columnas que el esquema DuckDB no conoce, se agregan solas.
No escribe nada en Supabase.
"""
import argparse
import os
import sys
from pathlib import Path

os.environ["GOLES_BACKEND"] = "supabase"  # leer de Supabase aunque haya una ruta DuckDB guardada
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import db_supabase as sb  # noqa: E402
import db_duckdb as dk  # noqa: E402

# Orden: catálogos primero.
TABLAS = ["ligas", "equivalencia_equipos", "estadios", "estadio_habitual", "partidos", "fbref_calendario",
          "clima_partidos", "eventos_partido", "estadisticas_equipo_partido", "jugadores_partido",
          "pronosticos_backtest", "metricas_backtest", "pronosticos_ml", "validacion_ml", "calibracion_ml",
          "pronosticos_archivo", "actualizaciones", "cuotas_ml"]

TIPO_DUCKDB = {"int64": "bigint", "float64": "double", "bool": "boolean"}


def _no_existe(e: Exception) -> bool:
    t = str(e)
    return "PGRST205" in t or "42P01" in t or "does not exist" in t or "Could not find the table" in t


def copiar(tabla: str, respaldo: Path | None) -> tuple[int, int] | None:
    try:
        df = sb.leer(tabla)
    except Exception as e:
        if _no_existe(e):
            print(f"  {tabla}: no existe en Supabase, se omite")
            return None
        raise
    if respaldo:
        respaldo.mkdir(parents=True, exist_ok=True)
        df.to_csv(respaldo / f"{tabla}.csv", index=False)
    with dk.conexion(escritura=True) as con:
        tipos = dk._tipos(con, tabla)
        for c in df.columns:
            if c not in tipos:
                t = TIPO_DUCKDB.get(str(df[c].dtype), "varchar")
                print(f"    columna nueva en DuckDB: {tabla}.{c} ({t})")
                con.execute(f"alter table {dk._q(tabla)} add column {dk._q(c)} {t}")
        con.execute("begin transaction")
        try:
            con.execute(f"delete from {dk._q(tabla)}")
            if len(df):
                d = df.drop(columns=["id"], errors="ignore") if "id" in df.columns else df
                d = dk._limpiar(d, dk._tipos(con, tabla))
                cols = ", ".join(dk._q(c) for c in d.columns)
                con.register("_nuevos", d)
                # sin las reglas de pronosticos_archivo: se copia tal cual, con su fecha y hora originales
                con.execute(f"insert into {dk._q(tabla)} ({cols}) select {cols} from _nuevos")
                con.unregister("_nuevos")
            con.execute("commit")
        except Exception:
            con.execute("rollback")
            raise
        n_duck = con.execute(f"select count(*) from {dk._q(tabla)}").fetchone()[0]
    estado = "ok" if n_duck == len(df) else "¡DISTINTO!"
    print(f"  {tabla:30s} Supabase {len(df):>10,}   DuckDB {n_duck:>10,}   {estado}")
    return len(df), n_duck


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Copia Supabase -> DuckDB local")
    ap.add_argument("--tablas", nargs="*", default=TABLAS)
    ap.add_argument("--respaldo-csv", type=Path, help="carpeta donde dejar además un CSV por tabla")
    a = ap.parse_args(argv)
    if not sb.configurado():
        sys.exit("Faltan SUPABASE_URL y SUPABASE_KEY (ver el encabezado de este archivo).")
    if not dk.ruta_configurada():
        sys.exit("Falta la ruta de la base DuckDB: python3 supabase/db_duckdb.py --ruta /Volumes/<disco>/goles.duckdb")
    try:
        dk.revisar_disco(dk.ruta())
    except dk.DiscoNoConectado as e:
        sys.exit(str(e))
    print(f"Copiando Supabase -> {dk.ruta()}")
    distintas = []
    for t in a.tablas:
        r = copiar(t, a.respaldo_csv)
        if r and r[0] != r[1]:
            distintas.append(t)
    if distintas:
        print(f"Revisar: las filas no coinciden en {', '.join(distintas)}")
        return 1
    print("Listo: todas las tablas copiadas. Desde ahora los scripts y la app usan DuckDB "
          "(para volver a Supabase en una terminal: export GOLES_BACKEND=supabase).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
