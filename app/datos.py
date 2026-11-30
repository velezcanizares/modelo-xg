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
    """Tabla ``eventos_partido`` (S16). Si falta (tabla inexistente) o está vacía devuelve un DataFrame vacío;
    cualquier otro error se propaga."""
    try:
        df = db_supabase.leer("eventos_partido")
    except Exception as e:  # noqa: BLE001 - solo se silencia la tabla inexistente
        texto = str(e).lower()
        if "does not exist" not in texto and "could not find the table" not in texto:
            raise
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


# ---------------------------------------------------------------- E10 (S21): página Equipos
COLUMNAS_STATS = ["temporada", "fecha", "match_id", "local", "visita", "equipo", "condicion",
                  "posesion", "faltas", "corners", "tiros", "tiros_al_arco"]


@st.cache_data(ttl=3600)
def cargar_estadisticas_equipo() -> pd.DataFrame:
    """Tabla ``estadisticas_equipo_partido`` (S16): una fila por equipo y partido.

    Si está vacía devuelve un DataFrame vacío con las columnas esperadas. Un fallo de lectura se propaga
    (la página lo muestra como error de Supabase).
    """
    df = db_supabase.leer("estadisticas_equipo_partido")
    if len(df) == 0:
        return pd.DataFrame(columns=COLUMNAS_STATS)
    for c in ("temporada", "posesion", "faltas", "corners", "tiros", "tiros_al_arco"):
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["temporada"]).copy()
    df["temporada"] = df["temporada"].astype("int64")
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    return df.reset_index(drop=True)


@st.cache_data(ttl=3600)
def cargar_calendario_arbitro() -> pd.DataFrame:
    """Tabla ``fbref_calendario`` con ``arbitro`` (temporada, local, visita, wk, arbitro)."""
    columnas = ["temporada", "local", "visita", "wk", "arbitro"]
    df = db_supabase.leer("fbref_calendario")
    if len(df) == 0:
        return pd.DataFrame(columns=columnas)
    if "arbitro" not in df:
        df["arbitro"] = None
    df = df[columnas].copy()
    df["temporada"] = pd.to_numeric(df["temporada"], errors="coerce")
    df = df.dropna(subset=["temporada"])
    df["temporada"] = df["temporada"].astype("int64")
    return df.reset_index(drop=True)


def cargar_equipos() -> pd.DataFrame:
    """Una fila por equipo y partido jugado, con córners, tarjetas, tiros, faltas, jornada y árbitro."""
    import equipos_stats  # noqa: PLC0415 - evita ciclo de importación en la carga del módulo
    return equipos_stats.preparar_equipos(cargar_estadisticas_equipo(), cargar_eventos(),
                                          cargar_partidos(), cargar_calendario_arbitro())


# ---------------------------------------------------------------- E11: Jugadores y posiciones
@st.cache_data(ttl=3600)
def cargar_jugadores_crudo(temporada: int) -> pd.DataFrame:
    """Tabla ``jugadores_partido`` de una temporada (se filtra en Supabase para no traer las ~21.000 filas)."""
    return db_supabase.leer("jugadores_partido", temporada=int(temporada))


def cargar_jugadores(temporada: int) -> pd.DataFrame:
    """Filas de jugadores de partidos jugados de ``temporada``, con jornada."""
    import jugadores_stats  # noqa: PLC0415
    return jugadores_stats.preparar_jugadores(cargar_jugadores_crudo(temporada), cargar_partidos(),
                                              cargar_calendario(), cargar_catalogo())


@st.cache_data(ttl=3600)
def cargar_catalogo() -> dict:
    """Catálogo de nombres de equipo desde la semilla ``equivalencia_equipos.csv`` del repo (sin red)."""
    if str(_RAIZ) not in sys.path:
        sys.path.insert(0, str(_RAIZ))
    import equipos  # noqa: PLC0415
    return equipos.cargar_equivalencias("csv")
