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


def bootstrap_diferencia_por_partido(a, b, partido, n: int = 2000, semilla: int = 0) -> dict:
    """Bootstrap de ``a - b`` remuestreando PARTIDOS, no filas.

    ``a`` y ``b`` son valores por fila (equipo-partido); ``partido`` identifica el partido de
    cada fila. La diferencia de las filas de un mismo partido se promedia antes de remuestrear:
    las dos filas de un partido no son independientes.
    """
    d = pd.Series(np.asarray(a, dtype=float) - np.asarray(b, dtype=float))
    por_partido = d.groupby(np.asarray(partido), sort=True).mean().to_numpy()
    return bootstrap_diferencia(por_partido, np.zeros(len(por_partido)), n, semilla)


def calibracion_cuantiles(p, y, bins: int = 10, min_n: int = 20) -> pd.DataFrame:
    """Calibración con bins por cuantiles de ``p`` (cada bin con ~el mismo n).

    Si hay pocos datos, se fusionan bins: no más de ``len(p) // min_n`` (mínimo 1), de modo que
    cada bin tiene al menos ``min_n`` observaciones. Columnas: ``p_media``, ``frecuencia``, ``n``.
    """
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    orden = np.argsort(p, kind="mergesort")
    k = max(1, min(bins, len(p) // min_n))
    filas = []
    for idx in np.array_split(orden, k):
        if len(idx):
            filas.append({"p_media": float(p[idx].mean()), "frecuencia": float(y[idx].mean()),
                          "n": int(len(idx))})
    return pd.DataFrame(filas, columns=["p_media", "frecuencia", "n"])


def curva_svg(series: dict[str, pd.DataFrame], titulo: str) -> str:
    """Curva de fiabilidad como SVG compacto (sin dependencias): p media vs frecuencia."""
    t, pad = 360, 40
    colores = ["#1f77b4", "#888888", "#d62728", "#2ca02c"]

    def px(v):
        return pad + v * (t - 2 * pad)

    def py(v):
        return t - pad - v * (t - 2 * pad)

    partes = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{t}" height="{t}" '
              f'viewBox="0 0 {t} {t}" font-family="sans-serif" font-size="11">',
              f'<rect width="{t}" height="{t}" fill="white"/>',
              f'<text x="{t / 2}" y="16" text-anchor="middle" font-size="12">{titulo}</text>',
              f'<rect x="{pad}" y="{pad}" width="{t - 2 * pad}" height="{t - 2 * pad}" '
              'fill="none" stroke="#333"/>',
              f'<line x1="{px(0)}" y1="{py(0)}" x2="{px(1)}" y2="{py(1)}" stroke="#bbb" '
              'stroke-dasharray="4 3"/>']
    for v in (0, 0.5, 1):
        partes.append(f'<text x="{px(v)}" y="{t - pad + 14}" text-anchor="middle">{v:g}</text>')
        partes.append(f'<text x="{pad - 6}" y="{py(v) + 4}" text-anchor="end">{v:g}</text>')
    partes.append(f'<text x="{t / 2}" y="{t - 6}" text-anchor="middle">probabilidad predicha</text>')
    partes.append(f'<text x="12" y="{t / 2}" text-anchor="middle" '
                  f'transform="rotate(-90 12 {t / 2})">frecuencia observada</text>')
    for i, (nombre, tabla) in enumerate(series.items()):
        c = colores[i % len(colores)]
        pts = " ".join(f"{px(r.p_media):.1f},{py(r.frecuencia):.1f}" for r in tabla.itertuples())
        partes.append(f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="1.5"/>')
        for r in tabla.itertuples():
            partes.append(f'<circle cx="{px(r.p_media):.1f}" cy="{py(r.frecuencia):.1f}" r="3" '
                          f'fill="{c}"/>')
        partes.append(f'<rect x="{pad + 8}" y="{pad + 8 + 14 * i}" width="10" height="10" fill="{c}"/>')
        partes.append(f'<text x="{pad + 24}" y="{pad + 17 + 14 * i}">{nombre}</text>')
    partes.append("</svg>")
    return "\n".join(partes) + "\n"


SIN_MEJORA = "sin mejora (gana la referencia)"
REFERENCIAS = ("liga", "liga_condicion")


def _unir_mercados(pred):
    """Devuelve ``(preds, mercados, pred_plano)`` desde un frame o un dict objetivo -> frame.

    ``preds`` es el dict por objetivo (None si se pasó un solo frame); ``mercados`` trae
    ``obs_*`` y ``p_<modelo>_*`` de todos los mercados; ``pred_plano`` es el frame único.
    """
    if isinstance(pred, dict):  # un walk_forward por objetivo (λ distinto por objetivo)
        preds = dict(pred)
        mercados = None
        for o, p in preds.items():
            otros_obj = [c for c in OBJETIVOS if c != o and c in p.columns]
            m_o = probabilidades_mercados(p.drop(columns=otros_obj))
            mercados = m_o if mercados is None else mercados.merge(
                m_o, on=["temporada", "fecha", "local", "visita"], how="outer")
        plano = pd.concat([p.drop(columns=[c for c in OBJETIVOS if c != o and c in p.columns])
                           for o, p in preds.items()], ignore_index=True)
        return preds, mercados, plano
    return None, probabilidades_mercados(pred), pred


def _mercados_validos(mercados: pd.DataFrame, modelos: list[str], mk: str):
    """Máscara de partidos con observado y todas las probabilidades, y el observado válido."""
    obs = mercados[f"obs_{mk}"]
    ok = obs.notna()
    for m in modelos:
        ok &= mercados[f"p_{m}_{mk}"].notna()
    return ok, obs[ok].to_numpy()


def _todos_los_mercados(mercados: pd.DataFrame) -> list[tuple[str, str]]:
    return [(o, mk) for o in OBJETIVOS for mk in _mercados_de(mercados, o)]


COLUMNAS_VALIDACION = [
    "mercado", "objetivo", "n", "modelo_elegido", "ll_liga", "ll_liga_condicion", "ll_poisson",
    "ll_gbm", "delta_liga", "ci_bajo_liga", "ci_alto_liga", "veredicto_liga",
    "delta_liga_condicion", "ci_bajo_liga_condicion", "ci_alto_liga_condicion",
    "veredicto_liga_condicion", "periodo"]


def resumen_mercados(pred, n_boot: int = 2000, semilla: int = 0, periodo: str = "") -> pd.DataFrame:
    """Una fila por mercado con el resultado de la validación (tabla ``validacion_ml``).

    Misma regla que ``informe``: el modelo elegido es el de menor log loss entre todos; si
    gana una referencia (``liga`` o ``liga_condicion``) el veredicto es ``SIN_MEJORA`` y
    Δ/IC quedan vacíos; si no, Δ = referencia − elegido con IC 95 % por bootstrap.
    Columnas: ``COLUMNAS_VALIDACION`` (``ll_*`` vacío si el modelo no se corrió).
    """
    _, mercados, plano = _unir_mercados(pred)
    modelos = _modelos_de(plano)
    ref = REFERENCIA if REFERENCIA in modelos else modelos[0]
    ref2 = "liga_condicion" if "liga_condicion" in modelos and ref == REFERENCIA else None
    refs = [r for r in (ref, ref2) if r]
    filas = []
    for o, mk in _todos_los_mercados(mercados):
        ok, y = _mercados_validos(mercados, modelos, mk)
        if len(y) == 0:
            continue
        p = {m: mercados.loc[ok, f"p_{m}_{mk}"].to_numpy() for m in modelos}
        lls = {m: log_loss(p[m], y) for m in modelos}
        elegido = min(modelos, key=lambda m: lls[m])
        fila = {"mercado": mk, "objetivo": o, "n": int(len(y)), "modelo_elegido": elegido,
                "periodo": periodo}
        for m in ("liga", "liga_condicion", "poisson", "gbm"):
            fila[f"ll_{m}"] = lls.get(m, np.nan)
        for nombre, r in (("liga", ref), ("liga_condicion", ref2)):
            fila.update({f"delta_{nombre}": np.nan, f"ci_bajo_{nombre}": np.nan,
                         f"ci_alto_{nombre}": np.nan, f"veredicto_{nombre}": None})
            if r is None:
                continue
            if elegido in refs:
                fila[f"veredicto_{nombre}"] = SIN_MEJORA
                continue
            b = bootstrap_diferencia(_perdida_log(p[r], y), _perdida_log(p[elegido], y),
                                     n_boot, semilla)
            fila.update({f"delta_{nombre}": b["media"], f"ci_bajo_{nombre}": b["ci_bajo"],
                         f"ci_alto_{nombre}": b["ci_alto"], f"veredicto_{nombre}": veredicto(b)})
        filas.append(fila)
    return pd.DataFrame(filas, columns=COLUMNAS_VALIDACION)


def tabla_calibracion(pred, resumen: pd.DataFrame | None = None, bins: int = 10,
                      min_n: int = 20) -> pd.DataFrame:
    """Bins de calibración por mercado y modelo (tabla ``calibracion_ml``).

    Para cada mercado, el modelo elegido y ``liga``, con bins por cuantiles
    (``calibracion_cuantiles``). Columnas: ``mercado, modelo, bin`` (desde 1), ``p_media,
    frecuencia, n``. ``resumen`` es la salida de ``resumen_mercados`` (si no, se calcula
    con pocos remuestreos solo para obtener el modelo elegido).
    """
    _, mercados, plano = _unir_mercados(pred)
    modelos = _modelos_de(plano)
    ref = REFERENCIA if REFERENCIA in modelos else modelos[0]
    if resumen is None:
        resumen = resumen_mercados(pred, n_boot=10)
    filas = []
    for r in resumen.itertuples():
        mk = r.mercado
        ok, y = _mercados_validos(mercados, modelos, mk)
        for m in dict.fromkeys([r.modelo_elegido, ref]):
            t = calibracion_cuantiles(mercados.loc[ok, f"p_{m}_{mk}"], y, bins, min_n)
            for i, f in enumerate(t.itertuples(), start=1):
                filas.append({"mercado": mk, "modelo": m, "bin": i, "p_media": f.p_media,
                              "frecuencia": f.frecuencia, "n": int(f.n)})
    return pd.DataFrame(filas, columns=["mercado", "modelo", "bin", "p_media", "frecuencia", "n"])


def informe(pred, n_boot: int = 200, semilla: int = 0,
            referencia_dc: pd.DataFrame | None = None, notas: list[str] | None = None,
            ruta_figuras: Path | None = None) -> str:
    """Informe en markdown (español): datos, protocolo, resultados por mercado y calibración.

    ``pred``: salida de ``walk_forward`` o dict ``objetivo -> walk_forward`` (λ distinto por
    objetivo). ``referencia_dc``: frame de ``pronosticos_backtest`` (opcional). Referencias:
    ``liga`` y, si existe, ``liga_condicion``. El modelo elegido de cada mercado es el de menor
    log loss entre TODOS (referencias incluidas); si gana una referencia, el veredicto es
    "sin mejora (gana la referencia)". Si no, el veredicto sale del bootstrap por partido de la
    diferencia de log loss (referencia − elegido), contra ``liga`` y contra ``liga_condicion``.
    ``ruta_figuras``: carpeta donde se guardan las curvas SVG (si es None no se escriben).
    """
    preds, mercados, pred = _unir_mercados(pred)
    modelos = _modelos_de(next(iter(preds.values())) if preds else pred)
    ref = REFERENCIA if REFERENCIA in modelos else modelos[0]
    ref2 = "liga_condicion" if "liga_condicion" in modelos and ref == REFERENCIA else None
    refs = [r for r in (ref, ref2) if r]
    otros = [m for m in modelos if m != ref]
    orden = [ref] + otros
    mercados = _preparar_dc(mercados, referencia_dc) if referencia_dc is not None else mercados
    hay_dc = referencia_dc is not None and "p_dc_goles_mas_2.5" in mercados.columns
    objs = [o for o in OBJETIVOS if (o in preds if preds else o in pred.columns)]
    fechas = pd.to_datetime(pred["fecha"])
    res_md: list[str] = []
    resumen: dict[str, list[tuple]] = {o: [] for o in objs}
    elegidos: dict[str, str] = {}
    res_dc: list[str] = []
    res_conteo: list[str] = []
    clave_p = ["temporada", "fecha", "local", "visita"]

    # ---- Datos
    res_md += ["# Validación walk-forward del modelo de goles, tarjetas y córners", "",
               "## Datos", "",
               f"- Fechas de prueba: {fechas.min():%Y-%m-%d} a {fechas.max():%Y-%m-%d} "
               f"({len(mercados)} partidos).",
               f"- Modelos: {', '.join(f'`{m}`' for m in orden)}; referencias: "
               f"{', '.join(f'`{r}`' for r in refs)}."]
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
               "- La dispersión de la binomial negativa se estima por momentos con las predicciones "
               "del propio entrenamiento (dentro de muestra) en cada bloque; con dispersión 0 se "
               "usa Poisson.",
               "- Mismos partidos para todos los modelos de un mercado (se descartan los que tienen "
               "algún dato faltante).",
               "- Referencias: `liga` (promedio de la liga anterior) y `liga_condicion` (promedio de "
               "entrenamiento separado por local y visita; separa la mejora real de la simple "
               "localía).",
               "- Métricas: log loss y Brier por mercado. Bootstrap de la diferencia de log loss "
               f"(referencia − modelo) con {n_boot} remuestreos y semilla fija; IC 95 % por "
               "percentiles. Positivo = el modelo es mejor.",
               "- Valor esperado del conteo: la diferencia de log-verosimilitud por fila se promedia "
               "por partido y se remuestrean **partidos** (las dos filas de un partido no son "
               "independientes).",
               "- Modelo elegido por mercado: el de menor log loss medio entre TODOS, referencias "
               f"incluidas. Si gana una referencia, el veredicto es «{SIN_MEJORA}». Si no, es «mejora "
               "significativa» solo si el IC 95 % excluye 0 por arriba, «peor» si lo excluye por "
               "abajo y «sin diferencia significativa» si contiene 0.",
               "- Sesgo: la elección del modelo y su prueba usan los mismos datos de prueba, así que "
               "la mejora medida está levemente inflada (sesgo de selección)."]

    # ---- Resultados
    res_md += ["", "## Resultados por mercado", ""]
    figuras: list[tuple[str, str, dict]] = []
    for o in objs:
        res_md += [f"### {o.capitalize()}", ""]
        base = preds[o] if preds else pred
        sub = base[base[o].notna()]
        for m in modelos:
            sub = sub[np.isfinite(sub[f"lambda_{m}"])]
        if len(sub):
            ll = {m: _lv_por_fila(sub, o, m) for m in modelos}
            partido = sub[clave_p].astype(str).agg("|".join, axis=1).to_numpy()
            n_part = len(np.unique(partido))
            filas = []
            for m in orden:
                mae = float(np.mean(np.abs(sub[f"lambda_{m}"] - sub[o])))
                fila = [f"`{m}`", f"{len(sub)} / {n_part}", _f(ll[m].mean()), _f(mae)]
                for r in refs:
                    if m == r:
                        fila += ["—", "—"]
                    else:
                        b = bootstrap_diferencia_por_partido(ll[m], ll[r], partido, n_boot, semilla)
                        fila += [_ic(b), veredicto(b)]
                        res_conteo.append(f"{o}/`{m}` vs `{r}`: {veredicto(b)}")
                filas.append(fila)
            enc = ["Modelo", "n filas / partidos", "Log-verosimilitud", "MAE λ"]
            for r in refs:
                enc += [f"Δ vs `{r}` [IC 95 %]", f"Veredicto vs `{r}`"]
            res_md += ["Conteo por equipo (log-verosimilitud media y MAE de λ; Δ = modelo − "
                       "referencia, IC por bootstrap de partidos):", ""]
            res_md += _tabla(enc, filas) + [""]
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
            elegido = min(modelos, key=lambda m: lls[m])
            elegidos[mk] = elegido
            if elegido in refs:
                celdas = ["—", SIN_MEJORA, "—", SIN_MEJORA] if ref2 else ["—", SIN_MEJORA]
                v1 = v2 = SIN_MEJORA
                delta = 0.0
            else:
                celdas, vs = [], []
                for r in refs:
                    b = bootstrap_diferencia(_perdida_log(p[r], y), _perdida_log(p[elegido], y),
                                             n_boot, semilla)
                    celdas += [_ic(b), veredicto(b)]
                    vs.append((veredicto(b), b["media"]))
                v1, delta = vs[0]
                v2 = vs[1][0] if ref2 else None
            filas.append([f"`{mk}`", str(len(y))] + [_f(lls[m]) for m in orden]
                         + [_f(brs[m]) for m in orden] + [f"`{elegido}`"] + celdas)
            resumen[o].append((mk, elegido, v1, v2, delta))
            figuras.append((mk, elegido, {"p": p, "y": y}))
            if hay_dc and f"p_dc_{mk}" in mercados.columns:
                okd = ok & mercados[f"p_dc_{mk}"].notna()
                yd = obs[okd].to_numpy()
                if len(yd):
                    pdc = mercados.loc[okd, f"p_dc_{mk}"].to_numpy()
                    pm = {m: mercados.loc[okd, f"p_{m}_{mk}"].to_numpy() for m in modelos}
                    lld = {m: log_loss(pm[m], yd) for m in modelos}
                    el = min(modelos, key=lambda m: lld[m])
                    rd = bootstrap_diferencia(_perdida_log(pdc, yd), _perdida_log(pm[el], yd),
                                              n_boot, semilla)
                    filas_dc.append([f"`{mk}`", str(len(yd)), _f(log_loss(pdc, yd))]
                                    + [_f(lld[m]) for m in orden]
                                    + [_f(brier(pdc, yd))] + [_f(brier(pm[m], yd)) for m in orden]
                                    + [f"`{el}`", _ic(rd), veredicto(rd)])
                    res_dc.append(f"`{mk}` (n={len(yd)}): {veredicto(rd)} frente a Dixon-Coles "
                                  f"(Δ LL {rd['media']:+.4f}, elegido `{el}`)")
        if filas:
            enc = (["Mercado", "n"] + [f"LL `{m}`" for m in orden] + [f"Brier `{m}`" for m in orden]
                   + ["Modelo elegido"])
            for r in refs:
                enc += [f"Δ LL vs `{r}` [IC 95 %]", f"Veredicto vs `{r}`"]
            res_md += ["Mercados binarios (LL = log loss; Δ = referencia − modelo elegido):", ""]
            res_md += _tabla(enc, filas) + [""]
        if filas_dc:
            enc = (["Mercado", "n", "LL DC"] + [f"LL `{m}`" for m in orden] + ["Brier DC"]
                   + [f"Brier `{m}`" for m in orden]
                   + ["Modelo elegido", "Δ LL vs DC [IC 95 %]", "Veredicto"])
            res_md += ["Frente a Dixon-Coles (solo los partidos que cubre; Δ = DC − modelo elegido):", ""]
            res_md += _tabla(enc, filas_dc) + [""]

    # ---- Calibración (todos los mercados)
    res_md += ["## Calibración", "",
               "Todos los mercados: modelo elegido frente a `liga`, con bins por cuantiles de la "
               "probabilidad predicha (10 bins; se fusionan si hay menos de 20 partidos por bin). "
               "Una buena calibración tiene `p media` ≈ `frecuencia`.", ""]
    if ruta_figuras is not None:
        Path(ruta_figuras).mkdir(parents=True, exist_ok=True)
    for mk, elegido, d in figuras:
        series = {f"{elegido} (elegido)" if elegido != ref else ref:
                  calibracion_cuantiles(d["p"][elegido], d["y"])}
        if elegido != ref:
            series[ref] = calibracion_cuantiles(d["p"][ref], d["y"])
        res_md += [f"### {mk}", ""]
        if ruta_figuras is not None:
            (Path(ruta_figuras) / f"{mk}.svg").write_text(curva_svg(series, mk), encoding="utf-8")
            res_md += [f"![curva de calibración {mk}](calibracion/{mk}.svg)", ""]
        nombres = list(series)
        tablas = list(series.values())
        enc = ["Bin", "n"] + [c for nm in nombres for c in (f"p media `{nm}`", f"frecuencia `{nm}`")]
        filas_c = []
        for i in range(len(tablas[0])):
            fila = [str(i + 1), str(int(tablas[0].n.iloc[i]))]
            for t in tablas:
                fila += [_f(t.p_media.iloc[i]), _f(t.frecuencia.iloc[i])]
            filas_c.append(fila)
        res_md += _tabla(enc, filas_c) + [""]

    # ---- Conclusiones
    res_md += ["## Conclusiones", ""]
    todos = [(o, *x) for o, v in resumen.items() for x in v]
    total = len(todos)
    mej1 = [t for t in todos if t[3] == "mejora significativa"]
    gana_ref = [t for t in todos if t[3] == SIN_MEJORA]
    peor = [t for t in todos if t[3] == "peor"]
    res_md.append(
        f"- De {total} mercados, el modelo elegido mejora de forma significativa a `{ref}` en "
        f"{len(mej1)}, es significativamente peor en {len(peor)}, no hay diferencia significativa "
        f"en {total - len(mej1) - len(peor) - len(gana_ref)} y en {len(gana_ref)} gana una "
        "referencia (sin mejora).")
    if ref2:
        sobreviven = [t for t in mej1 if t[4] == "mejora significativa"]
        solo_localia = [t for t in mej1 if t[4] != "mejora significativa"]
        res_md.append(
            f"- Contra la referencia más exigente `{ref2}`: sobreviven {len(sobreviven)} de las "
            f"{len(mej1)} mejoras frente a `{ref}`"
            + (": " + ", ".join(f"`{t[1]}`" for t in sobreviven) if sobreviven else "")
            + ". Las otras "
            + (f"{len(solo_localia)} (" + ", ".join(f"`{t[1]}`" for t in solo_localia) + ") "
               if solo_localia else "0 ")
            + "se explican por la localía (o no son distinguibles de ella).")
    for o in objs:
        v = resumen[o]
        if not v:
            continue
        mej = [mk for mk, _, v1, _, _ in v if v1 == "mejora significativa"]
        sd = [mk for mk, _, v1, _, _ in v if v1 == "sin diferencia significativa"]
        gr = [mk for mk, _, v1, _, _ in v if v1 == SIN_MEJORA]
        pe = [mk for mk, _, v1, _, _ in v if v1 == "peor"]
        partes = []
        if mej:
            partes.append("mejora en " + ", ".join(f"`{x}`" for x in mej))
        if sd:
            partes.append("sin mejora demostrada en " + ", ".join(f"`{x}`" for x in sd))
        if gr:
            partes.append("gana la referencia en " + ", ".join(f"`{x}`" for x in gr))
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
        res_md.append("- Valor esperado del conteo por equipo (bootstrap de partidos): "
                      + "; ".join(res_conteo) + ".")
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


def cargar_datos(db_supabase) -> dict[str, pd.DataFrame]:
    """Lee de Supabase las tablas del modelo y convierte las columnas numéricas."""
    def num(df, cols):
        for c in cols:
            if c in df.columns:
                df[c] = pd.to_numeric(df[c], errors="coerce")
        return df

    return {
        "partidos": num(db_supabase.leer("partidos"),
                        ["temporada", "goles_local", "goles_visita", "neutral"]),
        "eventos": num(db_supabase.leer("eventos_partido"), ["temporada", "minuto"]),
        "estadisticas": num(db_supabase.leer("estadisticas_equipo_partido"),
                            ["temporada", "corners", "tiros_al_arco", "faltas"]),
        "calendario": num(db_supabase.leer("fbref_calendario"), ["temporada"]),
        "dc": num(db_supabase.leer("pronosticos_backtest"), ["temporada"]),
    }


def correr_walk_forward(X: pd.DataFrame, temporadas=(2025, 2026), reentrenar_cada: int = 7,
                        verbose: bool = True) -> dict[str, pd.DataFrame]:
    """Walk-forward de los cuatro modelos (liga, liga_condicion, poisson, gbm) por objetivo."""
    from modelo.modelos import ModeloGBM, ModeloLiga, ModeloLigaCondicion, ModeloPoisson
    preds = {}
    for o in OBJETIVOS:
        inst = {"liga": ModeloLiga(o), "liga_condicion": ModeloLigaCondicion(o),
                "poisson": ModeloPoisson(o, alpha=1.0), "gbm": ModeloGBM(o, random_state=0)}
        t1 = time.time()
        preds[o] = walk_forward(X, o, inst, temporadas=temporadas, reentrenar_cada=reentrenar_cada)
        if verbose:
            print(f"walk-forward {o}: {len(preds[o])} filas en {time.time() - t1:.0f} s")
    return preds


def main() -> None:
    """Descarga datos de Supabase, corre el walk-forward y escribe ``docs/modelo/validacion.md``."""
    t0 = time.time()
    raiz = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(raiz / "supabase"))
    import db_supabase

    from modelo.variables import construir_variables, filas_equipo_partido

    d = cargar_datos(db_supabase)
    dc = d["dc"]
    print(f"datos leídos en {time.time() - t0:.0f} s: partidos={len(d['partidos'])}, "
          f"eventos={len(d['eventos'])}, estadisticas={len(d['estadisticas'])}, "
          f"calendario={len(d['calendario'])}, dc={len(dc)}")

    filas = filas_equipo_partido(d["partidos"], d["estadisticas"], d["eventos"], d["calendario"],
                                 liga="CHI")
    X = construir_variables(filas)
    temporadas = (2025, 2026)
    preds = correr_walk_forward(X, temporadas)

    informe_md = informe(preds, n_boot=2000, semilla=0, referencia_dc=dc,
                         ruta_figuras=RUTA_INFORME.parent / "calibracion",
                         notas=[f"Temporadas de prueba: {temporadas[0]}–{temporadas[-1]}; "
                                "liga CHI; variables v1 (`modelo.variables`)."])
    RUTA_INFORME.parent.mkdir(parents=True, exist_ok=True)
    RUTA_INFORME.write_text(informe_md, encoding="utf-8")
    print(f"informe escrito en {RUTA_INFORME} ({time.time() - t0:.0f} s en total)")
    for linea in informe_md.splitlines():
        if linea.startswith("- ") and ("De " in linea[:6] or "Contra la referencia" in linea
                                       or linea.startswith("- **")):
            print(linea)


if __name__ == "__main__":
    main()
