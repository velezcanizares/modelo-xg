"""Funciones puras de las páginas del modelo (M6, S17): sin Streamlit ni Supabase.

Trabajan sobre las filas de ``pronosticos_ml`` (un partido = 24 mercados) y de ``validacion_ml``.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

VEREDICTO_CONFIABLE = "↑ mejor que el promedio"
LEYENDA_MEJOR = ("Mejor que el promedio: en pruebas con partidos pasados, el modelo predijo este mercado algo mejor "
                 "que el promedio de la liga. No significa que vaya a acertar ni es una recomendación de apuesta.")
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
    """«Mejor que el promedio» solo si mejora de forma significativa a ``liga`` y a ``liga_condicion``."""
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
    """Las filas «mejor que el promedio» de ``tabla_mercados`` (copia)."""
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
    frente a ``liga`` y a ``liga_condicion``, veredictos y marca de «mejor que el promedio»."""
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
            "Mejor que el promedio": VEREDICTO_CONFIABLE if es_confiable(r.veredicto_liga, r.veredicto_liga_condicion)
            else VEREDICTO_NO})
    t = pd.DataFrame(filas)
    return t.sort_values("_o", kind="mergesort").drop(columns="_o").reset_index(drop=True)


AVISO_LIGA = "El modelo por ahora solo cubre la Primera División de Chile"
SIN_PRONOSTICOS = "Todavía no hay pronósticos cargados"
DISCLAIMER = ("Probabilidades estimadas por un modelo estadístico; no son una garantía. "
              "Solo los mercados marcados como «mejor que el promedio» superaron a las referencias en pruebas con partidos pasados.")
INFORME_URL = "https://github.com/velezcanizares/modelo-xg/blob/main/docs/modelo/validacion.md"


def hora_chile(valor) -> str:
    """Instante UTC -> 'dd-mm-aaaa HH:MM' en hora de Chile ('—' si falta)."""
    t = pd.to_datetime(valor, utc=True, errors="coerce")
    return "—" if pd.isna(t) else t.tz_convert("America/Santiago").strftime("%d-%m-%Y %H:%M")


COLUMNAS_CUOTAS = ["cuota_mercado", "prob_mercado_pct", "diferencia_pp", "casa"]


def nombre_casa(slug) -> str:
    """'pinnacle+30' -> 'Pinnacle' (nombre de la casa para mostrar)."""
    return str(slug).split("+")[0].replace("-", " ").strip().capitalize()


def cuotas_del_partido(cuotas: pd.DataFrame, fecha, local: str, visita: str) -> pd.DataFrame:
    """Filas de ``cuotas_ml`` de un partido (vacía si no hay cuotas o falta la tabla)."""
    if cuotas is None or len(cuotas) == 0:
        return pd.DataFrame()
    f = pd.to_datetime(cuotas["fecha"]).dt.normalize()
    sel = (f == pd.Timestamp(fecha).normalize()) & (cuotas["local"] == local) & (cuotas["visita"] == visita)
    return cuotas[sel].reset_index(drop=True)


PRIORIDAD_CASAS = ("pinnacle", "bet365")  # de mayor a menor preferencia; otras casas van después, por nombre


def _rango_casa(casa) -> int:
    s = str(casa).split("+")[0].strip().lower()
    return PRIORIDAD_CASAS.index(s) if s in PRIORIDAD_CASAS else len(PRIORIDAD_CASAS)


def elegir_cuotas(cuotas_partido: pd.DataFrame, casa: str | None = None) -> pd.DataFrame:
    """Una fila por mercado de ``cuotas_partido`` (determinista).

    Con ``casa`` solo se mira esa casa. Sin ella se prefiere Pinnacle y, si Pinnacle no tiene ese mercado
    (p. ej. córners), bet365 (``PRIORIDAD_CASAS``). Dentro de una misma casa gana la foto más reciente
    (``actualizado``, luego ``obtenido``); los empates se resuelven por nombre de casa y cuota.
    """
    if cuotas_partido is None or len(cuotas_partido) == 0:
        return pd.DataFrame()
    q = cuotas_partido if casa is None else cuotas_partido[cuotas_partido["casa"] == casa]
    if len(q) == 0:
        return q.reset_index(drop=True)
    q = q.copy()
    q["_rango"] = q["casa"].map(_rango_casa)
    claves, sentidos = ["_rango"], [True]
    for c in ("actualizado", "obtenido"):
        if c in q:
            q["_" + c] = pd.to_datetime(q[c], utc=True, errors="coerce")
            claves.append("_" + c)
            sentidos.append(False)
    claves += ["casa", "cuota"]
    sentidos += [True, False]
    q = q.sort_values(claves, ascending=sentidos, na_position="last", kind="mergesort")
    return q.drop_duplicates("mercado", keep="first").drop(columns=[c for c in q.columns if c.startswith("_")])


def cuotas_por_mercado(cuotas_partido: pd.DataFrame, casa: str | None = None) -> dict:
    """Una cuota por mercado (la de ``elegir_cuotas``): ``slug -> {"cuota", "casa", "prob_mercado"}``.

    ``casa`` es el nombre para mostrar («Pinnacle»); ``prob_mercado`` es la probabilidad del mercado sin margen
    (0–1) o ``None`` si la casa no permite quitar el margen. Vacío si no hay cuotas.
    """
    out = {}
    for r in elegir_cuotas(cuotas_partido, casa).itertuples():
        c = getattr(r, "cuota", None)
        if c is None or c != c:
            continue
        pm = getattr(r, "prob_sin_margen", None)
        pm = None if pm is None or pm != pm else float(pm)
        out[r.mercado] = {"cuota": float(c), "casa": nombre_casa(r.casa), "prob_mercado": pm}
    return out


def mercados_con_cuotas(mercados: pd.DataFrame, cuotas_partido: pd.DataFrame) -> pd.DataFrame:
    """Copia de la tabla de mercados de la previa (columnas ``mercado`` y ``prob`` en 0–1) con ``cuota_mercado``,
    ``casa_cuota``, ``prob_mercado`` (sin margen, 0–1) y ``diferencia_pp`` (modelo − mercado, en puntos)."""
    t = mercados.copy()
    cm = cuotas_por_mercado(cuotas_partido)
    vacio = {"cuota": np.nan, "casa": None, "prob_mercado": None}
    filas = [cm.get(s, vacio) for s in t["mercado"]]
    t["cuota_mercado"] = [f["cuota"] for f in filas]
    t["casa_cuota"] = [f["casa"] for f in filas]
    t["prob_mercado"] = [np.nan if f["prob_mercado"] is None else f["prob_mercado"] for f in filas]
    t["diferencia_pp"] = (t["prob"].astype(float) - t["prob_mercado"].astype(float)) * 100.0
    return t


def tabla_con_cuotas(tabla: pd.DataFrame, pron_partido: pd.DataFrame, cuotas_partido: pd.DataFrame,
                     casa: str | None = None) -> pd.DataFrame:
    """Copia de ``tabla_mercados`` con las cuotas de referencia de cada mercado.

    Agrega ``cuota_mercado``, ``prob_mercado_pct`` (probabilidad del mercado sin margen, en %),
    ``diferencia_pp`` (probabilidad del modelo menos la del mercado, en puntos porcentuales) y ``casa``.
    Por mercado se toma una sola cuota con ``elegir_cuotas`` (Pinnacle; bet365 si Pinnacle no tiene el
    mercado; o solo ``casa`` si se indica). ``casa`` dice de qué casa es cada cuota.
    Un mercado sin cuota queda vacío; la diferencia también si la casa no permite quitar el margen.
    """
    t = tabla.copy()
    for c in COLUMNAS_CUOTAS:
        t[c] = np.nan if c != "casa" else None
    if cuotas_partido is None or len(cuotas_partido) == 0:
        return t
    mejor = elegir_cuotas(cuotas_partido, casa)
    por_etiqueta = {etiqueta_mercado(r.mercado): r for r in mejor.itertuples()}
    cuota, prob, dif, cas = [], [], [], []
    for et, p in zip(t["mercado"], t["prob_pct"]):
        r = por_etiqueta.get(et)
        if r is None:
            cuota.append(np.nan), prob.append(np.nan), dif.append(np.nan), cas.append(None)
            continue
        pm = r.prob_sin_margen
        pm = np.nan if pm is None or pm != pm else float(pm) * 100.0
        cuota.append(float(r.cuota)), prob.append(pm), dif.append(p - pm), cas.append(r.casa)
    t["cuota_mercado"], t["prob_mercado_pct"], t["diferencia_pp"], t["casa"] = cuota, prob, dif, cas
    return t


def texto_cuotas(cuotas_partido: pd.DataFrame, casa: str | None = None) -> str:
    """Pie de las cuotas: casa(s), fuente y hora de actualización en Chile."""
    q = elegir_cuotas(cuotas_partido, casa)  # solo las casas que de verdad se muestran
    casas = ", ".join(sorted({nombre_casa(c) for c in q["casa"]}))
    col = "actualizado" if "actualizado" in q and q["actualizado"].notna().any() else "obtenido"
    return (f"Cuotas de referencia de {casas}, vía OddsPapi, actualizadas {hora_chile(q[col].max())}. "
            "Pueden cambiar; no son una recomendación.")
