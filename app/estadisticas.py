"""Cálculos de Tendencias v1 (E2a, S10 y S4 de odd/tasks/app-estadisticas.md).

Módulo puro: solo pandas, sin Streamlit, sin red y sin lectura de archivos.
Ninguna función modifica sus argumentos.

Definiciones (S10):
- Partidos adjudicados en mesa (``fin_partido == "ADJ"``) se excluyen de todas las
  estadísticas, porque su marcador no se jugó (lo hace ``preparar``).
- Más de X: el partido cuenta si ``total_goles > X``. Ambos marcan: los dos equipos
  hacen al menos un gol. Valla invicta de un equipo: no recibe goles.
- Local / empate / visita salen del marcador; en cancha neutral se usa el "local" nominal.
- Los porcentajes son sobre los partidos jugados de la selección y NO se redondean aquí
  (el redondeo a 1 decimal es solo de presentación). Una selección vacía devuelve
  ``None`` en vez de dividir por cero.
- Histórico: todas las temporadas anteriores a la elegida (para la primera no hay).
- Jornada: viene del calendario (``wk``), cruzando por temporada, local y visita.
  Sin coincidencia queda ``<NA>``.
- Forma (S4), sobre la serie de goles por partido de cada jornada y solo hacia atrás,
  sin datos futuros: "ultimos_5" y "ultimos_10" son medias móviles de las últimas 5 / 10
  jornadas (las primeras usan las que haya); "ponderada" es una media exponencial
  hacia atrás con vida media de 3 jornadas.
"""
from __future__ import annotations

import pandas as pd

LINEAS = (1.5, 2.5, 3.5)
VENTANAS = ("ultimos_5", "ultimos_10", "ponderada")
VIDA_MEDIA_JORNADAS = 3


def preparar(partidos: pd.DataFrame, calendario: pd.DataFrame | None = None) -> pd.DataFrame:
    """Excluye ADJ, recalcula derivados y agrega la columna ``jornada`` (Int64)."""
    df = partidos[partidos["fin_partido"] != "ADJ"].copy().reset_index(drop=True)
    gl, gv = df["goles_local"], df["goles_visita"]
    df["total_goles"] = gl + gv
    df["ambos_marcan"] = ((gl > 0) & (gv > 0)).astype(bool)
    df["resultado"] = "E"
    df.loc[gl > gv, "resultado"] = "L"
    df.loc[gl < gv, "resultado"] = "V"
    df["jornada"] = _jornadas(df, calendario)
    return df


def _jornadas(df: pd.DataFrame, calendario: pd.DataFrame | None) -> pd.Series:
    """Jornada de cada partido según el calendario; ``<NA>`` si no hay cruce."""
    vacia = pd.Series(pd.array([pd.NA] * len(df), dtype="Int64"), index=df.index)
    if calendario is None or len(calendario) == 0:
        return vacia
    claves = ["temporada", "local", "visita"]
    cal = calendario[claves + ["wk"]].drop_duplicates(claves).copy()
    cal["jornada"] = pd.to_numeric(cal["wk"], errors="coerce").astype("Int64")
    unido = df[claves].merge(cal[claves + ["jornada"]], on=claves, how="left")
    return pd.Series(unido["jornada"].astype("Int64").to_numpy(), index=df.index, dtype="Int64")


def historico(df: pd.DataFrame, temporada: int) -> pd.DataFrame:
    """Partidos de las temporadas anteriores a ``temporada``."""
    return df[df["temporada"] < temporada]


def filtrar(df: pd.DataFrame, temporada: int, jornada_desde: int | None = None,
            jornada_hasta: int | None = None) -> pd.DataFrame:
    """Partidos de una temporada, con límites de jornada inclusivos opcionales.

    Con algún límite, los partidos sin jornada quedan fuera; sin límites se mantienen.
    """
    sel = df[df["temporada"] == temporada]
    if jornada_desde is not None:
        sel = sel[sel["jornada"].notna() & (sel["jornada"] >= jornada_desde)]
    if jornada_hasta is not None:
        sel = sel[sel["jornada"].notna() & (sel["jornada"] <= jornada_hasta)]
    return sel


def _pct(serie_bool: pd.Series) -> float | None:
    """Porcentaje de verdaderos; ``None`` si la serie está vacía."""
    if len(serie_bool) == 0:
        return None
    return float(serie_bool.mean() * 100)


def pct_mas_de(df: pd.DataFrame, linea: float) -> float | None:
    """% de partidos con ``total_goles > linea``."""
    return _pct(df["total_goles"] > linea)


def pct_ambos_marcan(df: pd.DataFrame) -> float | None:
    """% de partidos en que ambos equipos marcan."""
    return _pct(df["ambos_marcan"].astype(bool))


def goles_por_partido(df: pd.DataFrame) -> float | None:
    """Promedio de goles totales por partido."""
    if len(df) == 0:
        return None
    return float(df["total_goles"].mean())


def pct_resultados(df: pd.DataFrame) -> dict:
    """% de local (L), empate (E) y visita (V)."""
    return {k: _pct(df["resultado"] == k) for k in ("L", "E", "V")}


def delta(valor: float | None, referencia: float | None) -> float | None:
    """Diferencia ``valor - referencia``; ``None`` si falta alguno."""
    if valor is None or referencia is None:
        return None
    return valor - referencia


def por_temporada(df: pd.DataFrame) -> pd.DataFrame:
    """Una fila por temporada (ascendente) con las métricas de Tendencias."""
    filas = []
    for temporada, g in df.groupby("temporada", sort=True):
        res = pct_resultados(g)
        filas.append({
            "temporada": temporada,
            "partidos": len(g),
            "goles_pp": goles_por_partido(g),
            "goles_local_pp": float(g["goles_local"].mean()),
            "goles_visita_pp": float(g["goles_visita"].mean()),
            "pct_mas_1_5": pct_mas_de(g, 1.5),
            "pct_mas_2_5": pct_mas_de(g, 2.5),
            "pct_mas_3_5": pct_mas_de(g, 3.5),
            "pct_ambos_marcan": pct_ambos_marcan(g),
            "pct_local": res["L"],
            "pct_empate": res["E"],
            "pct_visita": res["V"],
        })
    columnas = ["temporada", "partidos", "goles_pp", "goles_local_pp", "goles_visita_pp",
                "pct_mas_1_5", "pct_mas_2_5", "pct_mas_3_5", "pct_ambos_marcan",
                "pct_local", "pct_empate", "pct_visita"]
    return pd.DataFrame(filas, columns=columnas)


def por_jornada(df: pd.DataFrame, ventana: str) -> pd.DataFrame:
    """Goles por partido de cada jornada y su ``forma`` según la ventana (solo hacia atrás)."""
    if ventana not in VENTANAS:
        raise ValueError(f"Ventana desconocida: {ventana!r}; use una de {VENTANAS}")
    con = df[df["jornada"].notna()]
    g = (con.groupby(con["jornada"].astype("int64"))["total_goles"]
         .agg(partidos="size", goles_pp="mean").reset_index().sort_values("jornada"))
    serie = g["goles_pp"].astype(float)
    if ventana == "ponderada":
        forma = serie.ewm(halflife=VIDA_MEDIA_JORNADAS, adjust=True).mean()
    else:
        n = 5 if ventana == "ultimos_5" else 10
        forma = serie.rolling(n, min_periods=1).mean()
    g["forma"] = forma
    return g[["jornada", "partidos", "goles_pp", "forma"]].reset_index(drop=True)


def ranking_equipos(df: pd.DataFrame, linea: float) -> pd.DataFrame:
    """Ranking por equipo para la línea dada, ordenado por ``pct_linea`` desc y equipo asc."""
    sobre = df["total_goles"] > linea
    ambos = df["ambos_marcan"].astype(bool)
    local = pd.DataFrame({
        "equipo": df["local"], "es_local": True, "gf": df["goles_local"],
        "gc": df["goles_visita"], "sobre": sobre, "ambos": ambos})
    visita = pd.DataFrame({
        "equipo": df["visita"], "es_local": False, "gf": df["goles_visita"],
        "gc": df["goles_local"], "sobre": sobre, "ambos": ambos})
    largo = pd.concat([local, visita], ignore_index=True)

    def fila(equipo, g):
        loc, vis = g[g["es_local"]], g[~g["es_local"]]
        return {
            "equipo": equipo,
            "pj": len(g),
            "gf_pp": float(g["gf"].mean()),
            "gc_pp": float(g["gc"].mean()),
            "pct_linea": _pct(g["sobre"]),
            "pct_linea_local": _pct(loc["sobre"]),
            "pct_linea_visita": _pct(vis["sobre"]),
            "pct_ambos_marcan": _pct(g["ambos"]),
            "pct_valla_invicta": _pct(g["gc"] == 0),
        }

    columnas = ["equipo", "pj", "gf_pp", "gc_pp", "pct_linea", "pct_linea_local",
                "pct_linea_visita", "pct_ambos_marcan", "pct_valla_invicta"]
    filas = [fila(e, g) for e, g in largo.groupby("equipo", sort=True)]
    out = pd.DataFrame(filas, columns=columnas)
    return out.sort_values(["pct_linea", "equipo"], ascending=[False, True],
                           kind="stable").reset_index(drop=True)


def distribucion_goles(df: pd.DataFrame) -> pd.DataFrame:
    """% de partidos con 0, 1, ..., 5 y 6+ goles totales (siempre siete filas)."""
    etiquetas = ["0", "1", "2", "3", "4", "5", "6+"]
    topados = df["total_goles"].clip(upper=6).astype(int)
    n = len(df)
    pct = [float((topados == k).sum() / n * 100) if n else 0.0 for k in range(7)]
    return pd.DataFrame({"goles": etiquetas, "pct": pct})


def fmt_num(valor: float | None, decimales: int = 1) -> str:
    """Formato con coma decimal; ``—`` si no hay valor."""
    if valor is None or pd.isna(valor):
        return "—"
    return f"{valor:.{decimales}f}".replace(".", ",")
