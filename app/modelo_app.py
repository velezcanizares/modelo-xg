"""Funciones puras de las páginas del modelo (M6, S17): sin Streamlit ni Supabase.

Trabajan sobre las filas de ``pronosticos_ml`` (un partido = 24 mercados) y de ``validacion_ml``.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

VEREDICTO_CONFIABLE = "✓ confiable"
VEREDICTO_NO = "sin mejora probada"
MEJORA = "mejora significativa"
NOMBRE_OBJETIVO = {"goles": "goles", "tarjetas": "tarjetas", "corners": "córners"}
# Orden de presentación de los 24 mercados (S14).
MERCADOS = [
    "goles_mas_1.5", "goles_mas_2.5", "goles_mas_3.5", "ambos_marcan",
    "goles_local_mas_0.5", "goles_local_mas_1.5", "goles_visita_mas_0.5", "goles_visita_mas_1.5",
    "tarjetas_mas_3.5", "tarjetas_mas_4.5", "tarjetas_mas_5.5",
    "tarjetas_local_mas_1.5", "tarjetas_local_mas_2.5", "tarjetas_visita_mas_1.5", "tarjetas_visita_mas_2.5",
    "corners_mas_8.5", "corners_mas_9.5", "corners_mas_10.5",
    "corners_local_mas_3.5", "corners_local_mas_4.5", "corners_local_mas_5.5",
    "corners_visita_mas_3.5", "corners_visita_mas_4.5", "corners_visita_mas_5.5",
]


def _coma(x: str) -> str:
    return str(x).replace(".", ",")


def objetivo_de(slug: str) -> str:
    """'corners_local_mas_4.5' -> 'corners'; 'ambos_marcan' -> 'goles'."""
    return "goles" if slug == "ambos_marcan" else slug.split("_")[0]


def etiqueta_mercado(slug: str) -> str:
    """Nombre humano del mercado: 'goles_mas_2.5' -> 'Más de 2,5 goles'."""
    if slug == "ambos_marcan":
        return "Ambos marcan"
    partes = slug.split("_")
    obj = NOMBRE_OBJETIVO.get(partes[0], partes[0])
    linea = _coma(partes[-1])
    if len(partes) == 4 and partes[1] in ("local", "visita"):
        return f"{partes[1].capitalize()}: más de {linea} {obj}"
    return f"Más de {linea} {obj}"


def _veredictos(validacion: pd.DataFrame) -> dict[str, tuple]:
    if validacion is None or len(validacion) == 0:
        return {}
    return {r.mercado: (r.veredicto_liga, r.veredicto_liga_condicion)
            for r in validacion.itertuples()}


def es_confiable(veredicto_liga, veredicto_condicion) -> bool:
    """Confiable solo si mejora de forma significativa a ``liga`` y a ``liga_condicion``."""
    return veredicto_liga == MEJORA and veredicto_condicion == MEJORA


def tabla_mercados(pron_partido: pd.DataFrame, validacion: pd.DataFrame) -> pd.DataFrame:
    """Una fila por mercado: ``mercado`` (etiqueta), ``prob_pct``, ``cuota_justa`` (1/p con 2
    decimales; vacía si p = 0), ``confiable`` (bool) y ``veredicto``. No modifica los argumentos."""
    val = _veredictos(validacion)
    orden = {m: i for i, m in enumerate(MERCADOS)}
    filas = []
    for r in pron_partido.itertuples():
        p = float(r.prob)
        vl, vc = val.get(r.mercado, (None, None))
        ok = es_confiable(vl, vc)
        filas.append({"_orden": orden.get(r.mercado, len(orden)), "mercado": etiqueta_mercado(r.mercado),
                      "prob_pct": p * 100.0,
                      "cuota_justa": round(1.0 / p, 2) if p > 0 else None,
                      "confiable": ok, "veredicto": VEREDICTO_CONFIABLE if ok else VEREDICTO_NO})
    t = pd.DataFrame(filas, columns=["_orden", "mercado", "prob_pct", "cuota_justa", "confiable", "veredicto"])
    t = t.sort_values("_orden", kind="mergesort").drop(columns="_orden").reset_index(drop=True)
    t["cuota_justa"] = t["cuota_justa"].astype(float)
    return t


def solo_confiables(tabla: pd.DataFrame) -> pd.DataFrame:
    """Las filas confiables de ``tabla_mercados`` (copia)."""
    return tabla[tabla["confiable"].astype(bool)].reset_index(drop=True)


def partidos_disponibles(pron: pd.DataFrame) -> pd.DataFrame:
    """Una fila por partido (``fecha, jornada, local, visita, etiqueta``), por fecha."""
    cols = ["fecha", "jornada", "local", "visita", "etiqueta"]
    if len(pron) == 0:
        return pd.DataFrame(columns=cols)
    p = pron.drop_duplicates(["fecha", "local", "visita"])[["fecha", "jornada", "local", "visita"]].copy()
    p["fecha"] = pd.to_datetime(p["fecha"])
    p = p.sort_values(["fecha", "local"], kind="mergesort").reset_index(drop=True)
    p["etiqueta"] = [f"{f:%d-%m} · {l} vs {v}" for f, l, v in zip(p["fecha"], p["local"], p["visita"])]
    return p[cols]


def resumen_lambdas(pron_partido: pd.DataFrame) -> dict:
    """``{"goles": {"local", "visita"}, "tarjetas": {...}, "corners": {...}}`` con los λ del partido."""
    obj = pron_partido["mercado"].map(objetivo_de)
    out = {}
    for o in ("goles", "tarjetas", "corners"):
        s = pron_partido[obj == o]
        out[o] = {"local": float(s["lambda_local"].iloc[0]) if len(s) else np.nan,
                  "visita": float(s["lambda_visita"].iloc[0]) if len(s) else np.nan}
    return out


def _fmt(x, dec: int = 4) -> str:
    return "—" if x is None or x != x else f"{x:.{dec}f}".replace(".", ",")


def _delta(d, bajo, alto) -> str:
    if d is None or d != d:
        return "—"
    return f"{d:+.3f} [{bajo:+.3f}, {alto:+.3f}]".replace(".", ",")


def tabla_validacion(validacion: pd.DataFrame) -> pd.DataFrame:
    """Tabla de la página Confiabilidad: una fila por mercado, con log loss, Δ con IC 95 %
    frente a ``liga`` y a ``liga_condicion``, veredictos y marca de confiable."""
    orden = {m: i for i, m in enumerate(MERCADOS)}
    filas = []
    for r in validacion.itertuples():
        ll = {"poisson": r.ll_poisson, "gbm": r.ll_gbm, "liga": r.ll_liga,
              "liga_condicion": r.ll_liga_condicion}.get(r.modelo_elegido)
        filas.append({
            "_o": orden.get(r.mercado, len(orden)),
            "Mercado": etiqueta_mercado(r.mercado), "Modelo elegido": r.modelo_elegido,
            "Log loss del modelo": _fmt(ll), "Log loss liga": _fmt(r.ll_liga),
            "Log loss liga_condicion": _fmt(r.ll_liga_condicion),
            "Δ vs liga (IC 95 %)": _delta(r.delta_liga, r.ci_bajo_liga, r.ci_alto_liga),
            "Veredicto vs liga": r.veredicto_liga,
            "Δ vs liga_condicion (IC 95 %)": _delta(r.delta_liga_condicion, r.ci_bajo_liga_condicion,
                                                    r.ci_alto_liga_condicion),
            "Veredicto vs liga_condicion": r.veredicto_liga_condicion,
            "Confiable": VEREDICTO_CONFIABLE if es_confiable(r.veredicto_liga, r.veredicto_liga_condicion)
            else VEREDICTO_NO})
    t = pd.DataFrame(filas)
    return t.sort_values("_o", kind="mergesort").drop(columns="_o").reset_index(drop=True)


AVISO_LIGA = "El modelo por ahora solo cubre la Primera División de Chile"
SIN_PRONOSTICOS = "Todavía no hay pronósticos cargados"
DISCLAIMER = ("Probabilidades estimadas por un modelo estadístico; no son una garantía. "
              "Solo los mercados marcados como confiables mejoraron a las referencias en la validación.")
INFORME_URL = "https://github.com/velezcanizares/modelo-xg/blob/main/docs/modelo/validacion.md"


def hora_chile(valor) -> str:
    """Instante UTC -> 'dd-mm-aaaa HH:MM' en hora de Chile ('—' si falta)."""
    t = pd.to_datetime(valor, utc=True, errors="coerce")
    return "—" if pd.isna(t) else t.tz_convert("America/Santiago").strftime("%d-%m-%Y %H:%M")
