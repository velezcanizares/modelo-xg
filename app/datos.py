"""Lectura de datos desde Supabase para la app (S13). Caché de 1 hora.

E12: todas las lecturas se filtran por la liga elegida (``liga_actual``, guardada en ``st.session_state``
por el selector de ``app.py``; por defecto Chile). La caché se guarda por liga.
"""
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

LIGA_POR_DEFECTO = "CHI"
LIGAS_RESPALDO = [{"codigo": "CHI", "nombre": "Primera División de Chile", "pais": "Chile", "orden": 1,
                   "temporada_cruzada": False}]


def liga_actual() -> str:
    """Código de la liga elegida en el selector (``CHI`` si no hay selector, como en las pruebas)."""
    try:
        return st.session_state.get("liga") or LIGA_POR_DEFECTO
    except Exception:  # noqa: BLE001 - fuera de Streamlit
        return LIGA_POR_DEFECTO


@st.cache_data(ttl=3600)
def cargar_ligas() -> list[dict]:
    """Tabla ``ligas`` (migración 002) ordenada; si no existe, solo Chile."""
    try:
        df = db_supabase.leer("ligas", orden="orden")
    except Exception:  # noqa: BLE001 - base sin la migración 002
        return LIGAS_RESPALDO
    if len(df) == 0 or "codigo" not in df:
        return LIGAS_RESPALDO
    return df.to_dict("records")


def info_liga(codigo: str | None = None) -> dict:
    codigo = codigo or liga_actual()
    return next((x for x in cargar_ligas() if x.get("codigo") == codigo),
                {"codigo": codigo, "nombre": codigo, "pais": "", "temporada_cruzada": False})


def nombre_liga(codigo: str | None = None) -> str:
    return info_liga(codigo).get("nombre") or (codigo or liga_actual())


TORNEOS = {1: "Apertura", 2: "Apertura (playoffs)", 3: "Clausura", 4: "Clausura (playoffs)"}


FUENTE_ESPN = ("**Fuente:** base Supabase del proyecto (API pública de ESPN, cargada con `bajar_espn.py`). "
               "Jornada aproximada: número de partido de cada equipo en la fase regular.")


def fuente(texto_chile: str, reemplazo: tuple[str, str] | None = None) -> str:
    """Nota de fuente de la página: la de Chile tal cual; en las ligas ESPN, la fuente cambia."""
    if liga_actual() == LIGA_POR_DEFECTO:
        return texto_chile
    if reemplazo and reemplazo[0] in texto_chile:
        return texto_chile.replace(reemplazo[0], reemplazo[1])
    return FUENTE_ESPN


def indice_temporada(temporadas: list[int]) -> int:
    """Índice de la temporada que se elige por defecto: la última, salvo que sea de playoffs (Argentina),
    en cuyo caso la última de fase regular."""
    for i in range(len(temporadas) - 1, -1, -1):
        t = int(temporadas[i])
        if not (t > 9999 and t % 10 in (2, 4)):
            return i
    return max(len(temporadas) - 1, 0)


def etiqueta_temporada(temporada: int, codigo: str | None = None) -> str:
    """2025 -> «2025-26» en las ligas de temporada cruzada (Europa); si no, «2025»."""
    t = int(temporada)
    if t > 9999:  # año*10 + torneo (Argentina, ver bajar_espn.codigo_temporada)
        return f"{t // 10} {TORNEOS.get(t % 10, '')}".strip()
    return f"{t}-{str(t + 1)[-2:]}" if info_liga(codigo).get("temporada_cruzada") else str(t)


def _leer(tabla: str, liga: str, orden: str | None = None, **filtros) -> pd.DataFrame:
    """Lee ``tabla`` filtrada por liga. Una base sin la columna ``liga`` (antes de la migración 002) solo
    tiene Chile: se lee sin filtro y se devuelve vacía para las demás ligas."""
    try:
        return db_supabase.leer(tabla, orden=orden, liga=liga, **filtros)
    except Exception as e:  # noqa: BLE001
        if "liga" not in str(e).lower():
            raise
        return db_supabase.leer(tabla, orden=orden, **filtros) if liga == LIGA_POR_DEFECTO else pd.DataFrame()


def cargar_partidos() -> pd.DataFrame:
    """Tabla ``partidos`` de la liga elegida; los números llegan como JSON, así que se convierten."""
    return _cargar_partidos(liga_actual())


@st.cache_data(ttl=3600)
def _cargar_partidos(liga: str) -> pd.DataFrame:
    df = _leer("partidos", liga, orden="fecha")
    if len(df) == 0:
        return pd.DataFrame(columns=["temporada", "fecha", "local", "visita", "goles_local", "goles_visita",
                                     "neutral", "fin_partido", "total_goles"])
    for c in ("temporada", "goles_local", "goles_visita", "total_goles", "neutral"):
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    df = df.dropna(subset=["temporada", "goles_local", "goles_visita"]).copy()
    for c in ("temporada", "goles_local", "goles_visita"):
        df[c] = df[c].astype("int64")
    df["total_goles"] = df["goles_local"] + df["goles_visita"]
    return df.reset_index(drop=True)


def cargar_calendario() -> pd.DataFrame:
    """Tabla ``fbref_calendario`` de la liga elegida (temporada, local, visita, wk)."""
    return _cargar_calendario(liga_actual())


@st.cache_data(ttl=3600)
def _cargar_calendario(liga: str) -> pd.DataFrame:
    df = _leer("fbref_calendario", liga)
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


def cargar_eventos() -> pd.DataFrame:
    """Tabla ``eventos_partido`` (S16) de la liga elegida. Si falta (tabla inexistente) o está vacía devuelve
    un DataFrame vacío; cualquier otro error se propaga."""
    return _cargar_eventos(liga_actual())


@st.cache_data(ttl=3600)
def _cargar_eventos(liga: str) -> pd.DataFrame:
    try:
        df = _leer("eventos_partido", liga)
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


def cargar_estadisticas_equipo() -> pd.DataFrame:
    """Tabla ``estadisticas_equipo_partido`` (S16) de la liga elegida: una fila por equipo y partido.

    Si está vacía devuelve un DataFrame vacío con las columnas esperadas. Un fallo de lectura se propaga
    (la página lo muestra como error de Supabase).
    """
    return _cargar_estadisticas_equipo(liga_actual())


@st.cache_data(ttl=3600)
def _cargar_estadisticas_equipo(liga: str) -> pd.DataFrame:
    df = _leer("estadisticas_equipo_partido", liga)
    if len(df) == 0:
        return pd.DataFrame(columns=COLUMNAS_STATS)
    for c in ("temporada", "posesion", "faltas", "corners", "tiros", "tiros_al_arco"):
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["temporada"]).copy()
    df["temporada"] = df["temporada"].astype("int64")
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    return df.reset_index(drop=True)


def cargar_calendario_arbitro() -> pd.DataFrame:
    """Tabla ``fbref_calendario`` de la liga elegida, con ``arbitro`` (temporada, local, visita, wk, arbitro)."""
    return _cargar_calendario_arbitro(liga_actual())


@st.cache_data(ttl=3600)
def _cargar_calendario_arbitro(liga: str) -> pd.DataFrame:
    columnas = ["temporada", "local", "visita", "wk", "arbitro"]
    df = _leer("fbref_calendario", liga)
    if len(df) == 0:
        return pd.DataFrame(columns=columnas)
    if "arbitro" not in df:
        df["arbitro"] = None
    df = df[columnas].copy()
    df["temporada"] = pd.to_numeric(df["temporada"], errors="coerce")
    df = df.dropna(subset=["temporada"])
    df["temporada"] = df["temporada"].astype("int64")
    return df.reset_index(drop=True)


COLUMNAS_CALENDARIO_PREVIA = ["temporada", "wk", "fecha", "hora", "local", "visita", "marcador", "estadio",
                              "arbitro"]


def cargar_calendario_previa() -> pd.DataFrame:
    """Tabla ``fbref_calendario`` de la liga elegida con fecha, hora, marcador, estadio y árbitro (E7, S28):
    de ahí salen los partidos por jugar de la previa."""
    return _cargar_calendario_previa(liga_actual())


@st.cache_data(ttl=3600)
def _cargar_calendario_previa(liga: str) -> pd.DataFrame:
    df = _leer("fbref_calendario", liga)
    if len(df) == 0:
        return pd.DataFrame(columns=COLUMNAS_CALENDARIO_PREVIA)
    for c in COLUMNAS_CALENDARIO_PREVIA:
        if c not in df:
            df[c] = None
    df = df[COLUMNAS_CALENDARIO_PREVIA].copy()
    df["temporada"] = pd.to_numeric(df["temporada"], errors="coerce")
    df = df.dropna(subset=["temporada"])
    df["temporada"] = df["temporada"].astype("int64")
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    return df.reset_index(drop=True)


def cargar_equipos() -> pd.DataFrame:
    """Una fila por equipo y partido jugado, con córners, tarjetas, tiros, faltas, jornada y árbitro."""
    import equipos_stats  # noqa: PLC0415 - evita ciclo de importación en la carga del módulo
    return equipos_stats.preparar_equipos(cargar_estadisticas_equipo(), cargar_eventos(),
                                          cargar_partidos(), cargar_calendario_arbitro())


# ---------------------------------------------------------------- E11: Jugadores y posiciones
def cargar_jugadores_crudo(temporada: int) -> pd.DataFrame:
    """Tabla ``jugadores_partido`` de una temporada de la liga elegida (se filtra en Supabase)."""
    return _cargar_jugadores_crudo(liga_actual(), int(temporada))


@st.cache_data(ttl=3600)
def _cargar_jugadores_crudo(liga: str, temporada: int) -> pd.DataFrame:
    return _leer("jugadores_partido", liga, temporada=int(temporada))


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


# ---------------------------------------------------------------- M6: modelo de machine learning
def _tabla_ausente(e: Exception) -> bool:
    texto = str(e).lower()
    return ("does not exist" in texto or "could not find the table" in texto
            or "pgrst205" in texto or "schema cache" in texto)


def _leer_modelo(tabla: str, liga: str | None = None) -> pd.DataFrame:
    """Lee una tabla del modelo; una tabla inexistente cuenta como vacía y otros errores se propagan."""
    try:
        return _leer(tabla, liga) if liga else db_supabase.leer(tabla)
    except Exception as e:  # noqa: BLE001
        if _tabla_ausente(e):
            return pd.DataFrame()
        raise


def cargar_pronosticos() -> pd.DataFrame:
    """Tabla ``pronosticos_ml`` de la liga elegida (24 mercados por partido por jugar)."""
    return _cargar_pronosticos(liga_actual())


@st.cache_data(ttl=3600)
def _cargar_pronosticos(liga: str) -> pd.DataFrame:
    df = _leer_modelo("pronosticos_ml", liga)
    if len(df) == 0:
        return pd.DataFrame(columns=["generado", "version_modelo", "liga", "temporada", "fecha", "jornada",
                                     "local", "visita", "mercado", "prob", "lambda_local",
                                     "lambda_visita", "modelo"])
    for c in ("temporada", "jornada", "prob", "lambda_local", "lambda_visita"):
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    df["generado"] = pd.to_datetime(df["generado"], utc=True, errors="coerce")
    return df.dropna(subset=["fecha", "prob"]).reset_index(drop=True)


def cargar_cuotas() -> pd.DataFrame:
    """Tabla ``cuotas_ml`` (cuotas de referencia de OddsPapi) de la liga elegida. Una tabla inexistente
    (migración 007 sin aplicar) cuenta como vacía; cualquier otro error se propaga para avisarlo."""
    return _cargar_cuotas(liga_actual())


@st.cache_data(ttl=1800)
def _cargar_cuotas(liga: str) -> pd.DataFrame:
    df = _leer_modelo("cuotas_ml", liga)
    if len(df) == 0:
        return pd.DataFrame(columns=["liga", "temporada", "fecha", "local", "visita", "mercado", "casa",
                                     "cuota", "linea", "prob_implicita", "prob_sin_margen", "obtenido",
                                     "actualizado"])
    for c in ("temporada", "cuota", "linea", "prob_implicita", "prob_sin_margen"):
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    for c in ("obtenido", "actualizado"):
        if c in df:
            df[c] = pd.to_datetime(df[c], utc=True, errors="coerce")
    return df.dropna(subset=["fecha", "cuota"]).reset_index(drop=True)


@st.cache_data(ttl=3600)
def cargar_validacion() -> pd.DataFrame:
    """Tabla ``validacion_ml``: resumen por mercado de la última validación (solo Chile por ahora)."""
    df = _leer_modelo("validacion_ml")
    if len(df) == 0:
        return pd.DataFrame()
    for c in df.columns:
        if c.startswith(("ll_", "delta_", "ci_")) or c == "n":
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["generado"] = pd.to_datetime(df["generado"], utc=True, errors="coerce")
    return df.reset_index(drop=True)


@st.cache_data(ttl=3600)
def cargar_calibracion() -> pd.DataFrame:
    """Tabla ``calibracion_ml``: bins de calibración por mercado y modelo."""
    df = _leer_modelo("calibracion_ml")
    if len(df) == 0:
        return pd.DataFrame()
    for c in ("bin", "p_media", "frecuencia", "n"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.dropna(subset=["bin", "p_media", "frecuencia"]).reset_index(drop=True)
