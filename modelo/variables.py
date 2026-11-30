"""Variables del modelo (M1, specs S3-S5): una fila por equipo y partido, solo con pasado.

Módulo puro: pandas y numpy, sin Streamlit, sin red y sin lectura de archivos.
Ninguna función modifica sus argumentos.

Regla anti-fuga
---------------
Las variables de un partido con fecha ``d`` se calculan SOLO con filas de partidos con
fecha estrictamente anterior a ``d``. Nunca se usa el propio partido, ni otros partidos
del mismo día, ni partidos posteriores. Por eso ``construir_variables`` recorre las
fechas únicas en orden: para cada fecha calcula todo con el estado acumulado de las
fechas anteriores y recién después agrega los partidos de esa fecha al estado. Así dos
partidos del mismo día nunca se ven entre sí.

Los partidos adjudicados en mesa (``fin_partido == "ADJ"``) no se jugaron: no generan
filas y por lo tanto tampoco entran al historial ni al promedio de la liga.

Cada variable de equipo es un promedio ponderado por recencia (peso
``0.5 ** (edad / vida_media)``, edad 0 = partido previo más reciente con dato) encogido
hacia el promedio de la liga anterior a ``d`` con ``k_shrink`` partidos ficticios.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

VERSION = "v1"

IDENTIFICADORES = ["temporada", "fecha", "local", "visita", "equipo", "rival", "arbitro"]
OBJETIVOS = ["goles", "goles_rival", "tarjetas", "tarjetas_rival", "corners", "corners_rival",
             "tiros_arco", "tiros_arco_rival", "faltas", "faltas_rival"]

TIPOS_TARJETA = ("amarilla", "segunda_amarilla", "roja")

# variable -> (columna objetivo, usa condición local/visita)
_BASE = {
    "gf_ewm": ("goles", False),
    "gc_ewm": ("goles_rival", False),
    "gf_cond_ewm": ("goles", True),
    "gc_cond_ewm": ("goles_rival", True),
    "tarj_ewm": ("tarjetas", False),
    "tarj_rival_ewm": ("tarjetas_rival", False),
    "corners_ewm": ("corners", False),
    "corners_rival_ewm": ("corners_rival", False),
    "arco_ewm": ("tiros_arco", False),
    "arco_rival_ewm": ("tiros_arco_rival", False),
    "faltas_ewm": ("faltas", False),
    "faltas_rival_ewm": ("faltas_rival", False),
}
BASE = list(_BASE)

_NOMBRE_OBJ = {
    "goles": "goles a favor", "goles_rival": "goles en contra",
    "tarjetas": "tarjetas propias", "tarjetas_rival": "tarjetas del rival",
    "corners": "córners a favor", "corners_rival": "córners en contra",
    "tiros_arco": "tiros al arco a favor", "tiros_arco_rival": "tiros al arco en contra",
    "faltas": "faltas cometidas", "faltas_rival": "faltas recibidas",
}
_FUENTE_OBJ = {
    "goles": "partidos.goles_local / goles_visita",
    "goles_rival": "partidos.goles_local / goles_visita",
    "tarjetas": "eventos.tipo (amarilla, segunda_amarilla, roja) por equipo",
    "tarjetas_rival": "eventos.tipo (amarilla, segunda_amarilla, roja) del rival",
    "corners": "estadisticas.corners", "corners_rival": "estadisticas.corners del rival",
    "tiros_arco": "estadisticas_equipo_partido.tiros_al_arco",
    "tiros_arco_rival": "estadisticas_equipo_partido.tiros_al_arco del rival",
    "faltas": "estadisticas.faltas", "faltas_rival": "estadisticas.faltas del rival",
}

_SHRINK = ("Promedio con pesos 0.5 ** (edad / vida_media) (edad 0 = partido previo más reciente "
           "con dato; vida media en partidos, por defecto 5) encogido hacia el promedio de la liga "
           "anterior a la fecha d con k_shrink partidos ficticios (por defecto 5): "
           "(suma(peso*x) + k_shrink*liga) / (suma(peso) + k_shrink).")
_FALT_EWM = ("Las filas previas sin dato (NaN) no cuentan ni como cero ni en la edad. Sin "
             "historial con dato el valor es el promedio de la liga anterior a d; si la liga "
             "tampoco tiene datos, queda NaN.")


def _construir_diccionario() -> dict[str, dict]:
    d: dict[str, dict] = {}
    for nombre, (obj, cond) in _BASE.items():
        extra = (" Usa solo partidos previos del equipo con la misma condición (de local o de "
                 "visita) que el partido a pronosticar; encoge hacia el promedio de la liga "
                 "general, no el condicional." if cond else "")
        d[nombre] = {
            "definicion": f"{_NOMBRE_OBJ[obj].capitalize()} del equipo. {_SHRINK}{extra}",
            "fuente": _FUENTE_OBJ[obj],
            "momento": "antes del partido",
            "faltantes": _FALT_EWM,
        }
    for nombre in BASE:
        d["riv_" + nombre] = {
            "definicion": (f"La variable {nombre} del rival, calculada sobre el historial propio "
                           "del rival (con su propia condición de local o visita) y estrictamente "
                           "antes de la fecha del partido."),
            "fuente": d[nombre]["fuente"],
            "momento": "antes del partido",
            "faltantes": _FALT_EWM,
        }
    d["es_local"] = {
        "definicion": "1 si el equipo es el local nominal del partido, 0 si es la visita.",
        "fuente": "partidos.local / visita", "momento": "antes del partido",
        "faltantes": "Sin faltantes: se conoce al publicarse el fixture.",
    }
    d["neutral"] = {
        "definicion": "1 si el partido se juega en cancha neutral, 0 si no.",
        "fuente": "partidos.neutral", "momento": "antes del partido",
        "faltantes": "Un valor faltante se trata como 0 (cancha no neutral).",
    }
    d["dias_descanso"] = {
        "definicion": "Días corridos entre la fecha del partido y el último partido previo del equipo.",
        "fuente": "partidos.fecha", "momento": "antes del partido",
        "faltantes": "NaN si el equipo no tiene partidos previos (sin_historial = 1).",
    }
    d["n_previos_temporada"] = {
        "definicion": "Cantidad de partidos previos del equipo en la misma temporada (fecha < d).",
        "fuente": "partidos.temporada, partidos.fecha", "momento": "antes del partido",
        "faltantes": "Sin faltantes: 0 al comienzo de la temporada.",
    }
    for nombre, obj, que in [("liga_goles_pp", "goles", "goles"),
                             ("liga_tarjetas_pp", "tarjetas", "tarjetas"),
                             ("liga_corners_pp", "corners", "córners")]:
        d[nombre] = {
            "definicion": (f"Promedio de {que} por equipo y partido en todas las filas "
                           "equipo-partido con fecha estrictamente anterior a d."),
            "fuente": _FUENTE_OBJ[obj], "momento": "antes del partido",
            "faltantes": ("Las filas sin dato no cuentan. NaN si aún no hay ninguna fila previa "
                          "con dato (por ejemplo, tarjetas y córners antes de 2024)."),
        }
    d["arbitro_tarjetas"] = {
        "definicion": ("Tarjetas por equipo y partido en partidos previos del árbitro designado, "
                       "encogidas hacia liga_tarjetas_pp con k_shrink partidos ficticios: "
                       "(suma(tarjetas previas del árbitro) + k_shrink*liga_tarjetas_pp) / "
                       "(n_previos + k_shrink). Sin ponderación por recencia."),
        "fuente": "calendario.arbitro; eventos.tipo (amarilla, segunda_amarilla, roja)",
        "momento": "antes del partido",
        "faltantes": ("Sin árbitro designado, o sin partidos previos del árbitro, toma el valor "
                      "de liga_tarjetas_pp. Las filas previas sin dato de tarjetas no cuentan."),
    }
    d["sin_historial"] = {
        "definicion": ("1 si el equipo no tiene partidos previos (fecha < d); en ese caso las "
                       "variables del equipo toman el promedio de la liga."),
        "fuente": "partidos.fecha", "momento": "antes del partido",
        "faltantes": "Sin faltantes.",
    }
    return d


DICCIONARIO: dict[str, dict] = _construir_diccionario()

EXCLUIDAS: dict[str, str] = {
    "clima": ("Los datos de clima son observados después del partido, no pronosticados; usarlos "
              "filtraría información que no se tiene antes del partido."),
    "alineaciones": ("Las alineaciones no se conocen con suficiente anticipación; se publican "
                     "poco antes del partido y no hay histórico de alineaciones anunciadas."),
    "historial directo": ("El historial directo entre ambos equipos tiene muestra muy chica "
                          "(pocos partidos por pareja) y aporta más ruido que señal."),
}


# ------------------------------------------------------------------ filas por equipo y partido


def filas_equipo_partido(partidos: pd.DataFrame, estadisticas: pd.DataFrame | None = None,
                         eventos: pd.DataFrame | None = None,
                         calendario: pd.DataFrame | None = None, liga: str | None = "CHI") -> pd.DataFrame:
    """Una fila por (partido no ADJ, equipo) con identificadores y objetivos; ver el contrato.

    Desde el 30-11-2026 la base guarda varias ligas (columna ``liga``). Si una tabla trae esa
    columna, se usan solo las filas de ``liga`` (por defecto Chile); ``liga=None`` no filtra.
    """
    def _de_liga(df):
        if df is None or liga is None or "liga" not in df.columns:
            return df
        return df[df["liga"] == liga]
    partidos, estadisticas, eventos, calendario = (_de_liga(d) for d in (partidos, estadisticas, eventos, calendario))
    p = partidos[partidos["fin_partido"] != "ADJ"].copy().reset_index(drop=True)
    p["fecha"] = pd.to_datetime(p["fecha"])
    p["neutral"] = pd.to_numeric(p["neutral"], errors="coerce").fillna(0).astype(int) \
        if "neutral" in p.columns else 0
    claves = ["temporada", "local", "visita"]

    arb = pd.Series([None] * len(p), dtype=object)
    if calendario is not None and len(calendario):
        cal = calendario[claves + ["arbitro"]].drop_duplicates(claves)
        arb = p[claves].merge(cal, on=claves, how="left")["arbitro"].astype(object)
    p["arbitro"] = arb.to_numpy()

    out = []
    for es_local in (1, 0):
        f = pd.DataFrame({
            "temporada": p["temporada"], "fecha": p["fecha"],
            "local": p["local"], "visita": p["visita"],
            "equipo": p["local"] if es_local else p["visita"],
            "rival": p["visita"] if es_local else p["local"],
            "es_local": es_local, "neutral": p["neutral"], "arbitro": p["arbitro"],
            "goles": (p["goles_local"] if es_local else p["goles_visita"]).astype(float),
            "goles_rival": (p["goles_visita"] if es_local else p["goles_local"]).astype(float),
        })
        out.append(f)
    f = pd.concat(out, ignore_index=True)

    # Estadísticas por equipo y su contraparte (rival) en el mismo partido.
    cols_est = {"corners": "corners", "tiros_arco": "tiros_arco", "faltas": "faltas"}
    clave_eq = claves + ["equipo"]
    clave_riv = claves + ["rival"]
    if estadisticas is not None and len(estadisticas):
        # La tabla real (estadisticas_equipo_partido) llama a la columna «tiros_al_arco».
        est = estadisticas.rename(columns={"tiros_al_arco": "tiros_arco"})
        est = est[clave_eq + list(cols_est)].drop_duplicates(clave_eq)
        for c in cols_est:
            est[c] = pd.to_numeric(est[c], errors="coerce")
        propios = f[clave_eq].merge(est, on=clave_eq, how="left")
        est_r = est.rename(columns={"equipo": "rival"})
        rivales = f[clave_riv].merge(est_r, on=clave_riv, how="left")
        for c in cols_est:
            f[c] = propios[c].to_numpy(dtype=float)
            f[c + "_rival"] = rivales[c].to_numpy(dtype=float)
    else:
        for c in cols_est:
            f[c] = np.nan
            f[c + "_rival"] = np.nan

    # Tarjetas desde eventos; partido sin ningún evento => NaN (no cero).
    if eventos is not None and len(eventos):
        con_eventos = eventos[claves].drop_duplicates().assign(_hay=True)
        cuenta = (eventos[eventos["tipo"].isin(TIPOS_TARJETA)]
                  .groupby(clave_eq).size().rename("_n").reset_index())
        hay = f[claves].merge(con_eventos, on=claves, how="left")["_hay"].fillna(False).astype(bool)
        propias = f[clave_eq].merge(cuenta, on=clave_eq, how="left")["_n"].fillna(0)
        cuenta_r = cuenta.rename(columns={"equipo": "rival"})
        de_rival = f[clave_riv].merge(cuenta_r, on=clave_riv, how="left")["_n"].fillna(0)
        f["tarjetas"] = np.where(hay.to_numpy(), propias.to_numpy(dtype=float), np.nan)
        f["tarjetas_rival"] = np.where(hay.to_numpy(), de_rival.to_numpy(dtype=float), np.nan)
    else:
        f["tarjetas"] = np.nan
        f["tarjetas_rival"] = np.nan

    f = f.sort_values(["fecha", "local", "equipo"], kind="mergesort").reset_index(drop=True)
    return f[IDENTIFICADORES + ["es_local", "neutral"] + OBJETIVOS]


# ------------------------------------------------------------------ variables


def _ewm_encogido(valores: list[float], liga: float, vida_media: float, k: float) -> float:
    """Promedio ponderado por recencia encogido a ``liga``; ``valores`` en orden cronológico."""
    x = np.asarray([v for v in valores if not np.isnan(v)], dtype=float)
    if len(x) == 0:
        return liga
    w = 0.5 ** (np.arange(len(x))[::-1] / vida_media)
    return float((np.sum(w * x) + k * liga) / (np.sum(w) + k))


def construir_variables(filas: pd.DataFrame, vida_media: float = 5, k_shrink: float = 5) -> pd.DataFrame:
    """Agrega a ``filas`` las variables de ``DICCIONARIO``, usando solo fechas anteriores."""
    f = filas.sort_values(["fecha", "local", "equipo"], kind="mergesort").reset_index(drop=True)
    n = len(f)
    res = {c: np.full(n, np.nan) for c in BASE}
    res.update({c: np.full(n, np.nan) for c in
                ["dias_descanso", "liga_goles_pp", "liga_tarjetas_pp", "liga_corners_pp",
                 "arbitro_tarjetas"]})
    n_prev_temp = np.zeros(n, dtype=int)
    sin_hist = np.zeros(n, dtype=int)

    obj_vals = {o: f[o].to_numpy(dtype=float) for o in OBJETIVOS}
    fechas = f["fecha"].to_numpy()
    equipos = f["equipo"].to_numpy()
    es_local = f["es_local"].to_numpy()
    temporadas = f["temporada"].to_numpy()
    arbitros = f["arbitro"].to_numpy()

    # Estado acumulado solo de fechas ya procesadas (estrictamente anteriores).
    liga_suma = {o: 0.0 for o in OBJETIVOS}
    liga_n = {o: 0 for o in OBJETIVOS}
    hist: dict = {}              # equipo -> lista de posiciones de filas previas
    arb_estado: dict = {}        # árbitro -> [suma de tarjetas, n con dato]

    def liga(o):
        return liga_suma[o] / liga_n[o] if liga_n[o] else np.nan

    bordes = np.flatnonzero(np.r_[True, fechas[1:] != fechas[:-1], True])
    for ini, fin in zip(bordes[:-1], bordes[1:]):
        dia = range(ini, fin)
        ligas = {o: liga(o) for o in OBJETIVOS}
        for i in dia:
            previas = hist.get(equipos[i], [])
            sin_hist[i] = int(len(previas) == 0)
            for nombre, (obj, cond) in _BASE.items():
                pos = [j for j in previas if es_local[j] == es_local[i]] if cond else previas
                res[nombre][i] = _ewm_encogido([obj_vals[obj][j] for j in pos],
                                               ligas[obj], vida_media, k_shrink)
            if previas:
                res["dias_descanso"][i] = (fechas[i] - fechas[previas[-1]]) / np.timedelta64(1, "D")
            n_prev_temp[i] = sum(1 for j in previas if temporadas[j] == temporadas[i])
            res["liga_goles_pp"][i] = ligas["goles"]
            res["liga_tarjetas_pp"][i] = ligas["tarjetas"]
            res["liga_corners_pp"][i] = ligas["corners"]
            a = arbitros[i]
            if a is None or (isinstance(a, float) and np.isnan(a)) or a is pd.NA or a not in arb_estado:
                res["arbitro_tarjetas"][i] = ligas["tarjetas"]
            else:
                s, m = arb_estado[a]
                res["arbitro_tarjetas"][i] = (s + k_shrink * ligas["tarjetas"]) / (m + k_shrink)
        # Recién ahora el día entra al estado: los partidos del mismo día no se ven entre sí.
        for i in dia:
            hist.setdefault(equipos[i], []).append(i)
            for o in OBJETIVOS:
                v = obj_vals[o][i]
                if not np.isnan(v):
                    liga_suma[o] += v
                    liga_n[o] += 1
            a = arbitros[i]
            t = obj_vals["tarjetas"][i]
            if a is not None and not (isinstance(a, float) and np.isnan(a)) and a is not pd.NA:
                if not np.isnan(t):
                    e = arb_estado.setdefault(a, [0.0, 0])
                    e[0] += t
                    e[1] += 1

    out = f.copy()
    for c in BASE:
        out[c] = res[c]
    # Variables del rival: la misma variable calculada en la fila del rival en ese partido.
    prop = f[["fecha", "local", "visita", "equipo"]].copy()
    for c in BASE:
        prop[c] = res[c]
    prop = prop.rename(columns={"equipo": "rival"}).rename(columns={c: "riv_" + c for c in BASE})
    unido = f[["fecha", "local", "visita", "rival"]].merge(
        prop, on=["fecha", "local", "visita", "rival"], how="left")
    for c in BASE:
        out["riv_" + c] = unido["riv_" + c].to_numpy()
    out["dias_descanso"] = res["dias_descanso"]
    out["n_previos_temporada"] = n_prev_temp
    for c in ["liga_goles_pp", "liga_tarjetas_pp", "liga_corners_pp", "arbitro_tarjetas"]:
        out[c] = res[c]
    out["sin_historial"] = sin_hist
    cols = IDENTIFICADORES + ["es_local", "neutral"] + OBJETIVOS
    resto = [c for c in out.columns if c not in cols]
    return out[cols + resto]
