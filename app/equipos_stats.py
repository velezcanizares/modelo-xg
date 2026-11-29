"""Cálculos de la página Equipos (E10, S21 de odd/tasks/app-estadisticas.md).

Módulo puro: solo pandas, sin Streamlit ni red. Ninguna función modifica sus argumentos.
Reutiliza ``estadisticas`` (``preparar``, ``tramo``, ``TRAMOS``).

Definiciones:
- Una fila por equipo y partido jugado (sin ADJ). Cruce por temporada, local y visita; nunca por fecha.
- Tarjetas = amarilla + segunda amarilla + roja. Los goles salen del marcador, no de los eventos.
- «Propio» = lo que hace el equipo; «rival» = lo que hace su rival en ese partido.
- Los porcentajes no se redondean aquí. Sin datos, los indicadores devuelven ``None``.
"""
from __future__ import annotations

import pandas as pd

import estadisticas as est

CLAVE = ["temporada", "local", "visita"]
TIPOS_TARJETA = ("amarilla", "segunda_amarilla", "roja")
LINEA_CORNERS_PROPIO = 4.5
LINEA_TARJETAS_PROPIO = 1.5
MUESTRA_MINIMA_ARBITRO = 8
CONDICIONES = ("local", "visita")


def _tarjetas_por_equipo(eventos: pd.DataFrame) -> pd.Series:
    """Tarjetas por (temporada, local, visita, equipo)."""
    if eventos is None or len(eventos) == 0:
        return pd.Series(dtype="int64")
    t = eventos[eventos["tipo"].isin(TIPOS_TARJETA)]
    return t.groupby(CLAVE + ["equipo"]).size()


def preparar_equipos(stats: pd.DataFrame, eventos: pd.DataFrame, partidos: pd.DataFrame,
                     calendario: pd.DataFrame | None = None) -> pd.DataFrame:
    """Una fila por equipo y partido jugado, con las columnas propias y del rival."""
    jugados = est.preparar(partidos, calendario)
    base = jugados[CLAVE + ["fecha", "goles_local", "goles_visita", "jornada"]].drop_duplicates(CLAVE)
    if calendario is not None and "arbitro" in calendario.columns and len(calendario):
        arb = calendario[CLAVE + ["arbitro"]].drop_duplicates(CLAVE)
        base = base.merge(arb, on=CLAVE, how="left")
    else:
        base["arbitro"] = None
    nums = ["posesion", "faltas", "corners", "tiros", "tiros_al_arco"]
    s = stats[CLAVE + ["equipo"] + nums].copy()
    for c in nums:
        s[c] = pd.to_numeric(s[c], errors="coerce")
    df = s.merge(base, on=CLAVE, how="inner")
    es_local = df["equipo"] == df["local"]
    df["condicion"] = es_local.map({True: "local", False: "visita"})
    df["rival"] = df["visita"].where(es_local, df["local"])
    df["goles"] = df["goles_local"].where(es_local, df["goles_visita"])
    df["goles_rival"] = df["goles_visita"].where(es_local, df["goles_local"])
    rival = s.rename(columns={"equipo": "rival", "corners": "corners_rival", "faltas": "faltas_rival",
                              "tiros_al_arco": "tiros_al_arco_rival"})
    rival = rival[CLAVE + ["rival", "corners_rival", "faltas_rival", "tiros_al_arco_rival"]]
    df = df.merge(rival, on=CLAVE + ["rival"], how="left")
    df["faltas_recibidas"] = df["faltas_rival"]
    tarj = _tarjetas_por_equipo(eventos)
    clave_propia = pd.MultiIndex.from_frame(df[CLAVE + ["equipo"]])
    clave_rival = pd.MultiIndex.from_frame(df[CLAVE + ["rival"]])
    df["tarjetas"] = tarj.reindex(clave_propia).fillna(0).astype("int64").to_numpy()
    df["tarjetas_rival"] = tarj.reindex(clave_rival).fillna(0).astype("int64").to_numpy()
    df["jornada"] = df["jornada"].astype("Int64")
    df["goles"] = df["goles"].astype("int64")
    df["goles_rival"] = df["goles_rival"].astype("int64")
    columnas = ["temporada", "fecha", "local", "visita", "equipo", "rival", "condicion", "jornada",
                "arbitro", "corners", "corners_rival", "tiros", "tiros_al_arco", "tiros_al_arco_rival",
                "faltas", "faltas_recibidas", "posesion", "tarjetas", "tarjetas_rival", "goles",
                "goles_rival"]
    return df[columnas].sort_values(["fecha", "local", "equipo"], kind="stable").reset_index(drop=True)


def filtrar_equipos(df: pd.DataFrame, temporada: int, jornada_desde: int | None = None,
                    jornada_hasta: int | None = None, condicion: str | None = None) -> pd.DataFrame:
    """Filas de una temporada, con límites de jornada inclusivos y condición local/visita."""
    if condicion is not None and str(condicion).lower() not in CONDICIONES + ("todos",):
        raise ValueError(f"Condición desconocida: {condicion!r}; use una de {CONDICIONES} o 'todos'")
    sel = df[df["temporada"] == temporada]
    if jornada_desde is not None:
        sel = sel[sel["jornada"].notna() & (sel["jornada"] >= jornada_desde)]
    if jornada_hasta is not None:
        sel = sel[sel["jornada"].notna() & (sel["jornada"] <= jornada_hasta)]
    if condicion is not None and str(condicion).lower() in CONDICIONES:
        sel = sel[sel["condicion"] == str(condicion).lower()]
    return sel


def partidos_unicos(df: pd.DataFrame) -> pd.DataFrame:
    """Una fila por partido, con ``corners_total`` y ``tarjetas_total`` (propio + rival)."""
    u = df.drop_duplicates(CLAVE).copy()
    u["corners_total"] = u["corners"] + u["corners_rival"]
    u["tarjetas_total"] = u["tarjetas"] + u["tarjetas_rival"]
    return u.reset_index(drop=True)


def _pct(serie_bool: pd.Series) -> float | None:
    return None if len(serie_bool) == 0 else float(serie_bool.mean() * 100)


def _media(serie: pd.Series) -> float | None:
    return None if len(serie) == 0 or serie.notna().sum() == 0 else float(serie.mean())


def _cociente(num: float, den: float) -> float | None:
    return None if not den else float(num / den)


def kpis_liga(df: pd.DataFrame, linea_corners: float, linea_tarjetas: float) -> dict:
    """Indicadores de liga: córners y tarjetas por partido, % sobre las líneas y goles por tiro al arco."""
    u = partidos_unicos(df)
    return {
        "corners_pp": _media(u["corners_total"]),
        "pct_corners": _pct(u["corners_total"] > linea_corners),
        "tarjetas_pp": _media(u["tarjetas_total"]),
        "pct_tarjetas": _pct(u["tarjetas_total"] > linea_tarjetas),
        "goles_por_tiro_arco": _cociente(df["goles"].sum(), df["tiros_al_arco"].sum()) if len(df) else None,
    }


def tablero(df: pd.DataFrame, linea_corners: float, linea_tarjetas: float) -> pd.DataFrame:
    """Una fila por equipo, ordenada por córners a favor por partido (desc) y equipo (asc)."""
    columnas = ["equipo", "pj", "corners_favor_pp", "corners_contra_pp", "pct_corners_partido",
                "pct_corners_propio", "tarjetas_pp", "tarjetas_rival_pp", "pct_tarjetas_partido",
                "pct_tarjetas_propio", "arco_favor_pp", "arco_contra_pp", "goles_por_tiro_arco",
                "faltas_pp", "faltas_recibidas_pp"]
    filas = []
    for equipo, g in df.groupby("equipo", sort=True):
        filas.append({
            "equipo": equipo,
            "pj": len(g),
            "corners_favor_pp": _media(g["corners"]),
            "corners_contra_pp": _media(g["corners_rival"]),
            "pct_corners_partido": _pct((g["corners"] + g["corners_rival"]) > linea_corners),
            "pct_corners_propio": _pct(g["corners"] > LINEA_CORNERS_PROPIO),
            "tarjetas_pp": _media(g["tarjetas"]),
            "tarjetas_rival_pp": _media(g["tarjetas_rival"]),
            "pct_tarjetas_partido": _pct((g["tarjetas"] + g["tarjetas_rival"]) > linea_tarjetas),
            "pct_tarjetas_propio": _pct(g["tarjetas"] > LINEA_TARJETAS_PROPIO),
            "arco_favor_pp": _media(g["tiros_al_arco"]),
            "arco_contra_pp": _media(g["tiros_al_arco_rival"]),
            "goles_por_tiro_arco": _cociente(g["goles"].sum(), g["tiros_al_arco"].sum()),
            "faltas_pp": _media(g["faltas"]),
            "faltas_recibidas_pp": _media(g["faltas_recibidas"]),
        })
    out = pd.DataFrame(filas, columns=columnas)
    return out.sort_values(["corners_favor_pp", "equipo"], ascending=[False, True],
                           kind="stable").reset_index(drop=True)


def ordenar_tablero(tab: pd.DataFrame, clave: str, ascendente: bool = False) -> pd.DataFrame:
    """Tablero ordenado por una columna (los vacíos al final; empates por equipo ascendente)."""
    if clave not in tab.columns:
        raise ValueError(f"Columna desconocida: {clave!r}")
    return tab.sort_values([clave, "equipo"], ascending=[ascendente, True], na_position="last",
                           kind="stable").reset_index(drop=True)


def promedio_equipos(tab: pd.DataFrame) -> pd.Series:
    """Media simple de cada columna numérica del tablero (promedio de los equipos)."""
    return tab.drop(columns=["equipo"]).astype(float).mean()


def marcas_extremos(serie: pd.Series, n: int = 3) -> pd.Series:
    """«▲» en los ``n`` valores más altos y «▼» en los ``n`` más bajos; vacío en el resto.

    Los empates con el límite comparten marca y, si un valor es alto y bajo a la vez, gana «▲».
    """
    v = serie.astype(float)
    mas_altos = v.apply(lambda x: (v > x).sum() < n if x == x else False)
    mas_bajos = v.apply(lambda x: (v < x).sum() < n if x == x else False)
    out = pd.Series("", index=serie.index, dtype=object)
    out[mas_bajos] = "▼"
    out[mas_altos] = "▲"
    return out


def arbitros(df: pd.DataFrame, linea_tarjetas: float,
             minimo_muestra: int = MUESTRA_MINIMA_ARBITRO) -> pd.DataFrame:
    """Ranking de árbitros por tarjetas por partido (partidos únicos; sin árbitro queda fuera)."""
    u = partidos_unicos(df)
    u = u[u["arbitro"].notna() & (u["arbitro"].astype(str).str.strip() != "")]
    filas = []
    for arbitro, g in u.groupby("arbitro", sort=True):
        filas.append({
            "arbitro": arbitro,
            "partidos": len(g),
            "tarjetas_pp": float(g["tarjetas_total"].mean()),
            "pct_sobre_linea": _pct(g["tarjetas_total"] > linea_tarjetas),
            "muestra_baja": bool(len(g) < minimo_muestra),
        })
    out = pd.DataFrame(filas, columns=["arbitro", "partidos", "tarjetas_pp", "pct_sobre_linea",
                                       "muestra_baja"])
    return out.sort_values(["tarjetas_pp", "partidos", "arbitro"], ascending=[False, False, True],
                           kind="stable").reset_index(drop=True)


def eventos_de(eventos: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
    """Eventos de los partidos (temporada, local, visita) presentes en ``df``."""
    if len(eventos) == 0 or len(df) == 0:
        return eventos.iloc[0:0]
    claves = df[CLAVE].drop_duplicates()
    return eventos.merge(claves, on=CLAVE, how="inner")


def minutos_tarjetas(eventos: pd.DataFrame) -> pd.Series:
    """% de las tarjetas en cada tramo de ``estadisticas.TRAMOS``; ``NaN`` en todos si no hay tarjetas."""
    t = eventos[eventos["tipo"].isin(TIPOS_TARJETA)]
    cuenta = dict.fromkeys(est.TRAMOS, 0)
    for minuto, extra in zip(t["minuto"], pd.to_numeric(t["minuto_extra"], errors="coerce").fillna(0)):
        try:
            cuenta[est.tramo(int(minuto), int(extra))] += 1
        except (ValueError, TypeError):
            continue  # minuto fuera de rango: no se asigna a ningún tramo
    serie = pd.Series(cuenta, dtype=float)
    total = serie.sum()
    if total == 0:
        return pd.Series([float("nan")] * len(serie), index=serie.index, dtype=float)
    return serie / total * 100
