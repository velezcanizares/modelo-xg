"""Validación walk-forward del modelo de goles, tarjetas y córners (M3, specs S7 y S14).

Funciones puras (pandas, numpy, scipy), salvo ``main`` que lee Supabase y escribe el informe.

Protocolo
---------
Para cada bloque de fechas de las temporadas de prueba, cada modelo se entrena SOLO con filas
entrenables de fechas estrictamente anteriores al inicio del bloque (nunca la fecha predicha,
ni el mismo día, ni posteriores) y predice las filas del bloque. El bloque abarca
``reentrenar_cada`` días corridos (por defecto 7, que equivale a una jornada). Cada bloque
usa una copia profunda del modelo, así que ningún estado pasa de un bloque a otro.

Métricas (por mercado, sobre los mismos partidos para todos los modelos):

- log loss = -media(y·ln p + (1-y)·ln(1-p)), con p recortada a [1e-12, 1-1e-12];
- Brier = media((p - y)²);
- log-verosimilitud del conteo (Poisson o binomial negativa) y MAE del λ;
- calibración por deciles: p media, frecuencia observada y n;
- bootstrap por partido de la diferencia de log loss (referencia - modelo): positivo
  significa que el modelo es mejor. El IC 95 % son los percentiles 2,5 y 97,5.
"""
from __future__ import annotations

import copy
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from modelo.modelos import (
    estimar_dispersion,
    filas_entrenables,
    prob_ambos_marcan,
    prob_mas_de,
    prob_total_mas_de,
)

OBJETIVOS = ("goles", "tarjetas", "corners")
IDENTIFICADORES = ["temporada", "fecha", "local", "visita", "equipo", "rival", "es_local"]
LINEAS_TOTAL = {"goles": (1.5, 2.5, 3.5), "tarjetas": (3.5, 4.5, 5.5), "corners": (8.5, 9.5, 10.5)}
LINEAS_EQUIPO = {"goles": (0.5, 1.5), "tarjetas": (1.5, 2.5), "corners": (3.5, 4.5, 5.5)}
REFERENCIA = "liga"
RUTA_INFORME = Path(__file__).resolve().parent.parent / "docs" / "modelo" / "validacion.md"


# ------------------------------------------------------------------ walk-forward


def walk_forward(X: pd.DataFrame, objetivo: str, modelos: dict, temporadas=(2025, 2026),
                 por: str = "jornada", reentrenar_cada: int = 7) -> pd.DataFrame:
    """Predice cada equipo-partido de ``temporadas`` entrenando solo con fechas anteriores.

    ``modelos``: dict ``nombre -> instancia`` con ``ajustar(X, y)`` y ``predecir(X)``.
    La jornada se aproxima por la fecha (``por`` se acepta por compatibilidad). Devuelve una
    fila por equipo-partido de prueba: identificadores, objetivos observados,
    ``lambda_<nombre>`` y ``dispersion_<nombre>`` (estimada en el entrenamiento).
    """
    if objetivo not in OBJETIVOS:
        raise ValueError(f"objetivo desconocido: {objetivo!r}")
    X = X.copy()
    X["fecha"] = pd.to_datetime(X["fecha"])
    prueba = X[X["temporada"].isin(list(temporadas))]
    fechas = np.sort(prueba["fecha"].unique())
    ids = [c for c in IDENTIFICADORES if c in X.columns]
    objs = [c for c in OBJETIVOS if c in X.columns]
    cols_modelo = {n: [f"lambda_{n}", f"dispersion_{n}"] for n in modelos}
    trozos = []
    i = 0
    while i < len(fechas):
        inicio = fechas[i]
        limite = inicio + np.timedelta64(int(reentrenar_cada), "D")
        bloque = fechas[(fechas >= inicio) & (fechas < limite)]
        i += len(bloque)
        filas = prueba[prueba["fecha"].isin(bloque)]
        entrenamiento = filas_entrenables(X[X["fecha"] < inicio], objetivo)
        salida = filas[ids + objs].copy()
        if len(entrenamiento) == 0:
            for n, (cl, cd) in cols_modelo.items():
                salida[cl], salida[cd] = np.nan, np.nan
            trozos.append(salida)
            continue
        y = entrenamiento[objetivo]
        for nombre, plantilla in modelos.items():
            m = copy.deepcopy(plantilla).ajustar(entrenamiento, y)
            en_train = np.asarray(m.predecir(entrenamiento), dtype=float)
            salida[f"lambda_{nombre}"] = np.maximum(np.asarray(m.predecir(filas), dtype=float), 0.0)
            salida[f"dispersion_{nombre}"] = estimar_dispersion(y.to_numpy(dtype=float), en_train)
        trozos.append(salida)
    if not trozos:
        return pd.DataFrame(columns=ids + objs + [c for v in cols_modelo.values() for c in v])
    out = pd.concat(trozos).sort_index()
    return out.reset_index(drop=True)


# ------------------------------------------------------------------ mercados


def _modelos_de(pred: pd.DataFrame) -> list[str]:
    return [c[len("lambda_"):] for c in pred.columns if c.startswith("lambda_")]


def _obs(mascara: pd.Series, validos: pd.Series) -> pd.Series:
    """0/1 observado; NaN cuando falta el conteo."""
    return mascara.astype(float).where(validos)


def probabilidades_mercados(pred: pd.DataFrame) -> pd.DataFrame:
    """Una fila por partido (local + visita) con ``obs_<mercado>`` y ``p_<modelo>_<mercado>``.

    Mercados: ``<obj>_mas_<línea>`` (total del partido), ``<obj>_{local,visita}_mas_<línea>``
    y ``ambos_marcan`` (goles). Las probabilidades salen de ``modelo.modelos``: Poisson o
    binomial negativa según la dispersión de cada modelo.
    """
    modelos = _modelos_de(pred)
    objs = [o for o in OBJETIVOS if o in pred.columns]
    claves = [c for c in ["temporada", "fecha", "local", "visita"] if c in pred.columns]
    es_loc = pred["equipo"] == pred["local"]
    lado_l = pred[es_loc].set_index(claves)
    lado_v = pred[~es_loc].set_index(claves)
    comunes = lado_l.index.intersection(lado_v.index)
    lado_l, lado_v = lado_l.loc[comunes], lado_v.loc[comunes]
    # Con índices duplicados (no debería haber) nos quedamos con la primera fila.
    lado_l = lado_l[~lado_l.index.duplicated()]
    lado_v = lado_v[~lado_v.index.duplicated()]
    lado_v = lado_v.loc[lado_l.index]

    out = pd.DataFrame(index=lado_l.index)
    for o in objs:
        gl, gv = lado_l[o].astype(float), lado_v[o].astype(float)
        ok = gl.notna() & gv.notna()
        total = gl + gv
        for linea in LINEAS_TOTAL[o]:
            out[f"obs_{o}_mas_{linea}"] = _obs(total > linea, ok)
        for linea in LINEAS_EQUIPO[o]:
            out[f"obs_{o}_local_mas_{linea}"] = _obs(gl > linea, gl.notna())
            out[f"obs_{o}_visita_mas_{linea}"] = _obs(gv > linea, gv.notna())
        if o == "goles":
            out["obs_ambos_marcan"] = _obs((gl > 0) & (gv > 0), ok)
    for m in modelos:
        ll, lv = lado_l[f"lambda_{m}"].to_numpy(float), lado_v[f"lambda_{m}"].to_numpy(float)
        d = lado_l[f"dispersion_{m}"].to_numpy(float)
        for o in objs:
            for linea in LINEAS_TOTAL[o]:
                out[f"p_{m}_{o}_mas_{linea}"] = prob_total_mas_de(ll, lv, linea, d)
            for linea in LINEAS_EQUIPO[o]:
                out[f"p_{m}_{o}_local_mas_{linea}"] = prob_mas_de(ll, linea, d)
                out[f"p_{m}_{o}_visita_mas_{linea}"] = prob_mas_de(lv, linea, d)
            if o == "goles":
                out[f"p_{m}_ambos_marcan"] = prob_ambos_marcan(ll, lv, d)
    return out.reset_index()


# ------------------------------------------------------------------ métricas


def _perdida_log(p, y, clip: float = 1e-12) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    y = np.asarray(y, dtype=float)
    # Se recorta p y 1 - p por separado: así 1 - p no pierde precisión cerca de 1.
    return -(y * np.log(np.maximum(p, clip)) + (1 - y) * np.log(np.maximum(1.0 - p, clip)))


def log_loss(p, y, clip: float = 1e-12) -> float:
    """Log loss binario medio, con p recortada a [clip, 1 - clip]."""
    return float(np.mean(_perdida_log(p, y, clip)))


def brier(p, y) -> float:
    """Brier medio: media((p - y)²)."""
    return float(np.mean((np.asarray(p, dtype=float) - np.asarray(y, dtype=float)) ** 2))


def log_verosimilitud(y, lam, dispersion=0.0) -> float:
    """Log-verosimilitud media del conteo: Poisson (dispersión 0) o binomial negativa."""
    y = np.asarray(y, dtype=float)
    lam = np.maximum(np.asarray(lam, dtype=float), 1e-9)
    d = float(dispersion)
    if d > 0:
        n = 1.0 / d
        lp = stats.nbinom.logpmf(y, n, n / (n + lam))
    else:
        lp = stats.poisson.logpmf(y, lam)
    return float(np.mean(lp))


def calibracion(p, y, bins: int = 10) -> pd.DataFrame:
    """Tabla por deciles de p: ``p_media``, ``frecuencia`` observada y ``n`` (suma = len(p))."""
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    caja = np.minimum((np.clip(p, 0, 1) * bins).astype(int), bins - 1)
    filas = []
    for b in range(bins):
        m = caja == b
        n = int(m.sum())
        filas.append({"bin": b, "p_media": float(p[m].mean()) if n else np.nan,
                      "frecuencia": float(y[m].mean()) if n else np.nan, "n": n})
    return pd.DataFrame(filas)


def bootstrap_diferencia(metrica_a, metrica_b, n: int = 2000, semilla: int = 0) -> dict:
    """Bootstrap por observación de la diferencia media ``a - b`` (con a = referencia).

    Devuelve ``media`` (diferencia observada) y el IC 95 % (``ci_bajo``, ``ci_alto``).
    """
    d = np.asarray(metrica_a, dtype=float) - np.asarray(metrica_b, dtype=float)
    rng = np.random.default_rng(semilla)
    medias = np.empty(n)
    paso = max(1, 4_000_000 // max(len(d), 1))
    for ini in range(0, n, paso):
        k = min(paso, n - ini)
        medias[ini:ini + k] = d[rng.integers(0, len(d), size=(k, len(d)))].mean(axis=1)
    bajo, alto = np.percentile(medias, [2.5, 97.5])
    return {"media": float(d.mean()), "ci_bajo": float(bajo), "ci_alto": float(alto)}


def veredicto(resultado: dict) -> str:
    """"mejora significativa" si el IC excluye 0 por arriba, "peor" por abajo; si no, sin diferencia."""
    if resultado["ci_bajo"] > 0:
        return "mejora significativa"
    if resultado["ci_alto"] < 0:
        return "peor"
    return "sin diferencia significativa"


# ------------------------------------------------------------------ informe


def _f(x, dec: int = 4) -> str:
    return "—" if x is None or not np.isfinite(x) else f"{x:.{dec}f}"


def _ic(r: dict) -> str:
    return f"{r['media']:+.4f} [{r['ci_bajo']:+.4f}, {r['ci_alto']:+.4f}]"


def _tabla(encabezados: list[str], filas: list[list[str]]) -> list[str]:
    return (["| " + " | ".join(encabezados) + " |", "|" + "|".join(["---"] * len(encabezados)) + "|"]
            + ["| " + " | ".join(f) + " |" for f in filas])


def _preparar_dc(mercados: pd.DataFrame, dc: pd.DataFrame | None) -> pd.DataFrame | None:
    """Une la referencia Dixon-Coles (p_dc_*) por temporada, fecha, local y visita."""
    if dc is None or len(dc) == 0:
        return None
    d = dc[["temporada", "fecha", "local", "visita", "dc_p_over25", "dc_p_btts"]].copy()
    d["fecha"] = pd.to_datetime(d["fecha"])
    for c in ("dc_p_over25", "dc_p_btts"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.drop_duplicates(["temporada", "fecha", "local", "visita"])
    m = mercados.copy()
    m["fecha"] = pd.to_datetime(m["fecha"])
    m = m.merge(d, on=["temporada", "fecha", "local", "visita"], how="left")
    m["p_dc_goles_mas_2.5"] = m.pop("dc_p_over25")
    m["p_dc_ambos_marcan"] = m.pop("dc_p_btts")
    return m


def _mercados_de(mercados: pd.DataFrame, objetivo: str) -> list[str]:
    cols = [c[4:] for c in mercados.columns if c.startswith("obs_")]
    if objetivo == "goles":
        return [c for c in cols if c.startswith("goles_") or c == "ambos_marcan"]
    return [c for c in cols if c.startswith(objetivo + "_")]


def informe(pred: pd.DataFrame, n_boot: int = 200, semilla: int = 0,
            referencia_dc: pd.DataFrame | None = None, notas: list[str] | None = None) -> str:
    """Informe en markdown (español): datos, protocolo, resultados por mercado y calibración.

    ``pred``: salida de ``walk_forward`` (uno o varios objetivos concatenados por columnas
    ya unidos). ``referencia_dc``: frame de ``pronosticos_backtest`` (opcional). La referencia
    es el modelo ``liga`` (si no existe, el primero). El "modelo elegido" de cada mercado es el
    de menor log loss entre los que no son la referencia; el veredicto sale del bootstrap de
    la diferencia de log loss (referencia - modelo) sobre los mismos partidos.
    """
    if isinstance(pred, dict):  # un walk_forward por objetivo (λ distinto por objetivo)
        preds = dict(pred)
        mercados = None
        for o, p in preds.items():
            otros_obj = [c for c in OBJETIVOS if c != o and c in p.columns]
            m_o = probabilidades_mercados(p.drop(columns=otros_obj))
            mercados = m_o if mercados is None else mercados.merge(
                m_o, on=["temporada", "fecha", "local", "visita"], how="outer")
        pred = pd.concat([p.drop(columns=[c for c in OBJETIVOS if c != o and c in p.columns])
                          for o, p in preds.items()], ignore_index=True)
    else:
        preds = None
        mercados = probabilidades_mercados(pred)
    modelos = _modelos_de(next(iter(preds.values())) if preds else pred)
    ref = REFERENCIA if REFERENCIA in modelos else modelos[0]
    otros = [m for m in modelos if m != ref]
    orden = [ref] + otros
    mercados = _preparar_dc(mercados, referencia_dc) if referencia_dc is not None else mercados
    hay_dc = referencia_dc is not None and "p_dc_goles_mas_2.5" in mercados.columns
    objs = [o for o in OBJETIVOS if (o in preds if preds else o in pred.columns)]
    fechas = pd.to_datetime(pred["fecha"])
    res_md: list[str] = []
    resumen: dict[str, list[tuple]] = {o: [] for o in objs}
    calib_ref: dict[str, tuple[str, str]] = {}
    res_dc: list[str] = []
    res_conteo: list[str] = []

    # ---- Datos
    res_md += ["# Validación walk-forward del modelo de goles, tarjetas y córners", "",
               "## Datos", "",
               f"- Fechas de prueba: {fechas.min():%Y-%m-%d} a {fechas.max():%Y-%m-%d} "
               f"({len(mercados)} partidos).",
               f"- Modelos: {', '.join(f'`{m}`' for m in orden)}; referencia: `{ref}`."]
    for o in objs:
        n_eq = int((preds[o] if preds else pred)[o].notna().sum())
        mk = mercados[[c for c in mercados.columns if c.startswith(f"obs_{o}_mas_")][0]]
        if o == "goles":
            mk = mercados["obs_ambos_marcan"]
        res_md.append(f"- {o}: {n_eq} filas equipo-partido con dato, {int(mk.notna().sum())} "
                      f"partidos con dato en los dos equipos.")
    if hay_dc:
        n_dc = int(mercados["p_dc_goles_mas_2.5"].notna().sum())
        res_md.append(f"- Dixon-Coles (`pronosticos_backtest`): cubre {n_dc} partidos de prueba "
                      "(solo goles; se compara en los mismos partidos).")
    for n in notas or []:
        res_md.append(f"- {n}")

    # ---- Protocolo
    res_md += ["", "## Protocolo", "",
               "- Walk-forward estricto: cada bloque de fechas se predice con un modelo "
               "entrenado solo con filas entrenables (objetivo no vacío, con historial) de fechas "
               "estrictamente anteriores al inicio del bloque. Nunca se usa la fecha predicha, el "
               "mismo día ni fechas posteriores.",
               "- Ventana de entrenamiento: todo lo anterior (ventana creciente, desde el inicio de "
               "los datos). Reentrenamiento por bloques de 7 días corridos (aproxima una jornada); "
               "cada bloque usa una copia nueva del modelo.",
               "- La dispersión de la binomial negativa se estima por momentos en el entrenamiento "
               "de cada bloque; con dispersión 0 se usa Poisson.",
               "- Mismos partidos para todos los modelos de un mercado (se descartan los que tienen "
               "algún dato faltante).",
               "- Métricas: log loss y Brier por mercado. Bootstrap por partido (seed fija) de la "
               f"diferencia de log loss `{ref}` − modelo, con {n_boot} remuestreos; IC 95 % por "
               "percentiles. Positivo = el modelo es mejor.",
               "- Modelo elegido por mercado: el de menor log loss medio entre los que no son la "
               "referencia. Es «mejora significativa» solo si el IC 95 % excluye 0 por arriba, "
               "«peor» si lo excluye por abajo y «sin diferencia significativa» si contiene 0."]

    # ---- Resultados
    res_md += ["", "## Resultados por mercado", ""]
    for o in objs:
        res_md += [f"### {o.capitalize()}", ""]
        # conteo por equipo
        base = preds[o] if preds else pred
        sub = base[base[o].notna()]
        for m in modelos:
            sub = sub[np.isfinite(sub[f"lambda_{m}"])]
        if len(sub):
            ll = {m: _lv_por_fila(sub, o, m) for m in modelos}
            filas = []
            for m in orden:
                mae = float(np.mean(np.abs(sub[f"lambda_{m}"] - sub[o])))
                if m == ref:
                    filas.append([f"`{m}`", str(len(sub)), _f(ll[m].mean()), _f(mae), "—", "—"])
                else:
                    r = bootstrap_diferencia(ll[m], ll[ref], n_boot, semilla)  # modelo - ref (mayor = mejor)
                    filas.append([f"`{m}`", str(len(sub)), _f(ll[m].mean()), _f(mae), _ic(r),
                                  veredicto(r)])
                    res_conteo.append(f"{o}/`{m}`: {veredicto(r)}")
            res_md += ["Conteo por equipo (log-verosimilitud media, MAE de λ; Δ = modelo − "
                       f"`{ref}`):", ""]
            res_md += _tabla(["Modelo", "n", "Log-verosimilitud", "MAE λ", "Δ log-verosim. [IC 95 %]",
                              "Veredicto"], filas) + [""]
        # mercados
        filas, filas_dc = [], []
        for mk in _mercados_de(mercados, o):
            obs = mercados[f"obs_{mk}"]
            ok = obs.notna()
            for m in modelos:
                ok &= mercados[f"p_{m}_{mk}"].notna()
            y = obs[ok].to_numpy()
            if len(y) == 0:
                continue
            p = {m: mercados.loc[ok, f"p_{m}_{mk}"].to_numpy() for m in modelos}
            lls = {m: log_loss(p[m], y) for m in modelos}
            brs = {m: brier(p[m], y) for m in modelos}
            candidatos = otros or [ref]
            elegido = min(candidatos, key=lambda m: lls[m])
            r = bootstrap_diferencia(_perdida_log(p[ref], y), _perdida_log(p[elegido], y),
                                     n_boot, semilla)
            v = veredicto(r) if elegido != ref else "sin diferencia significativa"
            filas.append([f"`{mk}`", str(len(y))] + [_f(lls[m]) for m in orden]
                         + [_f(brs[m]) for m in orden] + [f"`{elegido}`", _ic(r), v])
            resumen[o].append((mk, elegido, v, r["media"]))
            if hay_dc and f"p_dc_{mk}" in mercados.columns:
                okd = ok & mercados[f"p_dc_{mk}"].notna()
                yd = obs[okd].to_numpy()
                if len(yd):
                    pdc = mercados.loc[okd, f"p_dc_{mk}"].to_numpy()
                    pm = {m: mercados.loc[okd, f"p_{m}_{mk}"].to_numpy() for m in modelos}
                    lld = {m: log_loss(pm[m], yd) for m in modelos}
                    el = min(candidatos, key=lambda m: lld[m])
                    rd = bootstrap_diferencia(_perdida_log(pdc, yd), _perdida_log(pm[el], yd),
                                              n_boot, semilla)
                    filas_dc.append([f"`{mk}`", str(len(yd)), _f(log_loss(pdc, yd))]
                                    + [_f(lld[m]) for m in orden]
                                    + [_f(brier(pdc, yd))] + [_f(brier(pm[m], yd)) for m in orden]
                                    + [f"`{el}`", _ic(rd), veredicto(rd)])
                    res_dc.append(f"`{mk}` (n={len(yd)}): {veredicto(rd)} frente a Dixon-Coles "
                                  f"(Δ LL {rd['media']:+.4f})")
            if mk in ("goles_mas_2.5", "ambos_marcan", "tarjetas_mas_4.5", "corners_mas_9.5"):
                calib_ref[mk] = (elegido, mk)
        if filas:
            enc = (["Mercado", "n"] + [f"LL `{m}`" for m in orden] + [f"Brier `{m}`" for m in orden]
                   + ["Modelo elegido", f"Δ LL vs `{ref}` [IC 95 %]", "Veredicto"])
            res_md += ["Mercados binarios (LL = log loss; Δ = referencia − modelo elegido):", ""]
            res_md += _tabla(enc, filas) + [""]
        if filas_dc:
            enc = (["Mercado", "n", "LL DC"] + [f"LL `{m}`" for m in orden] + ["Brier DC"]
                   + [f"Brier `{m}`" for m in orden]
                   + ["Modelo elegido", "Δ LL vs DC [IC 95 %]", "Veredicto"])
            res_md += ["Frente a Dixon-Coles (solo los partidos que cubre; Δ = DC − modelo elegido):", ""]
            res_md += _tabla(enc, filas_dc) + [""]

    # ---- Calibración
    res_md += ["## Calibración", "",
               "Por deciles de probabilidad predicha, del modelo elegido en cada mercado "
               "representativo (`n` = partidos; una buena calibración tiene `p_media` ≈ "
               "`frecuencia`).", ""]
    for mk, (m, _) in calib_ref.items():
        ok = mercados[f"obs_{mk}"].notna()
        for mm in modelos:
            ok &= mercados[f"p_{mm}_{mk}"].notna()
        tabla = calibracion(mercados.loc[ok, f"p_{m}_{mk}"], mercados.loc[ok, f"obs_{mk}"])
        tabla = tabla[tabla["n"] > 0]
        res_md += [f"**{mk}** (modelo `{m}`)", ""]
        res_md += _tabla(["Decil", "p media", "Frecuencia", "n"],
                         [[str(int(r.bin) + 1), _f(r.p_media), _f(r.frecuencia), str(int(r.n))]
                          for r in tabla.itertuples()]) + [""]

    # ---- Conclusiones
    res_md += ["## Conclusiones", ""]
    total = sum(len(v) for v in resumen.values())
    mejora = [(o, mk, m) for o, v in resumen.items() for mk, m, ver, _ in v
              if ver == "mejora significativa"]
    peor = [(o, mk, m) for o, v in resumen.items() for mk, m, ver, _ in v if ver == "peor"]
    res_md.append(f"- De {total} mercados evaluados, el modelo elegido mejora de forma significativa "
                  f"a `{ref}` en {len(mejora)} y es significativamente peor en {len(peor)}; "
                  f"en {total - len(mejora) - len(peor)} no hay diferencia significativa.")
    for o in objs:
        v = resumen[o]
        if not v:
            continue
        mej = [mk for mk, _, ver, _ in v if ver == "mejora significativa"]
        pe = [mk for mk, _, ver, _ in v if ver == "peor"]
        sd = [mk for mk, _, ver, _ in v if ver == "sin diferencia significativa"]
        partes = []
        if mej:
            partes.append("mejora en " + ", ".join(f"`{x}`" for x in mej))
        if sd:
            partes.append("sin mejora demostrada en " + ", ".join(f"`{x}`" for x in sd))
        if pe:
            partes.append("peor en " + ", ".join(f"`{x}`" for x in pe))
        res_md.append(f"- **{o}**: " + "; ".join(partes) + ".")
    res_md += ["- Se prueban muchos mercados correlacionados (líneas y equipos del mismo partido) "
               "con IC al 95 % sin corrección por comparaciones múltiples: una «mejora» aislada "
               "debe leerse con cautela, y un patrón consistente entre líneas pesa más.",
               "- «Sin diferencia significativa» no prueba que el modelo sea igual a la referencia: "
               "con pocos partidos de prueba el IC es ancho. La conclusión vale para estos datos y "
               "este periodo."]
    if res_conteo:
        res_md.append("- Valor esperado del conteo por equipo (log-verosimilitud frente a "
                      f"`{ref}`): " + "; ".join(res_conteo) + ".")
    if hay_dc:
        res_md.append("- Frente a Dixon-Coles (solo los partidos que cubre): " + "; ".join(res_dc) + ".")
    return "\n".join(res_md) + "\n"


def _lv_por_fila(sub: pd.DataFrame, objetivo: str, modelo: str) -> np.ndarray:
    """Log-verosimilitud por fila (Poisson o binomial negativa según la dispersión de la fila)."""
    y = sub[objetivo].to_numpy(float)
    lam = np.maximum(sub[f"lambda_{modelo}"].to_numpy(float), 1e-9)
    d = sub[f"dispersion_{modelo}"].to_numpy(float)
    n = 1.0 / np.where(d > 0, d, 1.0)
    nb = stats.nbinom.logpmf(y, n, n / (n + lam))
    return np.where(d > 0, nb, stats.poisson.logpmf(y, lam))


# ------------------------------------------------------------------ ejecución


def main() -> None:
    """Descarga datos de Supabase, corre el walk-forward y escribe ``docs/modelo/validacion.md``."""
    t0 = time.time()
    raiz = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(raiz / "supabase"))
    import db_supabase

    from modelo.modelos import ModeloGBM, ModeloLiga, ModeloPoisson
    from modelo.variables import construir_variables, filas_equipo_partido

    def num(df, cols):
        for c in cols:
            if c in df.columns:
                df[c] = pd.to_numeric(df[c], errors="coerce")
        return df

    partidos = num(db_supabase.leer("partidos"), ["temporada", "goles_local", "goles_visita", "neutral"])
    eventos = num(db_supabase.leer("eventos_partido"), ["temporada", "minuto"])
    est = num(db_supabase.leer("estadisticas_equipo_partido"),
              ["temporada", "corners", "tiros_al_arco", "faltas"])
    cal = num(db_supabase.leer("fbref_calendario"), ["temporada"])
    dc = num(db_supabase.leer("pronosticos_backtest"), ["temporada"])
    print(f"datos leídos en {time.time() - t0:.0f} s: partidos={len(partidos)}, "
          f"eventos={len(eventos)}, estadisticas={len(est)}, calendario={len(cal)}, dc={len(dc)}")

    filas = filas_equipo_partido(partidos, est, eventos, cal, liga="CHI")
    X = construir_variables(filas)
    temporadas = (2025, 2026)

    preds = {}
    for o in OBJETIVOS:
        inst = {"liga": ModeloLiga(o), "poisson": ModeloPoisson(o, alpha=1.0),
                "gbm": ModeloGBM(o, random_state=0)}
        t1 = time.time()
        preds[o] = walk_forward(X, o, inst, temporadas=temporadas, reentrenar_cada=7)
        print(f"walk-forward {o}: {len(preds[o])} filas en {time.time() - t1:.0f} s")

    informe_md = informe(preds, n_boot=2000, semilla=0, referencia_dc=dc,
                                       notas=[f"Temporadas de prueba: {temporadas[0]}–{temporadas[-1]}; "
                                              "liga CHI; variables v1 (`modelo.variables`)."])
    RUTA_INFORME.parent.mkdir(parents=True, exist_ok=True)
    RUTA_INFORME.write_text(informe_md, encoding="utf-8")
    print(f"informe escrito en {RUTA_INFORME} ({time.time() - t0:.0f} s en total)")
    for linea in informe_md.splitlines():
        if linea.startswith("- ") and ("mercados evaluados" in linea or linea.startswith("- **")):
            print(linea)


if __name__ == "__main__":
    main()
