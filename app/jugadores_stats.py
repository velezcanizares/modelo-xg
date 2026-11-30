"""Cálculos de la página Jugadores (E11): goleadores, asistidores y tarjetas por jugador.

Módulo puro: solo pandas, sin Streamlit ni red. Ninguna función modifica sus argumentos.

Definiciones:
- Goles, asistencias, penales, tiros y minutos salen de ``jugadores_partido`` (planillas de FBref),
  con los nombres de equipo homologados con el catálogo (``equipos.py``).
  Los partidos adjudicados en mesa (ADJ) y los que no cruzan con ``partidos`` se excluyen
  (cruce por temporada, local y visita, nunca por fecha).
- Un jugador se identifica por nombre y equipo: si cambió de club en la temporada, aparece una vez por club.
- PJ = partidos con al menos 1 minuto jugado. Goles por 90 = goles ÷ minutos × 90 (``None`` sin minutos).
- Tarjetas salen de ``eventos_partido`` (amarilla, segunda amarilla y roja, como en la página Equipos),
  porque esa tabla trae el minuto. El tramo es el de ``estadisticas.tramo``.
- Los rankings incluyen los empates en el último puesto (un top 10 puede tener más de 10 filas).
"""
from __future__ import annotations

import pandas as pd

import equipos_stats as eqs
import estadisticas as est

CLAVE = ["temporada", "local", "visita"]
NUMEROS = ["minutes", "goals", "assists", "pens_made", "pens_att", "shots", "shots_on_target",
           "cards_yellow", "cards_red"]
COLUMNAS_RANKING = ["jugador", "equipo", "pj", "minutos", "goles", "asistencias", "goles_asist",
                    "penales", "tiros", "tiros_al_arco", "goles_90"]
COLUMNAS_TARJETAS = ["jugador", "equipo", "amarillas", "segundas_amarillas", "rojas", "total",
                     *est.TRAMOS, "tramo_frecuente"]


def _canonico(nombres: pd.Series, equivalencias: dict) -> pd.Series:
    """Nombre canónico de cada equipo según el catálogo; si no está, queda el original."""
    import equipos  # noqa: PLC0415 - módulo de la raíz del repo
    unicos = {n: (equipos.normalizar(n, equivalencias) or n) for n in nombres.dropna().unique()}
    return nombres.map(unicos)


def preparar_jugadores(jugadores: pd.DataFrame, partidos: pd.DataFrame,
                       calendario: pd.DataFrame | None = None,
                       equivalencias: dict | None = None) -> pd.DataFrame:
    """Filas de ``jugadores_partido`` de partidos jugados, con números y la columna ``jornada``.

    Con ``equivalencias`` (catálogo ``{nombre_fuente: canónico}``) homologa ``local``, ``visita`` y
    ``equipo`` antes de cruzar: las planillas de FBref usan nombres largos («Universidad Católica»).
    ``attrs["sin_cruce"]`` = filas que no cruzaron con un partido jugado (ADJ o nombre desconocido).
    """
    if len(jugadores) == 0:
        return pd.DataFrame(columns=["temporada", "fecha", "local", "visita", "equipo", "condicion",
                             "titular", "jugador", "jornada", *NUMEROS])
    j = jugadores.copy()
    j["temporada"] = pd.to_numeric(j["temporada"], errors="coerce")
    j = j.dropna(subset=["temporada", "jugador"])
    j["temporada"] = j["temporada"].astype("int64")
    for c in NUMEROS:
        j[c] = pd.to_numeric(j[c], errors="coerce").fillna(0) if c in j else 0
    if equivalencias:
        for c in ("local", "visita", "equipo"):
            j[c] = _canonico(j[c], equivalencias)
    j["titular"] = pd.to_numeric(j["titular"], errors="coerce").fillna(0).astype("int64") \
        if "titular" in j else 0
    if "condicion" not in j:
        j["condicion"] = j["equipo"].eq(j["local"]).map({True: "local", False: "visita"})
    jugados = est.preparar(partidos, calendario)[CLAVE + ["fecha", "jornada"]].drop_duplicates(CLAVE)
    total = len(j)
    j = j.drop(columns=["fecha"], errors="ignore").merge(jugados, on=CLAVE, how="inner")
    j["jornada"] = j["jornada"].astype("Int64")
    j = j.reset_index(drop=True)
    j.attrs["sin_cruce"] = total - len(j)
    return j


def ranking(sel: pd.DataFrame, equipos: list[str] | None = None) -> pd.DataFrame:
    """Una fila por jugador y equipo con sus totales (columnas ``COLUMNAS_RANKING``)."""
    if equipos is not None:
        sel = sel[sel["equipo"].isin(equipos)]
    if len(sel) == 0:
        return pd.DataFrame(columns=COLUMNAS_RANKING)
    s = sel.assign(jugo=(sel["minutes"] > 0).astype(int))
    r = s.groupby(["jugador", "equipo"], as_index=False).agg(
        pj=("jugo", "sum"), minutos=("minutes", "sum"), goles=("goals", "sum"),
        asistencias=("assists", "sum"), penales=("pens_made", "sum"), tiros=("shots", "sum"),
        tiros_al_arco=("shots_on_target", "sum"))
    for c in ("pj", "minutos", "goles", "asistencias", "penales", "tiros", "tiros_al_arco"):
        r[c] = r[c].astype("int64")
    r["goles_asist"] = r["goles"] + r["asistencias"]
    r["goles_90"] = [g / m * 90 if m > 0 else None for g, m in zip(r["goles"], r["minutos"])]
    r = r.sort_values(["goles", "asistencias", "minutos", "jugador"], ascending=[False, False, True, True],
                      kind="stable")
    return r[COLUMNAS_RANKING].reset_index(drop=True)


def top(df: pd.DataFrame, columna: str, n: int = 10) -> pd.DataFrame:
    """Las ``n`` filas con más ``columna`` (solo valores > 0), con los empates del último puesto."""
    d = df[df[columna] > 0]
    if len(d) == 0:
        return d.reset_index(drop=True)
    orden = [columna] + [c for c in ("goles", "asistencias", "total", "rojas") if c in d and c != columna]
    d = d.sort_values(orden + ["jugador"], ascending=[False] * len(orden) + [True], kind="stable")
    if len(d) <= n:
        return d.reset_index(drop=True)
    corte = d[columna].iloc[n - 1]
    return d[d[columna] >= corte].reset_index(drop=True)


def _tramo_o_none(minuto, extra) -> str | None:
    try:
        return est.tramo(int(minuto), int(extra))
    except (ValueError, TypeError):
        return None


def tarjetas(eventos: pd.DataFrame, equipos: list[str] | None = None) -> pd.DataFrame:
    """Tarjetas por jugador y equipo, con conteo por tramo y el tramo más frecuente."""
    t = eventos[eventos["tipo"].isin(eqs.TIPOS_TARJETA) & eventos["jugador"].notna()]
    if equipos is not None:
        t = t[t["equipo"].isin(equipos)]
    if len(t) == 0:
        return pd.DataFrame(columns=COLUMNAS_TARJETAS)
    extra = pd.to_numeric(t["minuto_extra"], errors="coerce").fillna(0)
    t = t.assign(tramo=[_tramo_o_none(m, e) for m, e in zip(t["minuto"], extra)])
    r = t.groupby(["jugador", "equipo"]).agg(
        amarillas=("tipo", lambda s: int((s == "amarilla").sum())),
        segundas_amarillas=("tipo", lambda s: int((s == "segunda_amarilla").sum())),
        rojas=("tipo", lambda s: int((s == "roja").sum())),
        total=("tipo", "size"))
    por_tramo = (t.dropna(subset=["tramo"]).groupby(["jugador", "equipo", "tramo"]).size()
                 .unstack("tramo").reindex(columns=est.TRAMOS).fillna(0).astype("int64"))
    r = r.join(por_tramo, how="left")
    r[est.TRAMOS] = r[est.TRAMOS].fillna(0).astype("int64")
    r["tramo_frecuente"] = [None if fila.sum() == 0 else fila.idxmax() for _, fila in r[est.TRAMOS].iterrows()]
    r = r.reset_index().sort_values(["total", "rojas", "jugador"], ascending=[False, False, True], kind="stable")
    return r[COLUMNAS_TARJETAS].reset_index(drop=True)


def minutos_tarjetas_jugador(eventos: pd.DataFrame, jugador: str, equipo: str) -> pd.Series:
    """% de las tarjetas del jugador por tramo (como ``equipos_stats.minutos_tarjetas``)."""
    e = eventos[(eventos["jugador"] == jugador) & (eventos["equipo"] == equipo)]
    return eqs.minutos_tarjetas(e)


# ---------------------------------------------------------------- S25: página Jugadores completa
METRICAS = {"goles": "goals", "asistencias": "assists", "tiros": "shots", "tiros_al_arco": "shots_on_target"}
CONDICIONES = ("todos", "local", "visita")
MODOS = ("totales", "por90")
COLUMNAS_VALOR = ["jugador", "equipo", "pj", "minutos", "valor", "goles", "asistencias", "tiros_al_arco"]


def filtrar_condicion(df: pd.DataFrame, condicion: str) -> pd.DataFrame:
    """Filas de jugadores de partidos de local o de visita (según ``condicion`` de la planilla)."""
    if condicion not in CONDICIONES:
        raise ValueError(f"Condición desconocida: {condicion!r}; use una de {CONDICIONES}")
    return df if condicion == "todos" else df[df["condicion"] == condicion]


def ranking_metrica(df: pd.DataFrame, metrica: str, modo: str = "totales", minutos_minimos: int = 0,
                    equipos: list[str] | None = None) -> pd.DataFrame:
    """Ranking por jugador y equipo de ``metrica``, en totales o por 90' (``valor``).

    Por 90' = valor ÷ minutos × 90, solo con minutos > 0. ``minutos_minimos`` filtra por el total de
    minutos del jugador en la selección. Orden: valor desc y jugador asc.
    """
    if metrica not in (*METRICAS, "goles_asist"):
        raise ValueError(f"Métrica desconocida: {metrica!r}")
    if modo not in MODOS:
        raise ValueError(f"Modo desconocido: {modo!r}; use uno de {MODOS}")
    r = ranking(df, equipos)
    if len(r) == 0:
        return pd.DataFrame(columns=COLUMNAS_VALOR)
    r = r[r["minutos"] >= minutos_minimos].copy()
    col = "goles_asist" if metrica == "goles_asist" else metrica
    if modo == "por90":
        r = r[r["minutos"] > 0]
        r["valor"] = r[col] / r["minutos"] * 90
    else:
        r["valor"] = r[col].astype(float)
    r = r.sort_values(["valor", "jugador"], ascending=[False, True], kind="stable")
    return r[COLUMNAS_VALOR].reset_index(drop=True)


def _partidos_con_tarjeta(sel: pd.DataFrame, eventos: pd.DataFrame) -> pd.DataFrame:
    """Por jugador, equipo y partido de ``sel``: tarjetas (amarilla, segunda amarilla, roja) y amarillas."""
    base = sel[CLAVE + ["jugador", "equipo"]].drop_duplicates()
    if eventos is None or len(eventos) == 0:
        return base.assign(tarjetas=0, amarillas=0)
    t = eventos[eventos["tipo"].isin(eqs.TIPOS_TARJETA) & eventos["jugador"].notna()].copy()
    t["_am"] = (t["tipo"] == "amarilla").astype(int)
    g = t.groupby(CLAVE + ["jugador", "equipo"], as_index=False).agg(tarjetas=("tipo", "size"),
                                                                     amarillas=("_am", "sum"))
    out = base.merge(g, on=CLAVE + ["jugador", "equipo"], how="left")
    out[["tarjetas", "amarillas"]] = out[["tarjetas", "amarillas"]].fillna(0).astype("int64")
    return out


def tarjetas_jugadores(sel: pd.DataFrame, eventos: pd.DataFrame, equipos: list[str] | None = None) -> pd.DataFrame:
    """Por jugador y equipo: amarillas, amarillas por 90', partidos con tarjeta y % sobre PJ."""
    columnas = ["jugador", "equipo", "pj", "minutos", "amarillas", "amarillas_90", "partidos_con_tarjeta",
                "pct_con_tarjeta"]
    if equipos is not None:
        sel = sel[sel["equipo"].isin(equipos)]
    if len(sel) == 0:
        return pd.DataFrame(columns=columnas)
    base = ranking(sel)[["jugador", "equipo", "pj", "minutos"]]
    pt = _partidos_con_tarjeta(sel, eventos)
    # solo los partidos con minutos cuentan para el % (los suplentes sin entrar no pueden ver tarjeta)
    agg = pt.groupby(["jugador", "equipo"], as_index=False).agg(
        amarillas=("amarillas", "sum"), partidos_con_tarjeta=("tarjetas", lambda s: int((s > 0).sum())))
    r = base.merge(agg, on=["jugador", "equipo"], how="left")
    r[["amarillas", "partidos_con_tarjeta"]] = r[["amarillas", "partidos_con_tarjeta"]].fillna(0).astype("int64")
    r["amarillas_90"] = [a / m * 90 if m > 0 else float("nan") for a, m in zip(r["amarillas"], r["minutos"])]
    r["pct_con_tarjeta"] = [c / p * 100 if p > 0 else float("nan")
                            for c, p in zip(r["partidos_con_tarjeta"], r["pj"])]
    r = r.sort_values(["amarillas", "jugador"], ascending=[False, True], kind="stable")
    return r[columnas].reset_index(drop=True)


def ficha_jugador(sel: pd.DataFrame, eventos: pd.DataFrame, jugador: str, equipo: str):
    """Tabla partido a partido (con minutos > 0, por fecha) y resumen de un jugador."""
    columnas = ["fecha", "rival", "condicion", "minutos", "titular", "goles", "asistencias", "tiros",
                "tiros_al_arco", "tarjetas"]
    m = sel[(sel["jugador"] == jugador) & (sel["equipo"] == equipo) & (sel["minutes"] > 0)]
    m = m.sort_values("fecha", kind="stable")
    pt = _partidos_con_tarjeta(m, eventos).set_index(CLAVE + ["jugador", "equipo"])["tarjetas"] \
        if len(m) else None
    filas = []
    for _, f in m.iterrows():
        filas.append({
            "fecha": f["fecha"], "rival": f["visita"] if f["equipo"] == f["local"] else f["local"],
            "condicion": f["condicion"], "minutos": int(f["minutes"]), "titular": int(f["titular"]),
            "goles": int(f["goals"]), "asistencias": int(f["assists"]), "tiros": int(f["shots"]),
            "tiros_al_arco": int(f["shots_on_target"]),
            "tarjetas": int(pt.loc[(f["temporada"], f["local"], f["visita"], jugador, equipo)]),
        })
    tabla = pd.DataFrame(filas, columns=columnas)
    pj, minutos = len(tabla), int(tabla["minutos"].sum())
    resumen = {
        "pj": pj, "titularidades": int(tabla["titular"].sum()), "minutos": minutos,
        "goles_90": float(tabla["goles"].sum() / minutos * 90) if minutos > 0 else None,
        "pct_con_tarjeta": float((tabla["tarjetas"] > 0).mean() * 100) if pj else None,
    }
    return tabla, resumen


def dependencia_goleadora(sel: pd.DataFrame, equipo: str):
    """% de los goles del equipo que hace cada jugador (sin goles en contra) y el total del equipo."""
    e = sel[sel["equipo"] == equipo]
    g = e.groupby("jugador", as_index=False)["goals"].sum().rename(columns={"goals": "goles"})
    g = g[g["goles"] > 0]
    total = int(g["goles"].sum())
    g["goles"] = g["goles"].astype("int64")
    g["pct_goles"] = g["goles"] / total * 100 if total else pd.Series(dtype=float)
    g = g.sort_values(["goles", "jugador"], ascending=[False, True], kind="stable")
    return g[["jugador", "goles", "pct_goles"]].reset_index(drop=True), total


def equipos_disponibles(partidos: pd.DataFrame, temporada: int) -> list[str]:
    """Equipos con partidos válidos (sin ADJ) de la temporada, ordenados."""
    p = partidos[(partidos["temporada"] == temporada) & (partidos["fin_partido"] != "ADJ")]
    return sorted(set(p["local"]) | set(p["visita"]))
