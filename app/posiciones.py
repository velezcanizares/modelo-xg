"""Tabla de posiciones y «los N primeros» (E11).

Módulo puro: solo pandas, sin Streamlit ni red. Ninguna función modifica sus argumentos.

Definiciones:
- Victoria = 3 puntos, empate = 1, derrota = 0.
- A diferencia del resto de la app, los partidos adjudicados en mesa (``fin_partido == "ADJ"``)
  **sí cuentan**, con el marcador registrado, porque suman puntos en la tabla oficial.
- Orden: puntos, diferencia de gol, goles a favor y, al final, nombre (solo para que el orden sea estable).
  No se aplican descuentos de puntos por sanciones: la base no los tiene.
- Solo la fase regular: los partidos con ``fase`` de playoffs (Argentina) no suman (E12).
- Jornada: la del calendario (``wk``), igual que ``estadisticas``. Con ``hasta_jornada`` solo cuentan
  los partidos con jornada conocida menor o igual.
"""
from __future__ import annotations

import pandas as pd

import estadisticas as est

COLUMNAS = ["pos", "equipo", "pj", "g", "e", "p", "gf", "gc", "dg", "pts"]
TOP_POR_DEFECTO = 6


def _con_jornada(partidos: pd.DataFrame, calendario: pd.DataFrame | None) -> pd.DataFrame:
    df = partidos.copy().reset_index(drop=True)
    df["jornada"] = est._jornadas(df, calendario)  # noqa: SLF001 - misma regla de jornada que la app
    return df


def tabla(partidos: pd.DataFrame, calendario: pd.DataFrame | None, temporada: int,
          hasta_jornada: int | None = None) -> pd.DataFrame:
    """Tabla de posiciones de ``temporada`` (columnas ``COLUMNAS``), de la 1.ª a la última posición."""
    sel = partidos[partidos["temporada"] == temporada]
    if "fase" in sel:  # playoffs (Argentina) fuera de la tabla
        sel = sel[sel["fase"].fillna("regular") == "regular"]
    df = _con_jornada(sel, calendario)
    df = df.dropna(subset=["goles_local", "goles_visita"])
    if hasta_jornada is not None:
        df = df[df["jornada"].notna() & (df["jornada"] <= hasta_jornada)]
    if len(df) == 0:
        return pd.DataFrame(columns=COLUMNAS)
    gl, gv = df["goles_local"].astype(int), df["goles_visita"].astype(int)
    filas = pd.concat([
        pd.DataFrame({"equipo": df["local"], "gf": gl, "gc": gv}),
        pd.DataFrame({"equipo": df["visita"], "gf": gv, "gc": gl}),
    ], ignore_index=True)
    filas["g"] = (filas["gf"] > filas["gc"]).astype(int)
    filas["e"] = (filas["gf"] == filas["gc"]).astype(int)
    filas["p"] = (filas["gf"] < filas["gc"]).astype(int)
    t = filas.groupby("equipo", as_index=False).agg(
        pj=("gf", "size"), g=("g", "sum"), e=("e", "sum"), p=("p", "sum"), gf=("gf", "sum"), gc=("gc", "sum"))
    t["dg"] = t["gf"] - t["gc"]
    t["pts"] = 3 * t["g"] + t["e"]
    t = t.sort_values(["pts", "dg", "gf", "equipo"], ascending=[False, False, False, True], kind="stable")
    t.insert(0, "pos", range(1, len(t) + 1))
    return t[COLUMNAS].reset_index(drop=True)


def primeros(tab: pd.DataFrame, n: int = TOP_POR_DEFECTO) -> list[str]:
    """Los ``n`` primeros equipos de una tabla de ``tabla`` (menos, si la tabla tiene menos)."""
    return list(tab.sort_values("pos")["equipo"].head(n))
