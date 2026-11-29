"""Lectura de datos desde Supabase para la app (S13). Caché de 1 hora."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

_RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_RAIZ / "supabase"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import db_supabase  # noqa: E402
import estadisticas  # noqa: E402


@st.cache_data(ttl=3600)
def cargar_partidos() -> pd.DataFrame:
    """Tabla ``partidos``; los números llegan como JSON, así que se convierten."""
    df = db_supabase.leer("partidos", orden="fecha")
    for c in ("temporada", "goles_local", "goles_visita", "total_goles", "neutral"):
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    df = df.dropna(subset=["temporada", "goles_local", "goles_visita"]).copy()
    for c in ("temporada", "goles_local", "goles_visita"):
        df[c] = df[c].astype("int64")
    df["total_goles"] = df["goles_local"] + df["goles_visita"]
    return df.reset_index(drop=True)


@st.cache_data(ttl=3600)
def cargar_calendario() -> pd.DataFrame:
    """Tabla ``fbref_calendario`` (temporada, local, visita, wk)."""
    df = db_supabase.leer("fbref_calendario")
    if len(df) == 0:
        return pd.DataFrame(columns=["temporada", "local", "visita", "wk"])
    df = df[["temporada", "local", "visita", "wk"]].copy()
    df["temporada"] = pd.to_numeric(df["temporada"], errors="coerce")
    df = df.dropna(subset=["temporada"])
    df["temporada"] = df["temporada"].astype("int64")
    return df.reset_index(drop=True)


def cargar() -> pd.DataFrame:
    """Partidos jugados con jornada, listos para ``estadisticas``."""
    return estadisticas.preparar(cargar_partidos(), cargar_calendario())


COLUMNAS_EVENTOS = ["temporada", "fecha", "match_id", "local", "visita", "equipo",
                    "jugador", "tipo", "minuto", "minuto_extra"]


@st.cache_data(ttl=3600)
def cargar_eventos() -> pd.DataFrame:
    """Tabla ``eventos_partido`` (S16). Si falta o está vacía devuelve un DataFrame vacío."""
    try:
        df = db_supabase.leer("eventos_partido")
    except Exception:  # noqa: BLE001 - la tabla puede no existir todavía
        df = pd.DataFrame()
    if len(df) == 0:
        return pd.DataFrame(columns=COLUMNAS_EVENTOS)
    for c in ("temporada", "minuto", "minuto_extra"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["temporada", "minuto"]).copy()
    df["temporada"] = df["temporada"].astype("int64")
    df["minuto"] = df["minuto"].astype("int64")
    df["minuto_extra"] = df["minuto_extra"].fillna(0).astype("int64")
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    return df.reset_index(drop=True)
