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
        return pd.DataFrame(columns=["temporada", "local", "visita", "equipo", "jugador", "jornada", *NUMEROS])
    j = jugadores.copy()
    j["temporada"] = pd.to_numeric(j["temporada"], errors="coerce")
    j = j.dropna(subset=["temporada", "jugador"])
    j["temporada"] = j["temporada"].astype("int64")
    for c in NUMEROS:
        j[c] = pd.to_numeric(j[c], errors="coerce").fillna(0) if c in j else 0
    if equivalencias:
        for c in ("local", "visita", "equipo"):
            j[c] = _canonico(j[c], equivalencias)
    jugados = est.preparar(partidos, calendario)[CLAVE + ["jornada"]].drop_duplicates(CLAVE)
    total = len(j)
    j = j.merge(jugados, on=CLAVE, how="inner")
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
