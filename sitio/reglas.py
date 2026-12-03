"""Reglas puras del sitio (sin pandas ni plantillas): qué número va en grande y cómo se enlazan las fechas.

Todo lo que decide qué ve el lector vive aquí para poder probarlo aparte.
"""
from __future__ import annotations

LINEA_TITULAR = 4.5
OBJETIVO_TITULAR = "corners"


def _es_mercado_de_equipo(f: dict) -> bool:
    return f["lado"] in ("local", "visita")


def _con_prob(f: dict) -> bool:
    return f.get("prob") is not None and f["prob"] == f["prob"]


def _linea(f: dict) -> float:
    return float(f["slug"].split("_")[-1])


def corners_titular(filas: dict[str, dict], local: str, visita: str) -> dict | None:
    """Número grande de córners de una previa. ``filas``: slug -> fila de mercado (con ``slug``, ``lado``,
    ``prob`` en 0–1 y ``confiable``).

    Regla, en este orden:

    1. La línea **4,5**: el mercado confiable «más de 4,5 córners» del local o de la visita, el de mayor
       probabilidad del modelo.
    2. Si ningún equipo tiene mercado 4,5 confiable: el mercado de córners confiable de mayor probabilidad
       (de otra línea, o el del partido completo).
    3. Si no hay ningún mercado de córners confiable: el 4,5 de mayor probabilidad, **sin** insignia
       confiable (se muestra como Orientativo).

    Siempre se usa la probabilidad del modelo, nunca la frecuencia de la temporada. Devuelve ``None`` si el
    partido no tiene pronóstico de córners. El resultado trae ``regla`` (``"4,5"``, ``"otra_linea"`` o
    ``"orientativo"``), el equipo (``None`` si el mercado es del partido completo), el lado y la línea.
    """
    corners = [f for f in filas.values() if f["slug"].startswith(OBJETIVO_TITULAR) and _con_prob(f)]
    if not corners:
        return None
    de_4_5 = [f for f in corners if _es_mercado_de_equipo(f) and _linea(f) == LINEA_TITULAR]
    elegido, regla = None, None
    confiables_4_5 = [f for f in de_4_5 if f["confiable"]]
    if confiables_4_5:
        elegido, regla = max(confiables_4_5, key=lambda f: f["prob"]), "4,5"
    else:
        otros = [f for f in corners if f["confiable"]]
        if otros:
            elegido, regla = max(otros, key=lambda f: f["prob"]), "otra_linea"
        elif de_4_5:
            elegido, regla = max(de_4_5, key=lambda f: f["prob"]), "orientativo"
        else:
            return None
    lado = elegido["lado"]
    equipo = local if lado == "local" else visita if lado == "visita" else None
    rival = None
    if lado in ("local", "visita"):
        otro = "visita" if lado == "local" else "local"
        rival = next((f for f in de_4_5 if f["lado"] == otro), None)
    return {"slug": elegido["slug"], "lado": lado, "equipo": equipo, "linea": _linea(elegido),
            "prob": elegido["prob"], "confiable": bool(elegido["confiable"]) and regla != "orientativo",
            "regla": regla, "prob_rival": None if rival is None else rival["prob"],
            "frec": elegido.get("frec_local") if lado == "local" else elegido.get("frec_visita"),
            "liga": elegido.get("liga")}


def fechas_vecinas(jornadas: list[int], actual: int) -> tuple[int | None, int | None]:
    """Fecha anterior y siguiente que **tienen página**, dado el conjunto de jornadas publicadas.

    No inventa fechas: si ``actual - 1`` no tiene página, la anterior es la mayor publicada que sea menor
    (o ``None``); lo mismo hacia adelante.
    """
    publicadas = sorted(set(jornadas))
    antes = [j for j in publicadas if j < actual]
    despues = [j for j in publicadas if j > actual]
    return (antes[-1] if antes else None), (despues[0] if despues else None)


def es_muestra_baja(partidos: int, minimo: int) -> bool:
    return partidos < minimo


def frase_frecuencia(equipo: str, linea: float, frec_pct: float | None, temporada: int,
                     unidad: str = "córners") -> str | None:
    """Texto de apoyo rotulado: «En 2026, Colo-Colo superó 4,5 córners en 69 % de sus partidos». ``None`` si no hay dato.
    Es solo contexto: el número principal siempre es la probabilidad del modelo."""
    if frec_pct is None or frec_pct != frec_pct:
        return None
    lin = f"{linea:.1f}".replace(".", ",")
    pct = f"{frec_pct:.0f}".replace(".", ",") + " %"
    return f"En {temporada}, {equipo} superó {lin} {unidad} en {pct} de sus partidos"


def _pct0(v: float) -> str:
    return f"{v * 100:.0f}".replace(".", ",") + " %"


def nota_calibracion(bins: list[dict], confiable: bool) -> str:
    """Lectura honesta de una curva de calibración, calculada de los propios tramos (``p``, ``freq``, ``n`` en 0–1).

    Muestra el tramo donde más se equivocó el modelo y, si dijo casi siempre lo mismo, avisa que sin variación no
    hay señal. No inventa nada: todo sale de los tramos.
    """
    if not bins:
        return ""
    peor = max(bins, key=lambda b: abs(b["p"] - b["freq"]))
    partes = [f"Cada punto agrupa unos {round(sum(b['n'] for b in bins) / len(bins))} partidos."]
    partes.append(f"Mayor desvío: en el tramo donde dijo {_pct0(peor['p'])}, pasó {_pct0(peor['freq'])} "
                  f"({int(peor['n'])} partidos); con tan pocos partidos por tramo el azar mueve varios puntos.")
    p_min, p_max = min(b["p"] for b in bins), max(b["p"] for b in bins)
    f_min, f_max = min(b["freq"] for b in bins), max(b["freq"] for b in bins)
    if p_max - p_min < 0.12:
        partes.append(f"Dijo casi siempre lo mismo (entre {_pct0(p_min)} y {_pct0(p_max)}) y lo que pasó varió entre "
                      f"{_pct0(f_min)} y {_pct0(f_max)}: sin variación en lo que dice, el mercado no distingue partidos.")
    elif confiable:
        partes.append("Mejor que el promedio no significa que vaya a acertar: la tendencia sube con la probabilidad, pero no cada punto.")
    return " ".join(partes)
