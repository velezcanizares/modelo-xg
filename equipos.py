"""Único lugar que normaliza nombres de equipos contra el catálogo `equivalencia_equipos`."""
import sys
import unicodedata
from pathlib import Path

import pandas as pd

SEMILLA = Path(__file__).parent / "equivalencia_equipos.csv"


class EquipoSinEquivalencia(Exception):
    pass


def cargar_equivalencias(origen="base"):
    """{nombre_fuente: nombre canónico}; origen "base" (Supabase) o "csv" (semilla)."""
    if origen == "base":
        sys.path.insert(0, str(Path(__file__).parent / "supabase"))
        import db_supabase
        d = db_supabase.leer("equivalencia_equipos")
    elif origen == "csv":
        d = pd.read_csv(SEMILLA, encoding="utf-8")
    else:
        raise ValueError(f"origen desconocido: {origen!r}")
    return dict(zip(d["nombre_fuente"], d["nombre"]))


def _clave(s):
    sin = "".join(c for c in unicodedata.normalize("NFD", str(s)) if unicodedata.category(c) != "Mn")
    return sin.strip().lower()


def normalizar(nombre, equivalencias):
    """Nombre canónico o None si no hay equivalencia (ignora tildes, mayúsculas y espacios extremos)."""
    claves = {_clave(k): v for k, v in equivalencias.items()}
    claves.update({_clave(v): v for v in equivalencias.values()})
    return claves.get(_clave(nombre))


def homologar(df, columnas, equivalencias):
    """Copia de df con las columnas en nombre canónico; no cambia nada si algún nombre no existe."""
    nuevas = {col: df[col].map(lambda n: normalizar(n, equivalencias)) for col in columnas}
    faltan = set()
    for col in columnas:
        faltan |= set(df.loc[nuevas[col].isna(), col])
    if faltan:
        raise EquipoSinEquivalencia(f"Equipos sin equivalencia: {sorted(faltan)}")
    salida = df.copy()
    for col in columnas:
        salida[col] = nuevas[col]
    return salida
