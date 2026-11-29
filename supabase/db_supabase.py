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


def _credenciales():
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_KEY")
    if not (url and key):
        try:  # dentro de Streamlit
            import streamlit as st
            url, key = st.secrets.get("SUPABASE_URL"), st.secrets.get("SUPABASE_KEY")
        except Exception:
            pass
    return url, key


def _tabla(nombre):
    return cliente().schema(os.environ.get("SUPABASE_SCHEMA", "public")).table(nombre)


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


def leer(tabla: str, orden: str | None = None, **filtros) -> pd.DataFrame:
    """Trae la tabla completa (pagina de a 1.000 filas). filtros: columna=valor."""
    filas, desde, paso = [], 0, 1000
    while True:
        q = _tabla(tabla).select("*")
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
            _tabla(tabla).upsert(parte, on_conflict=conflicto).execute()
        else:
            _tabla(tabla).insert(parte).execute()
    return len(regs)


def reemplazar(tabla: str, df: pd.DataFrame, **filtros) -> int:
    """Borra las filas que cumplen los filtros (p. ej. temporada=2026) y sube df en su lugar."""
    q = _tabla(tabla).delete()
    for col, val in filtros.items():
        q = q.eq(col, val)
    q.execute()
    return subir(tabla, df)


def actualizar(tabla: str, valores: dict, **filtros) -> int:
    """Actualiza las filas que cumplen los filtros (columna=valor) y devuelve cuántas cambiaron."""
    q = _tabla(tabla).update(valores)
    for col, val in filtros.items():
        q = q.eq(col, val)
    return len(q.execute().data)
