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


# ---------------------------------------------------------------- E2c (S14, S17)

TRAMOS = ["0-15", "16-30", "31-45+", "46-60", "61-75", "76-90+"]
_TIPOS_GOL = ("gol", "penal", "gol_en_contra")
_COLUMNAS_FORMA = ["fecha", "rival", "condicion", "goles_favor", "goles_contra",
                   "marcador", "resultado", "sobre_linea", "ambos_marcan"]


def tramo(minuto: int, minuto_extra: int = 0) -> str:
    """Tramo de 15 minutos de un gol. El descuento (``minuto_extra``) va al tramo con «+»."""
    m = int(minuto)
    if m < 1 or (m > 90 and not minuto_extra):
        raise ValueError(f"Minuto fuera de rango (1-90): {minuto!r}")
    if m <= 15:
        return TRAMOS[0]
    if m <= 30:
        return TRAMOS[1]
    if m <= 45:
        return TRAMOS[2]
    if m <= 60:
        return TRAMOS[3]
    if m <= 75:
        return TRAMOS[4]
    return TRAMOS[5]


def goles_eventos(eventos: pd.DataFrame) -> pd.DataFrame:
    """Solo goles (``gol``, ``penal``, ``gol_en_contra``), con la columna ``tramo``."""
    out = eventos[eventos["tipo"].isin(_TIPOS_GOL)].copy()
    extra = pd.to_numeric(out["minuto_extra"], errors="coerce").fillna(0).astype(int)
    out["tramo"] = [tramo(m, e) for m, e in zip(out["minuto"], extra)]
    return out.reset_index(drop=True)


def mapa_minutos(eventos: pd.DataFrame, partidos: pd.DataFrame, equipo: str | None = None,
                 lado: str = "a_favor") -> pd.DataFrame:
    """Goles por tramo (filas, ``TRAMOS``) y jornada (columnas) de los ``partidos`` dados.

    Los eventos se cruzan con los partidos por temporada, local y visita. Sin ``equipo`` cuenta
    todos los goles de la liga; con ``equipo``, los suyos (``a_favor``) o los de sus rivales
    (``en_contra``) en sus partidos. Un gol en contra ya viene asignado al equipo que suma.
    Las columnas son todas las jornadas de ``partidos``, aunque el equipo no juegue en ellas.
    """
    if lado not in ("a_favor", "en_contra"):
        raise ValueError(f"lado debe ser 'a_favor' o 'en_contra', no {lado!r}")
    con = partidos[partidos["jornada"].notna()]
    jornadas = sorted(int(j) for j in con["jornada"].unique())
    mapa = pd.DataFrame(0, index=TRAMOS, columns=jornadas, dtype="int64")
    claves = ["temporada", "local", "visita"]
    goles = goles_eventos(eventos)
    if len(goles) == 0 or not jornadas:
        return mapa
    partidos_j = con[claves + ["jornada"]].drop_duplicates(claves)
    uni = goles.merge(partidos_j, on=claves, how="inner")
    if equipo is not None:
        juega = (uni["local"] == equipo) | (uni["visita"] == equipo)
        propio = uni["equipo"] == equipo
        uni = uni[juega & (propio if lado == "a_favor" else ~propio)]
    cuenta = uni.groupby(["tramo", uni["jornada"].astype("int64")]).size()
    for (t, j), n in cuenta.items():
        mapa.loc[t, j] = int(n)
    return mapa


def pct_por_tramo(mapa: pd.DataFrame) -> pd.Series:
    """% de los goles de cada tramo sobre el total del mapa; ``NaN`` en todos si no hay goles."""
    por_tramo = mapa.sum(axis=1).astype(float)
    total = por_tramo.sum()
    if total == 0:
        return pd.Series([float("nan")] * len(mapa), index=mapa.index, dtype=float)
    return por_tramo / total * 100


def forma_equipo(df: pd.DataFrame, equipo: str, n: int, linea: float) -> pd.DataFrame:
    """Últimos ``n`` partidos del equipo (más reciente primero) con resultado y mercados."""
    mios = df[(df["local"] == equipo) | (df["visita"] == equipo)].sort_values(
        "fecha", ascending=False, kind="stable").head(n)
    filas = []
    for _, p in mios.iterrows():
        es_local = p["local"] == equipo
        gf = int(p["goles_local"] if es_local else p["goles_visita"])
        gc = int(p["goles_visita"] if es_local else p["goles_local"])
        filas.append({
            "fecha": p["fecha"],
            "rival": p["visita"] if es_local else p["local"],
            "condicion": "Local" if es_local else "Visita",
            "goles_favor": gf, "goles_contra": gc,
            "marcador": f"{gf}-{gc}",
            "resultado": "G" if gf > gc else ("P" if gf < gc else "E"),
            "sobre_linea": bool(p["total_goles"] > linea),
            "ambos_marcan": bool(gf > 0 and gc > 0),
        })
    return pd.DataFrame(filas, columns=_COLUMNAS_FORMA)


def localia_por_equipo(df: pd.DataFrame) -> pd.DataFrame:
    """Goles a favor y en contra por partido de cada equipo, de local y de visita."""
    columnas = ["equipo", "pj_local", "gf_local_pp", "gc_local_pp",
                "pj_visita", "gf_visita_pp", "gc_visita_pp"]
    filas = []
    for e in sorted(set(df["local"]) | set(df["visita"])):
        loc, vis = df[df["local"] == e], df[df["visita"] == e]
        filas.append({
            "equipo": e,
            "pj_local": len(loc),
            "gf_local_pp": float(loc["goles_local"].mean()) if len(loc) else float("nan"),
            "gc_local_pp": float(loc["goles_visita"].mean()) if len(loc) else float("nan"),
            "pj_visita": len(vis),
            "gf_visita_pp": float(vis["goles_visita"].mean()) if len(vis) else float("nan"),
            "gc_visita_pp": float(vis["goles_local"].mean()) if len(vis) else float("nan"),
        })
    return pd.DataFrame(filas, columns=columnas)
