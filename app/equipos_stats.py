"""Cálculos de la página Equipos (E10, S21 de odd/tasks/app-estadisticas.md).

Módulo puro: solo pandas, sin Streamlit ni red. Ninguna función modifica sus argumentos.
Reutiliza ``estadisticas`` (``preparar``, ``tramo``, ``TRAMOS``).

Definiciones:
- Una fila por equipo y partido jugado (sin ADJ). Cruce por temporada, local y visita; nunca por fecha.
- Tarjetas = amarilla + segunda amarilla + roja. Los goles salen del marcador, no de los eventos.
- «Propio» = lo que hace el equipo; «rival» = lo que hace su rival en ese partido.
- ``centros``, ``intercepciones`` y ``fueras_de_juego`` sin dato (ESPN puede no entregarlos) quedan NaN (nunca 0)
  y cualquier promedio los salta (``_media``).
- Los porcentajes no se redondean aquí. Sin datos, los indicadores devuelven ``None``.
"""
from __future__ import annotations

import pandas as pd

import estadisticas as est

CLAVE = ["temporada", "local", "visita"]
SIN_DATO_ESPN = ("centros", "intercepciones", "fueras_de_juego")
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
    opcionales = [c for c in SIN_DATO_ESPN if c in stats.columns]
    s = stats[CLAVE + ["equipo"] + nums + opcionales].copy()
    for c in nums + opcionales:
        s[c] = pd.to_numeric(s[c], errors="coerce")
    df = s.merge(base, on=CLAVE, how="inner")
    es_local = df["equipo"] == df["local"]
    df["condicion"] = es_local.map({True: "local", False: "visita"})
    df["rival"] = df["visita"].where(es_local, df["local"])
    df["goles"] = df["goles_local"].where(es_local, df["goles_visita"])
    df["goles_rival"] = df["goles_visita"].where(es_local, df["goles_local"])
    rival = s.rename(columns={"equipo": "rival", "corners": "corners_rival", "faltas": "faltas_rival",
                              "tiros": "tiros_rival", "tiros_al_arco": "tiros_al_arco_rival"})
    rival = rival[CLAVE + ["rival", "corners_rival", "faltas_rival", "tiros_rival", "tiros_al_arco_rival"]]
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
                "arbitro", "corners", "corners_rival", "tiros", "tiros_rival", "tiros_al_arco",
                "tiros_al_arco_rival",
                "faltas", "faltas_recibidas", "posesion", "tarjetas", "tarjetas_rival", "goles",
                "goles_rival"] + opcionales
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
    """Una fila por partido, con ``corners_total``, ``tarjetas_total`` y ``goles_total`` (propio + rival)."""
    u = df.drop_duplicates(CLAVE).copy()
    u["corners_total"] = u["corners"] + u["corners_rival"]
    u["tarjetas_total"] = u["tarjetas"] + u["tarjetas_rival"]
    u["goles_total"] = u["goles"] + u["goles_rival"]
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


# ---------------------------------------------------------------- ficha de equipo (S23)
LINEAS_FICHA = [  # (sección, línea, columna propia/total, es del partido, texto)
    ("Córners · partido", [8.5, 9.5, 10.5], "corners_total", True),
    ("Córners · propios", [3.5, 4.5, 5.5], "corners", False),
    ("Tarjetas · partido", [3.5, 4.5, 5.5], "tarjetas_total", True),
    ("Tarjetas · propias", [1.5, 2.5], "tarjetas", False),
]


def _por_equipo(df: pd.DataFrame) -> pd.DataFrame:
    """Media por partido de cada equipo (índice = equipo) de las columnas de la ficha."""
    g = df.groupby("equipo")
    out = g[["corners", "tiros", "tiros_rival", "tiros_al_arco", "tiros_al_arco_rival", "faltas",
             "faltas_recibidas", "tarjetas", "posesion"]].mean()
    out["goles_por_tiro_arco"] = g["goles"].sum() / g["tiros_al_arco"].sum().replace(0, float("nan"))
    return out


def _validar_equipo(df: pd.DataFrame, equipo: str) -> None:
    if equipo not in set(df["equipo"]):
        raise ValueError(f"El equipo {equipo!r} no tiene partidos en la selección")


def _dif(valor, liga):
    dif = valor - liga
    return dif, (None if not liga else float(dif / liga * 100))


def ficha_kpis(df: pd.DataFrame, equipo: str) -> list[dict]:
    """Cuatro indicadores del equipo frente a la liga (media de equipos) y su puesto (de más a menos)."""
    _validar_equipo(df, equipo)
    pe = _por_equipo(df)
    filas = []
    for clave, col in (("corners_favor_pp", "corners"), ("tarjetas_pp", "tarjetas"),
                       ("arco_favor_pp", "tiros_al_arco"), ("faltas_pp", "faltas")):
        serie = pe[col]
        valor, liga = float(serie[equipo]), float(serie.mean())
        dif, dif_pct = _dif(valor, liga)
        filas.append({"clave": clave, "valor": valor, "liga": liga, "dif": float(dif),
                      "dif_pct": dif_pct, "puesto": int((serie > valor).sum() + 1),
                      "total": int(serie.notna().sum())})
    return filas


def _pct_lineas(df: pd.DataFrame, columna: str, partido: bool, linea: float, equipo: str | None):
    """% sobre la línea: del equipo, o de la liga (partidos únicos / media de equipos)."""
    if df is None or len(df) == 0:
        return None
    if partido:
        u = partidos_unicos(df)
        if equipo is not None:
            u = partidos_unicos(df[df["equipo"] == equipo])
        return _pct(u[columna] > linea)
    if equipo is not None:
        return _pct(df.loc[df["equipo"] == equipo, columna] > linea)
    return float(df.groupby("equipo")[columna].apply(lambda s: (s > linea).mean() * 100).mean())


def ficha_lineas(df: pd.DataFrame, equipo: str, historico_df: pd.DataFrame | None = None) -> pd.DataFrame:
    """% de partidos sobre cada línea de córners y tarjetas: equipo, liga e histórico de la liga."""
    _validar_equipo(df, equipo)
    filas = []
    for seccion, lineas, col, partido in LINEAS_FICHA:
        for linea in lineas:
            txt = est.fmt_num(linea, 1)
            filas.append({
                "seccion": seccion, "linea_txt": txt, "clave": f"{col}_{txt}",
                "equipo_pct": _pct_lineas(df, col, partido, linea, equipo),
                "liga_pct": _pct_lineas(df, col, partido, linea, None),
                "historico_pct": _pct_lineas(historico_df, col, partido, linea, None),
            })
    out = pd.DataFrame(filas, columns=["seccion", "linea_txt", "clave", "equipo_pct", "liga_pct",
                                       "historico_pct"])
    for c in ("equipo_pct", "liga_pct", "historico_pct"):
        out[c] = out[c].astype(float)
    return out


def ficha_valores(df: pd.DataFrame, equipo: str, historico_df: pd.DataFrame | None = None) -> pd.DataFrame:
    """Tiros, eficacia y faltas por partido: equipo, liga (media de equipos) e histórico."""
    _validar_equipo(df, equipo)
    pe = _por_equipo(df)
    ph = _por_equipo(historico_df) if historico_df is not None and len(historico_df) else None
    defs = [("Tiros y eficacia", "tiros_pp", "Tiros a favor", "tiros"),
            ("Tiros y eficacia", "tiros_contra_pp", "Tiros en contra", "tiros_rival"),
            ("Tiros y eficacia", "arco_favor_pp", "Al arco a favor", "tiros_al_arco"),
            ("Tiros y eficacia", "arco_contra_pp", "Al arco en contra", "tiros_al_arco_rival"),
            ("Tiros y eficacia", "goles_por_tiro_arco", "Goles por tiro al arco", "goles_por_tiro_arco"),
            ("Faltas", "faltas_pp", "Cometidas", "faltas"),
            ("Faltas", "faltas_recibidas_pp", "Recibidas", "faltas_recibidas")]
    filas = [{"seccion": sec, "clave": clave, "etiqueta": et, "equipo": float(pe.loc[equipo, col]),
              "liga": float(pe[col].mean()),
              "historico": float(ph[col].mean()) if ph is not None else float("nan")}
             for sec, clave, et, col in defs]
    return pd.DataFrame(filas, columns=["seccion", "clave", "etiqueta", "equipo", "liga", "historico"])


# ---------------------------------------------------------------- ficha: goles y forma (S26)
GOLES_FICHA = [  # (sección, clave, etiqueta, valor por fila de equipo, es %)
    ("Goles %", "partido_1,5", "Partido >1,5", lambda g: (g["goles"] + g["goles_rival"]) > 1.5, True),
    ("Goles %", "partido_2,5", "Partido >2,5", lambda g: (g["goles"] + g["goles_rival"]) > 2.5, True),
    ("Goles %", "partido_3,5", "Partido >3,5", lambda g: (g["goles"] + g["goles_rival"]) > 3.5, True),
    ("Goles %", "ambos_marcan", "Ambos marcan", lambda g: (g["goles"] > 0) & (g["goles_rival"] > 0), True),
    ("Goles %", "valla_invicta", "Valla invicta", lambda g: g["goles_rival"] == 0, True),
    ("Goles %", "marca", "Marca (>0,5 propios)", lambda g: g["goles"] > 0.5, True),
    ("Goles %", "propios_1,5", "Propios >1,5", lambda g: g["goles"] > 1.5, True),
    ("Goles por partido", "goles_favor_pp", "Goles a favor", lambda g: g["goles"], False),
    ("Goles por partido", "goles_contra_pp", "Goles en contra", lambda g: g["goles_rival"], False),
]
COLUMNAS_FORMA = ["fecha", "rival", "condicion", "goles", "goles_rival", "marcador", "resultado",
                  "goles_total", "mas_2_5", "ambos_marcan", "corners_total", "tarjetas_total"]


def _goles_por_equipo(df: pd.DataFrame) -> pd.DataFrame:
    """Por equipo (índice), el % o la media por partido de cada indicador de ``GOLES_FICHA``."""
    cols = {}
    for _, clave, _, valor, es_pct in GOLES_FICHA:
        serie = valor(df).astype(float)
        cols[clave] = serie.groupby(df["equipo"]).mean() * (100 if es_pct else 1)
    return pd.DataFrame(cols)


def ficha_goles(df: pd.DataFrame, equipo: str, historico_df: pd.DataFrame | None = None) -> pd.DataFrame:
    """Goles del equipo (del marcador): % sobre 1,5/2,5/3,5 del partido, ambos marcan, valla invicta,
    marca, propios > 1,5 y goles a favor y en contra por partido, frente a la liga (media de equipos)
    y al histórico de la liga."""
    _validar_equipo(df, equipo)
    pe = _goles_por_equipo(df)
    ph = _goles_por_equipo(historico_df) if historico_df is not None and len(historico_df) else None
    filas = [{"seccion": sec, "clave": clave, "etiqueta": et, "equipo": float(pe.loc[equipo, clave]),
              "liga": float(pe[clave].mean()),
              "historico": float(ph[clave].mean()) if ph is not None else float("nan")}
             for sec, clave, et, _, _ in GOLES_FICHA]
    return pd.DataFrame(filas, columns=["seccion", "clave", "etiqueta", "equipo", "liga", "historico"])


def forma_reciente(df: pd.DataFrame, equipo: str, n: int) -> pd.DataFrame:
    """Últimos ``n`` partidos del equipo en la selección, del más reciente al más antiguo (si hay menos,
    los que haya). Córners y tarjetas del partido quedan vacíos (NaN) si falta el dato de un lado."""
    if int(n) < 1:
        raise ValueError(f"La ventana debe ser de al menos 1 partido, no {n!r}")
    _validar_equipo(df, equipo)
    mios = df[df["equipo"] == equipo].sort_values("fecha", ascending=False, kind="stable").head(int(n))
    gf, gc = mios["goles"].astype("int64"), mios["goles_rival"].astype("int64")
    out = pd.DataFrame({
        "fecha": mios["fecha"],
        "rival": mios["rival"],
        "condicion": mios["condicion"].map({"local": "L", "visita": "V"}),
        "goles": gf,
        "goles_rival": gc,
        "marcador": gf.astype(str) + "-" + gc.astype(str),
        "resultado": ["G" if a > b else ("P" if a < b else "E") for a, b in zip(gf, gc)],
        "goles_total": gf + gc,
        "mas_2_5": (gf + gc) > 2.5,
        "ambos_marcan": (gf > 0) & (gc > 0),
        "corners_total": mios["corners"].astype(float) + mios["corners_rival"].astype(float),
        "tarjetas_total": mios["tarjetas"].astype(float) + mios["tarjetas_rival"].astype(float),
    }, columns=COLUMNAS_FORMA)
    return out.reset_index(drop=True)


def frase_forma(forma: pd.DataFrame) -> str:
    """«En los últimos <k>: <G>G <E>E <P>P · más de 2,5 en <x> · ambos marcan en <y>»."""
    r = forma["resultado"]
    return (f"En los últimos {len(forma)}: {int((r == 'G').sum())}G {int((r == 'E').sum())}E "
            f"{int((r == 'P').sum())}P · más de 2,5 en {int(forma['mas_2_5'].sum())} · ambos marcan en "
            f"{int(forma['ambos_marcan'].sum())}")


# ---------------------------------------------------------------- por mercado (S24)
MERCADOS = ("corners", "corners_propios", "tarjetas")


def por_jornada_liga(df: pd.DataFrame, columna: str) -> pd.DataFrame:
    """Promedio por partido de ``corners_total`` o ``tarjetas_total`` en cada jornada (sin jornada: fuera)."""
    if columna not in ("corners_total", "tarjetas_total"):
        raise ValueError(f"Columna desconocida: {columna!r}; use corners_total o tarjetas_total")
    u = partidos_unicos(df)
    u = u[u["jornada"].notna()]
    g = (u.groupby(u["jornada"].astype("int64"))[columna].agg(partidos="size", valor_pp="mean")
         .reset_index().sort_values("jornada"))
    g["valor_pp"] = g["valor_pp"].astype(float)
    return g[["jornada", "partidos", "valor_pp"]].reset_index(drop=True)


def ranking_mercado(df: pd.DataFrame, mercado: str, linea: float) -> pd.DataFrame:
    """Ranking por equipo: ``favor_pp`` (propio), ``contra_pp`` (del rival) y ``pct_linea``.

    ``corners``: % de partidos con córners totales > línea; ``corners_propios``: % con córners propios >
    línea; ``tarjetas``: % con tarjetas propias > línea. Orden: ``favor_pp`` desc y equipo asc.
    """
    if mercado not in MERCADOS:
        raise ValueError(f"Mercado desconocido: {mercado!r}; use uno de {MERCADOS}")
    propio, rival = ("tarjetas", "tarjetas_rival") if mercado == "tarjetas" else ("corners", "corners_rival")
    filas = []
    for equipo, g in df.groupby("equipo", sort=True):
        sobre = (g[propio] + g[rival]) > linea if mercado == "corners" else g[propio] > linea
        filas.append({"equipo": equipo, "pj": len(g), "favor_pp": _media(g[propio]),
                      "contra_pp": _media(g[rival]), "pct_linea": _pct(sobre)})
    out = pd.DataFrame(filas, columns=["equipo", "pj", "favor_pp", "contra_pp", "pct_linea"])
    return out.sort_values(["favor_pp", "equipo"], ascending=[False, True],
                           kind="stable").reset_index(drop=True)


def _columnas_eficacia(lado: str) -> tuple[str, str]:
    if lado not in ("a_favor", "en_contra"):
        raise ValueError(f"lado debe ser 'a_favor' o 'en_contra', no {lado!r}")
    return ("tiros_al_arco", "goles") if lado == "a_favor" else ("tiros_al_arco_rival", "goles_rival")


def eficacia(df: pd.DataFrame, lado: str = "a_favor") -> pd.DataFrame:
    """Por equipo: tiros al arco por partido y goles por tiro al arco (a favor o en contra)."""
    arco, goles = _columnas_eficacia(lado)
    filas = [{"equipo": e, "pj": len(g), "arco_pp": _media(g[arco]),
              "goles_por_tiro_arco": _cociente(g[goles].sum(), g[arco].sum())}
             for e, g in df.groupby("equipo", sort=True)]
    out = pd.DataFrame(filas, columns=["equipo", "pj", "arco_pp", "goles_por_tiro_arco"])
    return out.sort_values(["arco_pp", "equipo"], ascending=[False, True],
                           kind="stable").reset_index(drop=True)


def eficacia_liga(df: pd.DataFrame, lado: str = "a_favor") -> dict:
    """Promedio de la liga: tiros al arco por fila de equipo y goles totales ÷ tiros al arco totales."""
    arco, goles = _columnas_eficacia(lado)
    return {"arco_pp": _media(df[arco]) if len(df) else None,
            "goles_por_tiro_arco": _cociente(df[goles].sum(), df[arco].sum()) if len(df) else None}


def faltas_equipos(df: pd.DataFrame) -> pd.DataFrame:
    """Por equipo: faltas cometidas y recibidas y tarjetas propias por partido (cometidas desc)."""
    filas = [{"equipo": e, "pj": len(g), "cometidas_pp": _media(g["faltas"]),
              "recibidas_pp": _media(g["faltas_recibidas"]), "tarjetas_pp": _media(g["tarjetas"])}
             for e, g in df.groupby("equipo", sort=True)]
    out = pd.DataFrame(filas, columns=["equipo", "pj", "cometidas_pp", "recibidas_pp", "tarjetas_pp"])
    return out.sort_values(["cometidas_pp", "equipo"], ascending=[False, True],
                           kind="stable").reset_index(drop=True)


def correlacion_faltas_tarjetas(df: pd.DataFrame) -> float | None:
    """Pearson entre faltas cometidas y tarjetas propias por partido de los equipos (``None`` si hay
    menos de 3 equipos o una de las series no varía)."""
    f = faltas_equipos(df).dropna(subset=["cometidas_pp", "tarjetas_pp"])
    if len(f) < 3 or f["cometidas_pp"].nunique() < 2 or f["tarjetas_pp"].nunique() < 2:
        return None
    r = f["cometidas_pp"].corr(f["tarjetas_pp"])
    return None if r != r else float(r)
