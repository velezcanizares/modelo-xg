"""Lectura y escritura de las tablas del modelo de goles en Supabase.

Configuración (nunca escribas las claves en el código):
    export SUPABASE_URL="https://<ref>.supabase.co"
    export SUPABASE_KEY="<clave>"     # publishable para solo leer; secret (service_role) para escribir
    export SUPABASE_SCHEMA="public"   # opcional, por defecto public

En la app Streamlit también se pueden poner en .streamlit/secrets.toml:
    SUPABASE_URL = "..."
    SUPABASE_KEY = "..."

Requiere:  pip install supabase pandas
"""
import math
import os

import pandas as pd

_cliente = None
_cliente_escritura = None


def _credenciales():
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_KEY")
    if not (url and key):
        try:  # dentro de Streamlit
            import streamlit as st
            url, key = st.secrets.get("SUPABASE_URL"), st.secrets.get("SUPABASE_KEY")
        except Exception:
            pass
    return url, key


def _tabla(nombre, escritura: bool = False):
    c = cliente_escritura() if escritura else cliente()
    return c.schema(os.environ.get("SUPABASE_SCHEMA", "public")).table(nombre)


def _clave_secreta():
    """SUPABASE_SECRET_KEY (entorno o secrets de Streamlit): solo para escribir desde la app (botón Actualizar)."""
    key = os.environ.get("SUPABASE_SECRET_KEY")
    if not key:
        try:
            import streamlit as st
            key = st.secrets.get("SUPABASE_SECRET_KEY")
        except Exception:
            key = None
    return key


def puede_escribir() -> bool:
    """Hay una clave secreta separada para escribir (en los scripts, SUPABASE_KEY ya suele ser la secreta)."""
    return bool(_clave_secreta())


def cliente_escritura():
    """Cliente con la clave secreta si existe SUPABASE_SECRET_KEY; si no, el cliente de siempre."""
    global _cliente_escritura
    key = _clave_secreta()
    if not key:
        return cliente()
    if _cliente_escritura is None:
        from supabase import create_client
        url, _ = _credenciales()
        _cliente_escritura = create_client(url, key)
    return _cliente_escritura


def configurado() -> bool:
    url, key = _credenciales()
    return bool(url and key)


def cliente():
    global _cliente
    if _cliente is None:
        from supabase import create_client
        url, key = _credenciales()
        if not (url and key):
            raise RuntimeError("Faltan SUPABASE_URL y SUPABASE_KEY (variables de entorno o secrets.toml)")
        _cliente = create_client(url, key)
    return _cliente


def leer(tabla: str, orden: str | None = None, columnas: str = "*", **filtros) -> pd.DataFrame:
    """Trae la tabla completa (pagina de a 1.000 filas). filtros: columna=valor; columnas: "a,b,c"."""
    filas, desde, paso = [], 0, 1000
    while True:
        q = _tabla(tabla).select(columnas)
        for col, val in filtros.items():
            q = q.eq(col, val)
        if orden:
            q = q.order(orden)
        lote = q.range(desde, desde + paso - 1).execute().data
        filas += lote
        if len(lote) < paso:
            break
        desde += paso
    return pd.DataFrame(filas)


def _registros(df: pd.DataFrame) -> list[dict]:
    out = []
    for r in df.to_dict("records"):
        out.append({k: (None if (isinstance(v, float) and math.isnan(v)) or v is pd.NA or v is pd.NaT else v)
                    for k, v in r.items()})
    return out


def subir(tabla: str, df: pd.DataFrame, conflicto: str | None = None, lote: int = 500) -> int:
    """Inserta o actualiza (upsert) filas. conflicto: columnas de la clave única, p. ej. "fecha,local,visita"."""
    regs = _registros(df)
    for i in range(0, len(regs), lote):
        parte = regs[i:i + lote]
        if conflicto:
            _tabla(tabla, escritura=True).upsert(parte, on_conflict=conflicto).execute()
        else:
            _tabla(tabla, escritura=True).insert(parte).execute()
    return len(regs)


def reemplazar(tabla: str, df: pd.DataFrame, **filtros) -> int:
    """Borra las filas que cumplen los filtros (p. ej. temporada=2026) y sube df en su lugar."""
    q = _tabla(tabla, escritura=True).delete()
    for col, val in filtros.items():
        q = q.eq(col, val)
    q.execute()
    return subir(tabla, df)


def actualizar(tabla: str, valores: dict, **filtros) -> int:
    """Actualiza las filas que cumplen los filtros (columna=valor) y devuelve cuántas cambiaron."""
    q = _tabla(tabla, escritura=True).update(valores)
    for col, val in filtros.items():
        q = q.eq(col, val)
    return len(q.execute().data)


def borrar(tabla: str, columna: str, valores: list, lote: int = 200, **filtros) -> None:
    """Borra las filas cuya ``columna`` está en ``valores`` (y que cumplen los filtros columna=valor)."""
    valores = list(valores)
    for i in range(0, len(valores), lote):
        q = _tabla(tabla, escritura=True).delete().in_(columna, valores[i:i + lote])
        for col, val in filtros.items():
            q = q.eq(col, val)
        q.execute()


def rpc(nombre: str, params: dict | None = None):
    """Llama a una función de la base (p. ej. ``reservar_actualizacion``, migración 005) con el cliente de
    escritura y devuelve sus filas (``.data``). Si la función no existe, el cliente levanta una excepción."""
    c = cliente_escritura().schema(os.environ.get("SUPABASE_SCHEMA", "public"))
    return c.rpc(nombre, params or {}).execute().data


def insertar(tabla: str, fila: dict) -> dict:
    """Inserta una fila y devuelve la fila guardada (con su id)."""
    return _tabla(tabla, escritura=True).insert(_registros(pd.DataFrame([fila]))[0]).execute().data[0]


# ---------------------------------------------------------------- DuckDB local
# Si hay una base DuckDB configurada (GOLES_DB, o la ruta guardada con `python3 supabase/db_duckdb.py --ruta`),
# o GOLES_BACKEND=duckdb, todas las funciones de este módulo pasan a leer y escribir en DuckDB. Así el resto
# del código no cambia. GOLES_BACKEND=supabase obliga a usar Supabase aunque haya una ruta guardada.
def _cargar_duckdb():
    import importlib.util
    from pathlib import Path
    ruta = Path(__file__).with_name("db_duckdb.py")
    spec = importlib.util.spec_from_file_location("db_duckdb", ruta)
    import sys
    if "db_duckdb" in sys.modules:
        return sys.modules["db_duckdb"]
    mod = importlib.util.module_from_spec(spec)
    sys.modules["db_duckdb"] = mod
    spec.loader.exec_module(mod)
    return mod


_duck = _cargar_duckdb()
BACKEND = "duckdb" if _duck.usar_duckdb() else "supabase"
if BACKEND == "duckdb":
    for _nombre in ("leer", "subir", "reemplazar", "actualizar", "borrar", "rpc", "insertar", "configurado",
                    "puede_escribir", "cliente", "cliente_escritura"):
        globals()[_nombre] = getattr(_duck, _nombre)
