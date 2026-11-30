"""Migración: deja todos los nombres de equipo de Supabase en su nombre canónico.

Catálogo: la semilla equivalencia_equipos.csv (este script la carga). Tablas y columnas revisadas:
ver TABLAS. Requiere SUPABASE_URL y SUPABASE_KEY (clave secreta) en el entorno; nunca van en el código.

Uso (desde cualquier carpeta; los respaldos se guardan en ./respaldos/<AAAAMMDD-HHMMSS>/):
    export SUPABASE_URL="https://<ref>.supabase.co"
    export SUPABASE_KEY="<clave secreta, sb_secret_... o service_role>"
    python3 supabase/homologar_supabase.py --simular    # 1.º: solo muestra qué cambiaría
    python3 supabase/homologar_supabase.py --aplicar    # 2.º: sube el catálogo y actualiza

Antes de planificar o escribir se respalda cada tabla leída en CSV. Si hay nombres sin equivalencia,
el script aborta con código 1 sin escribir. Al aplicar, vuelve a leer y verifica que no quede ningún
nombre fuera del catálogo (si queda alguno, lo lista y sale con código 1).

Colisiones: si al homologar dos filas quedarían con la misma clave única (p. ej. la misma
fecha/local/visita ya guardada con el nombre canónico), el script lo detecta antes de escribir:
imprime "Colisión de clave en <tabla>: <clave>" por cada una, sale con código 1 y no escribe nada
(también en --simular). Hay que resolver esas filas duplicadas a mano; el respaldo permite restaurar.
Si una escritura falla a mitad de --aplicar, imprime "Error al aplicar: <detalle>" y
"Restaurar desde el respaldo: <carpeta>" y sale con código 1. Si la carpeta de respaldo con la marca
de tiempo ya existe, usa otra con sufijo (-2, -3, ...).
Si falla la relectura de verificación, imprime "Error al verificar: <detalle>" y la carpeta de respaldo, y sale con 1.
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI))
import db_supabase as db  # noqa: E402

sys.path.insert(0, str(AQUI.parent))
import equipos  # noqa: E402

TABLAS = {
    "partidos": ["local", "visita"],
    "fbref_calendario": ["local", "visita"],
    "clima_partidos": ["local", "visita"],
    "pronosticos_backtest": ["local", "visita"],
    "jugadores_partido": ["local", "visita", "equipo"],
    "estadio_habitual": ["equipo"],
}
CLAVES = {
    "partidos": ["fecha", "local", "visita"],
    "clima_partidos": ["fecha", "local", "visita"],
    "estadio_habitual": ["equipo", "desde"],
    "pronosticos_backtest": ["temporada", "fecha", "local", "visita"],
}
COLUMNAS_PLAN = ["tabla", "columna", "crudo", "canonico", "filas"]


def _columnas(tabla, df):
    return [c for c in TABLAS[tabla] if c in df.columns]


def planificar(datos, equivalencias):
    """Plan de cambios: una fila por tabla, columna y nombre crudo distinto de su canónico."""
    filas, faltan = [], set()
    for tabla, df in datos.items():
        for col in _columnas(tabla, df):
            for crudo in df[col].dropna().unique():
                canon = equipos.normalizar(crudo, equivalencias)
                if canon is None:
                    faltan.add(crudo)
                elif canon != crudo:
                    filas.append((tabla, col, crudo, canon, int((df[col] == crudo).sum())))
    if faltan:
        raise equipos.EquipoSinEquivalencia(f"Equipos sin equivalencia: {sorted(faltan)}")
    return pd.DataFrame(filas, columns=COLUMNAS_PLAN)


def colisiones(datos, equivalencias):
    """Claves únicas duplicadas que resultarían tras homologar, una línea por clave (sin modificar datos)."""
    lineas = []
    for tabla, clave in CLAVES.items():
        df = datos.get(tabla)
        if df is None or not all(c in df.columns for c in clave):
            continue
        k = df[clave].copy()
        for col in set(clave) & set(TABLAS[tabla]):
            k[col] = k[col].map(lambda n: equipos.normalizar(n, equivalencias) or n)
        vistos, repetidos = set(), []
        for fila in k.itertuples(index=False, name=None):
            fila = tuple(v.item() if hasattr(v, "item") else v for v in fila)
            if fila in vistos and fila not in repetidos:
                repetidos.append(fila)
            vistos.add(fila)
        lineas += [f"Colisión de clave en {tabla}: {fila!r}" for fila in repetidos]
    return lineas


def _no_existe(e):
    m = str(e).lower()
    return "does not exist" in m or "could not find the table" in m


# Tablas con columna liga (migración 002): el catálogo de esta migración es solo de Chile
CON_LIGA = {"partidos", "fbref_calendario", "jugadores_partido", "eventos_partido", "estadisticas_equipo_partido"}


def _filtro_liga(tabla):
    return {"liga": "CHI"} if tabla in CON_LIGA else {}


def _leer_tablas():
    datos = {}
    for tabla in TABLAS:
        try:
            datos[tabla] = db.leer(tabla, **_filtro_liga(tabla))
        except Exception as e:
            if not _no_existe(e):
                raise
            print(f"{tabla}: no existe, se omite")
    return datos


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Homologa los nombres de equipo en Supabase.")
    modo = ap.add_mutually_exclusive_group()
    modo.add_argument("--simular", action="store_true", help="solo muestra los cambios (por defecto)")
    modo.add_argument("--aplicar", action="store_true", help="sube el catálogo y actualiza las tablas")
    ap.add_argument("--respaldos", type=Path, default=Path("respaldos"), help="carpeta de respaldos")
    args = ap.parse_args(argv)

    if not db.configurado():
        print("Faltan SUPABASE_URL y SUPABASE_KEY (clave secreta).")
        return 1

    semilla = pd.read_csv(equipos.SEMILLA, encoding="utf-8")
    equivalencias = equipos.cargar_equivalencias("csv")
    datos = _leer_tablas()

    marca = datetime.now().strftime("%Y%m%d-%H%M%S")
    args.respaldos.mkdir(parents=True, exist_ok=True)
    carpeta, n = args.respaldos / marca, 1
    while True:
        try:
            carpeta.mkdir(exist_ok=False)
            break
        except FileExistsError:
            n += 1
            carpeta = args.respaldos / f"{marca}-{n}"
    for tabla, df in datos.items():
        df.to_csv(carpeta / f"{tabla}.csv", index=False, encoding="utf-8")
    print(f"Respaldo en {carpeta}")

    try:
        plan = planificar(datos, equivalencias)
    except equipos.EquipoSinEquivalencia as e:
        print(e)
        return 1
    choques = colisiones(datos, equivalencias)
    if choques:
        print("\n".join(choques))
        return 1
    for r in plan.itertuples(index=False):
        print(f"{r.tabla}.{r.columna}: {r.crudo} -> {r.canonico} ({r.filas} filas)")
    if plan.empty:
        print("Nada que cambiar")
    if not args.aplicar:
        return 0

    try:
        db.subir("equivalencia_equipos", semilla, "nombre_fuente")
        for r in plan.itertuples(index=False):
            db.actualizar(r.tabla, {r.columna: r.canonico}, **{r.columna: r.crudo}, **_filtro_liga(r.tabla))
    except Exception as e:
        print(f"Error al aplicar: {e}")
        print(f"Restaurar desde el respaldo: {carpeta}")
        return 1

    canonicos = set(equivalencias.values())
    try:
        sobrantes = [f"{t}.{c}: {n}" for t, df in _leer_tablas().items() for c in _columnas(t, df)
                     for n in df[c].dropna().unique() if n not in canonicos]
    except Exception as e:
        print(f"Error al verificar: {e}")
        print(f"Restaurar desde el respaldo: {carpeta}")
        return 1
    if sobrantes:
        print("Verificación: quedan nombres fuera del catálogo:")
        print("\n".join(sobrantes))
        return 1
    print("Verificación: sin nombres fuera del catálogo")
    return 0


if __name__ == "__main__":
    sys.exit(main())
