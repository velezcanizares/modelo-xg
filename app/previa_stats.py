"""Cálculos de la previa de un partido (E7, S27 y S28 de odd/tasks/app-estadisticas.md).

Módulo puro: solo pandas, sin Streamlit ni red. Ninguna función modifica sus argumentos.
Reutiliza ``estadisticas`` (``preparar``, ``mapa_minutos``, ``pct_mas_de``…), ``equipos_stats``
(``ficha_goles``, ``ficha_lineas``, ``forma_reciente``, ``arbitros``, ``kpis_liga``, ``tablero``) y
``modelo_app`` (etiquetas, orden de los mercados y regla de «mejor que el promedio»).

Definiciones:
- Partidos por jugar: filas del calendario sin marcador y con fecha desde hoy. La próxima jornada es la
  del primero por fecha y hora; si el calendario no trae jornada, los 7 días desde ese primer partido.
- Todo se calcula sobre la temporada del partido (la «temporada en curso»), sin partidos ADJ.
- Frecuencia de un mercado del partido: % de los partidos del equipo en la temporada que pasaron la línea
  (total del partido). En los mercados por equipo, lo propio del equipo y solo del lado que corresponde.
- Liga: en los mercados del partido, % de los partidos de la liga; en los por equipo, % de las filas de
  equipo (promedio por equipo).
- «Menos de» = 1 − probabilidad del modelo. «Mejor que el promedio» = supera a las dos referencias en ``validacion_ml``.
- Cara a cara: partidos entre los dos equipos desde 2020, en cualquier cancha.
- Pocos datos: menos de 5 partidos en la temporada o no jugó la temporada anterior de la liga.
- Vista de la fecha (S29): los partidos de la próxima jornada en tarjetas agrupadas por día en hora de
  Chile. ``fbref_calendario`` guarda fecha y hora en la hora local de la liga (FBref en Chile y
  ``bajar_espn.py``, que convierte el instante UTC de ESPN a la zona de ``bajar_espn.LIGAS``). La hora de
  Chile se obtiene ubicando fecha + hora en la zona de la liga y convirtiéndola a America/Santiago, igual
  que ``modelo_app.hora_chile`` (conversión con la base de zonas horarias, con horario de verano). Chile
  queda igual; el día de la tarjeta es el día en Chile (puede cambiar al cruzar la medianoche).
"""
from __future__ import annotations

import pandas as pd

import equipos_stats as eqs
import estadisticas as est
import modelo_app as ma

SIN_PARTIDOS = "No hay partidos por jugar en esta liga"
POR_CONFIRMAR = "Por confirmar"
AVISO_SIN_PRONOSTICO = ("Sin pronóstico del modelo para este partido: las conclusiones salen solo de las "
                        "frecuencias reales de la temporada.")
PARTIDOS_MINIMOS = 5
DESDE_CARA_A_CARA = 2020
LINEA_TARJETAS_ARBITRO = 4.5
MUESTRA_MINIMA_ARBITRO = eqs.MUESTRA_MINIMA_ARBITRO
DIAS_SIN_JORNADA = 7
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]
PREGUNTAS = [  # (ancla, pregunta, texto corto del índice)
    ("q-goles", "¿Habrá más de 2,5 goles?", "¿Más de 2,5 goles?"),
    ("q-ambos", "¿Ambos marcan?", "¿Ambos marcan?"),
    ("q-minutos", "¿En qué minutos suelen caer los goles?", "¿Cuándo caen los goles?"),
    ("q-corners", "¿Cuántos córners habrá?", "¿Cuántos córners?"),
    ("q-tarjetas", "¿Cuántas tarjetas habrá?", "¿Cuántas tarjetas?"),
    ("q-forma", "¿Cómo llegan los dos equipos?", "¿Cómo llegan?"),
    ("q-h2h", "¿Qué dice el cara a cara?", "¿Qué dice el cara a cara?"),
    ("q-mercados", "¿Qué dice el modelo en todos los mercados?", "Todos los mercados"),
]
CONFIABLE, ORIENTATIVO, DATOS_REALES = "↑ Mejor que el promedio", "≈ Orientativo", "● Datos reales"
CONFIABLE_EN_PARTE = "◐ En parte mejor que el promedio"
CIERRE_CONFIABLE = "Mejor que el promedio: este mercado superó a las referencias en la validación."
CIERRE_ORIENTATIVO = "Solo orientativo: este mercado no superó a las referencias en la validación."
CIERRE_CONFIABLES = "Mejor que el promedio: estos mercados superaron a las referencias en la validación."
CIERRE_ORIENTATIVOS = "Solo orientativo: estos mercados no superaron a las referencias en la validación."
SIN_MODELO = "Sin pronóstico del modelo."
COLUMNAS_PARTIDO = ["temporada", "jornada", "fecha", "hora", "local", "visita", "estadio", "arbitro", "etiqueta"]
ZONA_CHILE = "America/Santiago"
# Zona horaria de cada liga: la misma de ``bajar_espn.LIGAS`` (una prueba vigila que coincidan; la app se
# despliega sin ese script).
ZONAS_LIGA = {"ARG": "America/Argentina/Buenos_Aires", "BRA": "America/Sao_Paulo", "ENG": "Europe/London",
              "ESP": "Europe/Madrid", "ITA": "Europe/Rome", "GER": "Europe/Berlin", "FRA": "Europe/Paris",
              "CHI": ZONA_CHILE}
SIN_PRONOSTICO = "Sin pronóstico"
MAS_2_5 = "goles_mas_2.5"


# ---------------------------------------------------------------- formato
def pct(v) -> str:
    """57.14 -> «57,1 %»; «—» si falta."""
    return "—" if v is None or v != v else f"{est.fmt_num(v, 1)} %"


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def _vacio(v) -> bool:
    return v is None or (isinstance(v, float) and v != v) or (not isinstance(v, str) and pd.isna(v)) \
        or str(v).strip() == ""


def fecha_larga(fecha) -> str:
    """2026-03-14 -> «sábado 14 de marzo de 2026»."""
    f = pd.Timestamp(fecha)
    return f"{DIAS[f.weekday()]} {f.day} de {MESES[f.month - 1]} de {f.year}"


def etiqueta_partido(local: str, visita: str, fecha, hora) -> str:
    """«Alfa – Beta · sáb 14-03 · 18:00» (sin hora, sin la última parte)."""
    f = pd.Timestamp(fecha)
    txt = f"{local} – {visita} · {DIAS[f.weekday()][:3]} {f:%d-%m}"
    return txt if _vacio(hora) else f"{txt} · {hora}"


# ---------------------------------------------------------------- selector y encabezado
def por_jugar(calendario: pd.DataFrame, hoy) -> pd.DataFrame:
    """Partidos sin marcador con fecha desde ``hoy``, por fecha, hora y local."""
    if len(calendario) == 0:
        return pd.DataFrame(columns=COLUMNAS_PARTIDO)
    cal = calendario.copy()
    for c in ("hora", "estadio", "arbitro", "marcador", "wk"):
        if c not in cal:
            cal[c] = None
    cal["fecha"] = pd.to_datetime(cal["fecha"], errors="coerce")
    sin_marcador = cal["marcador"].isna() | (cal["marcador"].astype(str).str.strip() == "")
    sel = cal[sin_marcador & cal["fecha"].notna() & (cal["fecha"] >= pd.Timestamp(hoy).normalize())].copy()
    sel["jornada"] = pd.to_numeric(sel["wk"], errors="coerce").astype("Int64")
    sel["_hora"] = sel["hora"].fillna("").astype(str)
    sel = sel.sort_values(["fecha", "_hora", "local"], kind="stable")
    sel["etiqueta"] = [etiqueta_partido(l, v, f, h) for l, v, f, h in
                       zip(sel["local"], sel["visita"], sel["fecha"], sel["hora"])]
    return sel[COLUMNAS_PARTIDO].reset_index(drop=True)


def proxima_jornada(calendario: pd.DataFrame, hoy) -> pd.DataFrame:
    """Partidos por jugar de la próxima jornada (la del primero por fecha y hora). Vacío si no hay."""
    sel = por_jugar(calendario, hoy)
    if len(sel) == 0:
        return sel
    primero = sel.iloc[0]
    if pd.notna(primero["jornada"]):
        sel = sel[(sel["temporada"] == primero["temporada"]) & (sel["jornada"] == primero["jornada"])]
    else:
        sel = sel[sel["fecha"] < primero["fecha"] + pd.Timedelta(days=DIAS_SIN_JORNADA)]
    return sel.reset_index(drop=True)


def encabezado(fila, etiqueta_temporada=str, zona: str = ZONA_CHILE) -> dict:
    """Textos del encabezado: fecha larga, hora, estadio, jornada y árbitro (o «Por confirmar»). Fecha y
    hora en hora de Chile (S29): ``zona`` es la de la liga."""
    temp = etiqueta_temporada(int(fila["temporada"]))
    jornada = "—" if pd.isna(fila["jornada"]) else str(int(fila["jornada"]))
    dia, hora = a_hora_chile(fila["fecha"], fila["hora"], zona)
    return {"local": fila["local"], "visita": fila["visita"], "fecha": fecha_larga(dia),
            "hora": hora or "—",
            "estadio": "—" if _vacio(fila["estadio"]) else str(fila["estadio"]),
            "jornada": f"{jornada} · Temporada {temp}",
            "arbitro": POR_CONFIRMAR if _vacio(fila["arbitro"]) else str(fila["arbitro"])}


# ---------------------------------------------------------------- vista de la fecha (S29)
def zona_liga(codigo: str | None) -> str:
    """Zona horaria de la liga; America/Santiago si no se conoce."""
    return ZONAS_LIGA.get(codigo or "", ZONA_CHILE)


def a_hora_chile(fecha, hora, zona: str = ZONA_CHILE) -> tuple[pd.Timestamp, str | None]:
    """Fecha y hora locales de la liga (``zona``) -> (día en Chile, «HH:MM» en Chile). Sin hora, el día
    queda igual y la hora es ``None``."""
    dia = pd.Timestamp(fecha).normalize()
    if _vacio(hora):
        return dia, None
    try:
        t = pd.Timestamp(f"{dia:%Y-%m-%d} {str(hora).strip()}")
    except ValueError:  # hora ilegible: se muestra sin hora
        return dia, None
    if zona != ZONA_CHILE:
        t = (t.tz_localize(zona, ambiguous=False, nonexistent="shift_forward")
             .tz_convert(ZONA_CHILE).tz_localize(None))
    return t.normalize(), f"{t:%H:%M}"


def titulo_dia(fecha) -> str:
    """2026-12-05 -> «Sábado 5 de diciembre»."""
    f = pd.Timestamp(fecha)
    return f"{DIAS[f.weekday()].capitalize()} {f.day} de {MESES[f.month - 1]}"


def etiqueta_dia(fecha, n: int) -> str:
    """«Sábado 5 de diciembre · 3 partidos»."""
    return f"{titulo_dia(fecha)} · {_plural(n, 'partido', 'partidos')}"


def prob_mas_2_5(pron: pd.DataFrame, fila) -> float | None:
    """Probabilidad del modelo de más de 2,5 goles del partido (``None`` sin pronóstico)."""
    if pron is None or len(pron) == 0:
        return None
    pp = pronostico_partido(pron, fila)
    p = pp.loc[pp["mercado"] == MAS_2_5, "prob"]
    return None if len(p) == 0 or pd.isna(p.iloc[0]) else float(p.iloc[0])


def texto_mas_2_5(prob) -> str:
    """0.591 -> «59,1 %»; «Sin pronóstico» si falta."""
    return SIN_PRONOSTICO if prob is None or prob != prob else pct(prob * 100)


def vista_jornada(jornada: pd.DataFrame, pron: pd.DataFrame, zona: str = ZONA_CHILE) -> list[dict]:
    """Partidos de ``jornada`` (de ``proxima_jornada``) agrupados por día en Chile, por día y hora de Chile:
    ``[{"dia", "titulo", "partidos": [{"clave", "local", "visita", "hora", "estadio", "arbitro", "prob",
    "mas_2_5"}]}]``. ``clave`` es la ``etiqueta`` del partido."""
    tarjetas = []
    for orden, fila in enumerate(jornada.to_dict("records")):
        dia, hora = a_hora_chile(fila["fecha"], fila["hora"], zona)
        prob = prob_mas_2_5(pron, fila)
        tarjetas.append({"_orden": (dia, hora or "", orden), "dia": dia, "clave": fila["etiqueta"],
                         "local": fila["local"], "visita": fila["visita"], "hora": hora or "—",
                         "estadio": "—" if _vacio(fila["estadio"]) else str(fila["estadio"]),
                         "arbitro": POR_CONFIRMAR if _vacio(fila["arbitro"]) else str(fila["arbitro"]),
                         "prob": prob, "mas_2_5": texto_mas_2_5(prob)})
    tarjetas.sort(key=lambda x: x["_orden"])
    grupos: list[dict] = []
    for x in tarjetas:
        x.pop("_orden")
        dia = x.pop("dia")
        if not grupos or grupos[-1]["dia"] != dia:
            grupos.append({"dia": dia, "partidos": []})
        grupos[-1]["partidos"].append(x)
    for g in grupos:
        g["titulo"] = etiqueta_dia(g["dia"], len(g["partidos"]))
    return grupos


def titulo_vista(jornada: pd.DataFrame) -> str:
    """«Partidos de la jornada 6», o «Partidos por jugar» si el calendario no trae jornada."""
    j = jornada["jornada"].iloc[0] if len(jornada) else None
    return "Partidos por jugar" if j is None or pd.isna(j) else f"Partidos de la jornada {int(j)}"


def subtitulo_vista(grupos: list[dict]) -> str:
    """«8 partidos · sábado 5 de diciembre y domingo 6 de diciembre · horas en hora de Chile · …»."""
    if not grupos:
        return ""
    n = sum(len(g["partidos"]) for g in grupos)
    dias = [titulo_dia(g["dia"]).lower() for g in grupos]
    lista = dias[0] if len(dias) == 1 else ", ".join(dias[:-1]) + " y " + dias[-1]
    return (f"{_plural(n, 'partido', 'partidos')} · {lista} · horas en hora de Chile · elige uno para ver su "
            "previa abajo")


def partido_elegido(claves: list[str], actual) -> str | None:
    """El partido elegido si sigue en la jornada; si no, el primero (``None`` si no hay partidos)."""
    if not claves:
        return None
    return actual if actual in claves else claves[0]


# ---------------------------------------------------------------- pronóstico y validación
def mercados_confiables(validacion: pd.DataFrame) -> set:
    """Mercados que superan a las dos referencias (``liga`` y ``liga_condicion``) en la validación."""
    if validacion is None or len(validacion) == 0 or "mercado" not in validacion:
        return set()
    return {r.mercado for r in validacion.itertuples()
            if ma.es_confiable(r.veredicto_liga, r.veredicto_liga_condicion)}


def pronostico_partido(pron: pd.DataFrame, fila) -> pd.DataFrame:
    """Filas de ``pronosticos_ml`` del partido (mismo local, visita y día)."""
    if pron is None or len(pron) == 0:
        return pd.DataFrame(columns=["mercado", "prob"])
    dia = pd.to_datetime(pron["fecha"], errors="coerce").dt.normalize()
    sel = pron[(pron["local"] == fila["local"]) & (pron["visita"] == fila["visita"])
               & (dia == pd.Timestamp(fila["fecha"]).normalize())]
    return sel.drop_duplicates("mercado", keep="last")


def etiqueta(slug: str, local: str, visita: str) -> str:
    """Etiqueta del mercado con el nombre del equipo: «Beta: más de 4,5 córners»."""
    txt = ma.etiqueta_mercado(slug)
    if txt.startswith("Local: "):
        return f"{local}: {txt[7:]}"
    if txt.startswith("Visita: "):
        return f"{visita}: {txt[8:]}"
    return txt


def _linea(slug: str) -> float | None:
    return None if slug == "ambos_marcan" else float(slug.split("_")[-1])


def _lado(slug: str) -> str:
    partes = slug.split("_")
    return partes[1] if len(partes) == 4 and partes[1] in ("local", "visita") else "partido"


# ---------------------------------------------------------------- filas por equipo
def filas_goles(partidos: pd.DataFrame, equipos: pd.DataFrame | None = None) -> pd.DataFrame:
    """Una fila por equipo y partido jugado (de ``estadisticas.preparar``), con los goles del marcador y,
    si hay, córners y tarjetas propios y del rival (vacíos si falta el dato)."""
    cols = ["temporada", "fecha", "local", "visita", "jornada", "goles_local", "goles_visita"]
    p = partidos[cols]
    loc = p.assign(equipo=p["local"], rival=p["visita"], condicion="local", goles=p["goles_local"],
                   goles_rival=p["goles_visita"])
    vis = p.assign(equipo=p["visita"], rival=p["local"], condicion="visita", goles=p["goles_visita"],
                   goles_rival=p["goles_local"])
    df = pd.concat([loc, vis], ignore_index=True).drop(columns=["goles_local", "goles_visita"])
    extra = ["corners", "corners_rival", "tarjetas", "tarjetas_rival"]
    if equipos is not None and len(equipos):
        e = equipos[eqs.CLAVE + ["equipo"] + extra].drop_duplicates(eqs.CLAVE + ["equipo"])
        df = df.merge(e, on=eqs.CLAVE + ["equipo"], how="left")
    else:
        for c in extra:
            df[c] = float("nan")
    return df.sort_values(["fecha", "local", "equipo"], kind="stable").reset_index(drop=True)


def _pct(serie_bool) -> float | None:
    return None if len(serie_bool) == 0 else float(pd.Series(serie_bool).mean() * 100)


def _valor(tabla: pd.DataFrame | None, clave: str, columna: str) -> float | None:
    if tabla is None:
        return None
    t = tabla.set_index("clave")
    return float(t.loc[clave, columna]) if clave in t.index else None


def _ficha(fn, df, equipo):
    return fn(df, equipo) if len(df) and equipo in set(df["equipo"]) else None


def frecuencias(g_temp: pd.DataFrame, eq_temp: pd.DataFrame, p_temp: pd.DataFrame, local: str,
                visita: str) -> dict:
    """Por mercado: ``{"local", "visita", "liga"}`` con el % de la temporada (``None`` si no hay datos)."""
    goles = {e: _ficha(eqs.ficha_goles, g_temp, e) for e in (local, visita)}
    lineas = {e: _ficha(eqs.ficha_lineas, eq_temp, e) for e in (local, visita)}
    out = {}
    for slug in ma.MERCADOS:
        obj, lado, linea = ma.objetivo_de(slug), _lado(slug), _linea(slug)
        txt = None if linea is None else est.fmt_num(linea, 1)
        if obj == "goles":
            clave = ("ambos_marcan" if slug == "ambos_marcan" else
                     f"partido_{txt}" if lado == "partido" else "marca" if linea == 0.5 else f"propios_{txt}")
            fuente, columna = goles, "equipo"
            if lado == "partido":
                liga = (est.pct_ambos_marcan(p_temp) if slug == "ambos_marcan"
                        else est.pct_mas_de(p_temp, linea)) if len(p_temp) else None
            else:
                liga = _pct(g_temp["goles"] > linea) if len(g_temp) else None
        else:
            clave = f"{obj}_total_{txt}" if lado == "partido" else f"{obj}_{txt}"
            fuente, columna = lineas, "equipo_pct"
            if lado == "partido":
                k = eqs.kpis_liga(eq_temp, linea, linea) if len(eq_temp) else None
                liga = None if k is None else k["pct_corners" if obj == "corners" else "pct_tarjetas"]
            else:
                liga = _pct(eq_temp[obj] > linea) if len(eq_temp) else None
        fl = _valor(fuente[local], clave, columna) if lado in ("partido", "local") else None
        fv = _valor(fuente[visita], clave, columna) if lado in ("partido", "visita") else None
        out[slug] = {"local": fl, "visita": fv, "liga": liga}
    return out


def tabla_mercados(pron_partido: pd.DataFrame, validacion: pd.DataFrame, frec: dict, local: str,
                   visita: str) -> pd.DataFrame:
    """Una fila por mercado (orden de ``modelo_app.MERCADOS``): probabilidad del modelo, «menos de»
    (1 − prob), confiable, frecuencias de cada equipo y de la liga. Sin pronóstico, prob y menos vacíos."""
    probs = dict(zip(pron_partido["mercado"], pron_partido["prob"])) if len(pron_partido) else {}
    ok = mercados_confiables(validacion) if probs else set()
    filas = []
    for slug in ma.MERCADOS:
        p = probs.get(slug)
        p = None if p is None or p != p else float(p)
        f = frec.get(slug, {})
        filas.append({"mercado": slug, "etiqueta": etiqueta(slug, local, visita), "objetivo": ma.objetivo_de(slug),
                      "lado": _lado(slug), "linea": _linea(slug), "prob": p,
                      "menos": None if p is None else 1.0 - p, "confiable": p is not None and slug in ok,
                      "frec_local": f.get("local"), "frec_visita": f.get("visita"), "liga": f.get("liga")})
    t = pd.DataFrame(filas)
    for c in ("prob", "menos", "frec_local", "frec_visita", "liga"):
        t[c] = t[c].astype(float)
    t["confiable"] = t["confiable"].astype(bool)
    return t


# ---------------------------------------------------------------- tablas de goles, córners y tarjetas
def tabla_goles(p_temp: pd.DataFrame, local: str, visita: str) -> pd.DataFrame:
    """PJ, goles a favor y en contra por partido de cada equipo (total y en su condición) y de la liga."""
    filas = []
    for equipo, cond in ((local, "local"), (visita, "visita")):
        todos = p_temp[(p_temp["local"] == equipo) | (p_temp["visita"] == equipo)]
        gf = (todos["goles_local"].where(todos["local"] == equipo, todos["goles_visita"])).astype(float)
        gc = (todos["goles_visita"].where(todos["local"] == equipo, todos["goles_local"])).astype(float)
        filas.append({"fila": equipo, "pj": len(todos), "gf_pp": gf.mean() if len(todos) else None,
                      "gc_pp": gc.mean() if len(todos) else None})
        loc = est.localia_por_equipo(p_temp)
        loc = loc[loc["equipo"] == equipo]
        pj = int(loc[f"pj_{cond}"].iloc[0]) if len(loc) else 0
        filas.append({"fila": f"{equipo} de {cond}", "pj": pj,
                      "gf_pp": float(loc[f"gf_{cond}_pp"].iloc[0]) if pj else None,
                      "gc_pp": float(loc[f"gc_{cond}_pp"].iloc[0]) if pj else None})
    media = float(p_temp["total_goles"].mean() / 2) if len(p_temp) else None
    filas.append({"fila": "Liga (promedio por equipo)", "pj": len(p_temp), "gf_pp": media, "gc_pp": media})
    out = pd.DataFrame(filas, columns=["fila", "pj", "gf_pp", "gc_pp"])
    out[["gf_pp", "gc_pp"]] = out[["gf_pp", "gc_pp"]].astype(float)
    return out


def tabla_corners_tarjetas(eq_temp: pd.DataFrame, local: str, visita: str) -> pd.DataFrame:
    """Córners y tarjetas (propios y del rival) y faltas por partido de cada equipo y de la liga."""
    cols = ["corners_favor_pp", "corners_contra_pp", "tarjetas_pp", "tarjetas_rival_pp", "faltas_pp",
            "faltas_recibidas_pp"]
    tab = eqs.tablero(eq_temp, 9.5, 4.5).set_index("equipo") if len(eq_temp) else pd.DataFrame()
    filas = []
    for equipo in (local, visita):
        if equipo in tab.index:
            filas.append({"fila": equipo, "pj": int(tab.loc[equipo, "pj"]),
                          **{c: tab.loc[equipo, c] for c in cols}})
        else:
            filas.append({"fila": equipo, "pj": 0, **{c: None for c in cols}})
    u = len(eqs.partidos_unicos(eq_temp)) if len(eq_temp) else 0
    filas.append({"fila": "Liga (promedio por equipo)", "pj": u,
                  "corners_favor_pp": eq_temp["corners"].mean() if len(eq_temp) else None,
                  "corners_contra_pp": eq_temp["corners_rival"].mean() if len(eq_temp) else None,
                  "tarjetas_pp": eq_temp["tarjetas"].mean() if len(eq_temp) else None,
                  "tarjetas_rival_pp": eq_temp["tarjetas_rival"].mean() if len(eq_temp) else None,
                  "faltas_pp": eq_temp["faltas"].mean() if len(eq_temp) else None,
                  "faltas_recibidas_pp": eq_temp["faltas_recibidas"].mean() if len(eq_temp) else None})
    out = pd.DataFrame(filas, columns=["fila", "pj"] + cols)
    out[cols] = out[cols].astype(float)
    return out


# ---------------------------------------------------------------- minutos de gol
def minutos(eventos: pd.DataFrame, p_temp: pd.DataFrame, atacante: str, defensor: str) -> pd.DataFrame:
    """Por tramo (``estadisticas.TRAMOS``): goles y % de los goles a favor de ``atacante``, de los goles
    en contra de ``defensor`` y de la liga, en la temporada."""
    p = p_temp.assign(jornada=p_temp["jornada"].fillna(0))  # sin jornada también cuentan
    ev = eventos if len(eventos) else pd.DataFrame(
        columns=["temporada", "local", "visita", "equipo", "tipo", "minuto", "minuto_extra"])
    fa = est.mapa_minutos(ev, p, atacante, "a_favor").sum(axis=1)
    fc = est.mapa_minutos(ev, p, defensor, "en_contra").sum(axis=1)
    lg = est.mapa_minutos(ev, p).sum(axis=1)

    def _p(s):
        return s / s.sum() * 100 if s.sum() else s * float("nan")

    out = pd.DataFrame({"goles_favor": fa, "pct_favor": _p(fa.astype(float)), "goles_contra": fc,
                        "pct_contra": _p(fc.astype(float)), "goles_liga": lg, "pct_liga": _p(lg.astype(float))},
                       index=est.TRAMOS)
    for c in ("goles_favor", "goles_contra", "goles_liga"):
        out[c] = out[c].reindex(est.TRAMOS).fillna(0).astype(int)
    return out


def conclusion_minutos(m: pd.DataFrame, atacante: str, defensor: str, temporada="") -> str:
    """Tramo con más % sumado (goles del atacante + goles que recibe el defensor)."""
    if m["goles_favor"].sum() == 0 and m["goles_contra"].sum() == 0:
        return f"Sin minutos de gol registrados para estos equipos en {temporada}." if temporada else \
            "Sin minutos de gol registrados para estos equipos."
    suma = m["pct_favor"].fillna(0) + m["pct_contra"].fillna(0)
    t = suma.idxmax()
    return (f"El tramo {t} es el más cargado: {atacante} marca ahí el {pct(m.loc[t, 'pct_favor'])} de sus goles "
            f"({m.loc[t, 'goles_favor']} de {m['goles_favor'].sum()}) y {defensor} recibe ahí el "
            f"{pct(m.loc[t, 'pct_contra'])} de los que le hacen ({m.loc[t, 'goles_contra']} de "
            f"{m['goles_contra'].sum()}); en la liga es el {pct(m.loc[t, 'pct_liga'])}.")


# ---------------------------------------------------------------- forma, cara a cara y árbitro
def _forma(g_temp: pd.DataFrame, equipo: str, condicion: str | None = None, n: int = 5) -> pd.DataFrame:
    df = g_temp if condicion is None else g_temp[g_temp["condicion"] == condicion]
    if equipo not in set(df["equipo"]):
        return pd.DataFrame(columns=eqs.COLUMNAS_FORMA)
    return eqs.forma_reciente(df, equipo, n)


def _gep(forma: pd.DataFrame) -> str:
    r = forma["resultado"]
    return f"{int((r == 'G').sum())}G {int((r == 'E').sum())}E {int((r == 'P').sum())}P"


def _anio(temporada) -> int:
    t = int(temporada)
    return t // 10 if t > 9999 else t


def cara_a_cara(partidos: pd.DataFrame, local: str, visita: str, desde: int = DESDE_CARA_A_CARA) -> dict:
    """Partidos entre los dos equipos desde ``desde`` (más reciente primero) y su resumen; las victorias se
    cuentan por equipo, sin importar la cancha."""
    sel = partidos[(((partidos["local"] == local) & (partidos["visita"] == visita))
                    | ((partidos["local"] == visita) & (partidos["visita"] == local)))
                   & (partidos["temporada"].map(_anio) >= desde)]
    sel = sel.sort_values("fecha", ascending=False, kind="stable")
    gan = [l if gl > gv else (v if gv > gl else None)
           for l, v, gl, gv in zip(sel["local"], sel["visita"], sel["goles_local"], sel["goles_visita"])]
    tabla = pd.DataFrame({"fecha": sel["fecha"], "temporada": sel["temporada"], "local": sel["local"],
                          "visita": sel["visita"],
                          "marcador": [f"{a}-{b}" for a, b in zip(sel["goles_local"], sel["goles_visita"])],
                          "goles_total": sel["total_goles"], "ganador": gan}).reset_index(drop=True)
    n = len(tabla)
    resumen = {"n": n, "victorias_local": sum(g == local for g in gan),
               "victorias_visita": sum(g == visita for g in gan), "empates": sum(g is None for g in gan),
               "goles_pp": float(sel["total_goles"].mean()) if n else None,
               "pct_mas_2_5": est.pct_mas_de(sel, 2.5), "pct_ambos_marcan": est.pct_ambos_marcan(sel)}
    return {"partidos": tabla, "resumen": resumen}


def pct_cara_a_cara(tabla: pd.DataFrame, linea: float) -> float | None:
    """% de los partidos del cara a cara con más de ``linea`` goles (``None`` si no hay)."""
    return _pct(tabla["goles_total"] > linea) if len(tabla) else None


def valla_invicta(g_temp: pd.DataFrame, local: str, visita: str) -> dict:
    """% de partidos sin recibir goles de cada equipo en la temporada y de la liga (por equipo)."""
    out = {}
    for lado, e in (("local", local), ("visita", visita)):
        out[lado] = _pct(g_temp.loc[g_temp["equipo"] == e, "goles_rival"] == 0) \
            if (g_temp["equipo"] == e).any() else None
    out["liga"] = _pct(g_temp["goles_rival"] == 0) if len(g_temp) else None
    return out


def conclusion_cara_a_cara(r: dict, local: str, visita: str, desde: int = DESDE_CARA_A_CARA) -> str:
    if r["n"] == 0:
        return f"No se enfrentaron desde {desde}."
    return (f"Desde {desde} se enfrentaron {_plural(r['n'], 'vez', 'veces')}: "
            f"{_plural(r['victorias_local'], 'triunfo', 'triunfos')} de {local}, "
            f"{_plural(r['empates'], 'empate', 'empates')} y {r['victorias_visita']} de {visita}, con "
            f"{est.fmt_num(r['goles_pp'], 2)} goles por partido; {pct(r['pct_mas_2_5'])} pasó de 2,5 goles y "
            f"ambos marcaron en {pct(r['pct_ambos_marcan'])}.")


def _resumen_arbitro(u: pd.DataFrame) -> dict:
    n = len(u)
    return {"partidos": n, "tarjetas_pp": float(u["tarjetas_total"].mean()) if n else None,
            "pct_mas_4_5": _pct(u["tarjetas_total"] > LINEA_TARJETAS_ARBITRO) if n else None}


def arbitro(equipos: pd.DataFrame, nombre: str, temporada: int) -> dict:
    """Tarjetas por partido, % sobre 4,5 y n del árbitro en la temporada y en todas las temporadas con
    datos (``muestra_baja`` bajo 8 partidos)."""
    out = {"nombre": nombre}
    for clave, df in (("temporada", equipos[equipos["temporada"] == temporada]), ("todas", equipos)):
        tab = eqs.arbitros(df, LINEA_TARJETAS_ARBITRO) if len(df) else pd.DataFrame(columns=["arbitro"])
        fila = tab[tab["arbitro"] == nombre]
        if len(fila):
            f = fila.iloc[0]
            out[clave] = {"partidos": int(f["partidos"]), "tarjetas_pp": float(f["tarjetas_pp"]),
                          "pct_mas_4_5": float(f["pct_sobre_linea"]), "muestra_baja": bool(f["muestra_baja"])}
        else:
            out[clave] = {"partidos": 0, "tarjetas_pp": None, "pct_mas_4_5": None, "muestra_baja": True}
    return out


def referencia_liga_tarjetas(equipos: pd.DataFrame, temporada: int) -> dict:
    """Tarjetas por partido y % sobre 4,5 de la liga: temporada y todas (desde la primera con datos)."""
    temp = equipos[equipos["temporada"] == temporada]
    return {"temporada": _resumen_arbitro(eqs.partidos_unicos(temp) if len(temp) else temp),
            "todas": _resumen_arbitro(eqs.partidos_unicos(equipos) if len(equipos) else equipos),
            "desde": None if len(equipos) == 0 else _anio(equipos["temporada"].min())}


# ---------------------------------------------------------------- estados
def avisos_pocos_datos(partidos: pd.DataFrame, temporada: int, equipos: list[str],
                       etiqueta_temporada=str) -> list[str]:
    """Un aviso por equipo con menos de 5 partidos en la temporada o sin la temporada anterior de la liga."""
    temporadas = sorted(int(t) for t in partidos["temporada"].unique())
    previas = [t for t in temporadas if t < int(temporada)]
    anterior = previas[-1] if previas else None
    out = []
    for e in equipos:
        juega = (partidos["local"] == e) | (partidos["visita"] == e)
        pj = int((juega & (partidos["temporada"] == temporada)).sum())
        partes = []
        if pj < PARTIDOS_MINIMOS:
            partes.append(f"solo {_plural(pj, 'partido', 'partidos')} en la temporada "
                          f"{etiqueta_temporada(int(temporada))}")
        if anterior is not None and not (juega & (partidos["temporada"] == anterior)).any():
            partes.append(f"no jugó la temporada {etiqueta_temporada(anterior)}")
        if partes:
            out.append(f"{e} tiene pocos datos: {' y '.join(partes)}. Sus conclusiones son menos firmes.")
    return out


# ---------------------------------------------------------------- conclusiones
def lectura(prob: float, si: str = "más", no: str = "menos") -> str:
    if prob >= 0.55:
        return f"se inclina al {si}"
    if prob <= 0.45:
        return f"se inclina al {no}"
    return "está parejo"


def conclusion_mercado(m: pd.Series, local: str, visita: str, temp: str) -> str:
    """Conclusión de un mercado del partido (``m`` es una fila de ``tabla_mercados``)."""
    frec = (f"se dio en {pct(m['frec_local'])} de los partidos {temp} de {local} y en "
            f"{pct(m['frec_visita'])} de los de {visita} (liga: {pct(m['liga'])}).")
    if m["prob"] != m["prob"] or m["prob"] is None:
        return f"{SIN_MODELO} «{m['etiqueta']}» {frec}"
    si, no = ("sí", "no") if m["mercado"] == "ambos_marcan" else ("más", "menos")
    cierre = CIERRE_CONFIABLE if m["confiable"] else CIERRE_ORIENTATIVO
    return (f"Modelo: {pct(m['prob'] * 100)} para «{m['etiqueta']}» ({lectura(m['prob'], si, no)}). "
            f"{frec[0].upper()}{frec[1:]} {cierre}")


def conclusion_par(ml: pd.Series, mv: pd.Series, local: str, visita: str, temp: str, tema: str) -> str:
    """Conclusión de dos mercados por equipo (local y visita) de la misma línea, p. ej. córners > 4,5."""
    if ml["prob"] != ml["prob"]:
        return (f"{SIN_MODELO} {tema}: {local} lo logró en {pct(ml['frec_local'])} y {visita} en "
                f"{pct(mv['frec_visita'])} de sus partidos {temp} (liga: {pct(ml['liga'])} por equipo).")
    if ml["confiable"] and mv["confiable"]:
        cierre = CIERRE_CONFIABLES
    elif ml["confiable"] or mv["confiable"]:
        cierre = (f"Mejor que el promedio solo para {local if ml['confiable'] else visita}: el otro mercado no superó a "
                  "las referencias en la validación.")
    else:
        cierre = CIERRE_ORIENTATIVOS
    return (f"{tema}: el modelo da {pct(ml['prob'] * 100)} a {local} y {pct(mv['prob'] * 100)} a {visita}; "
            f"lo lograron en {pct(ml['frec_local'])} y {pct(mv['frec_visita'])} de sus partidos {temp} "
            f"(liga: {pct(ml['liga'])} por equipo). {cierre}")


def frase_arbitro(arb: dict | None, ref: dict, temp: str) -> str:
    if arb is None:
        return (f"Árbitro por confirmar; la liga promedia {est.fmt_num(ref['temporada']['tarjetas_pp'], 2)} "
                f"tarjetas por partido en {temp}.")
    a = arb["temporada"]
    if a["partidos"] == 0:
        return f"Árbitro: {arb['nombre']}, sin partidos dirigidos en {temp} en la base."
    baja = ", muestra baja" if a["muestra_baja"] else ""
    return (f"Árbitro: {arb['nombre']}, {est.fmt_num(a['tarjetas_pp'], 2)} tarjetas por partido y "
            f"{pct(a['pct_mas_4_5'])} de sus partidos sobre 4,5 ({_plural(a['partidos'], 'partido', 'partidos')} "
            f"en {temp}{baja}).")


def conclusion_forma(f: dict, local: str, visita: str) -> str:
    def parte(eq, todos, cond, nombre_cond):
        if len(todos) == 0:
            return f"{eq}: sin partidos en la temporada."
        txt = f"{eq}: {_gep(todos)} en sus últimos {len(todos)}"
        if len(cond):
            txt += f" y {_gep(cond)} en sus últimos {len(cond)} de {nombre_cond}"
        return txt + "."
    fl, fv = f["local"], f["visita"]
    return (f"{parte(local, fl, f['local_cond'], 'local')} {parte(visita, fv, f['visita_cond'], 'visita')} "
            f"Más de 2,5 goles: {int(fl['mas_2_5'].sum())} de {len(fl)} en {local} y "
            f"{int(fv['mas_2_5'].sum())} de {len(fv)} en {visita}.")


def conclusion_mercados(t: pd.DataFrame, con_pronostico: bool) -> str:
    if not con_pronostico:
        return ("Todavía no hay pronóstico del modelo para este partido: las secciones muestran solo "
                "frecuencias reales.")
    ok = list(t.loc[t["confiable"], "etiqueta"])
    n = int(t["prob"].notna().sum())
    if not ok:
        return ("Ningún mercado de este partido superó a las referencias en la validación: úsalos como "
                "contexto, no como señal por sí solo.")
    lista = ok[0] if len(ok) == 1 else ", ".join(ok[:-1]) + " y " + ok[-1]
    verbo = "superó" if len(ok) == 1 else "superaron"
    return (f"{len(ok)} de {n} mercados {verbo} a las referencias en la validación: {lista}. El resto sirve "
            "para comparar con las frecuencias reales, no como señal por sí solo.")


def _insignia(*filas) -> str:
    if any(f["prob"] != f["prob"] for f in filas):
        return DATOS_REALES
    n_ok = sum(bool(f["confiable"]) for f in filas)
    return CONFIABLE if n_ok == len(filas) else (CONFIABLE_EN_PARTE if n_ok else ORIENTATIVO)


def _corto(m: pd.Series, local: str, visita: str) -> str:
    txt = f"{local} {pct(m['frec_local'])} · {visita} {pct(m['frec_visita'])} · liga {pct(m['liga'])}"
    return txt if m["prob"] != m["prob"] else f"Modelo {pct(m['prob'] * 100)} · {txt}"


# ---------------------------------------------------------------- informe completo
def informe(fila, partidos: pd.DataFrame, equipos: pd.DataFrame, eventos: pd.DataFrame, pron: pd.DataFrame,
            validacion: pd.DataFrame, etiqueta_temporada=str, zona: str = ZONA_CHILE) -> dict:
    """Todo lo que muestra la previa del partido ``fila`` (de ``proxima_jornada``), en la temporada del
    partido. ``partidos`` sale de ``estadisticas.preparar`` y ``equipos`` de ``preparar_equipos``. ``zona``
    es la de la liga (fecha y hora del encabezado en hora de Chile)."""
    L, V, temp = fila["local"], fila["visita"], int(fila["temporada"])
    tt = etiqueta_temporada(temp)
    p_temp = partidos[partidos["temporada"] == temp]
    eq_temp = equipos[equipos["temporada"] == temp]
    g_temp = filas_goles(p_temp, eq_temp)
    pp = pronostico_partido(pron, fila)
    con_pron = len(pp) > 0
    mercados = tabla_mercados(pp, validacion, frecuencias(g_temp, eq_temp, p_temp, L, V), L, V)
    m = mercados.set_index("mercado", drop=False)
    h2h = cara_a_cara(partidos, L, V)
    mins = {"local": minutos(eventos, p_temp, L, V), "visita": minutos(eventos, p_temp, V, L)}
    forma = {"local": _forma(g_temp, L), "visita": _forma(g_temp, V),
             "local_cond": _forma(g_temp, L, "local"), "visita_cond": _forma(g_temp, V, "visita")}
    arb = None if _vacio(fila["arbitro"]) else arbitro(equipos, str(fila["arbitro"]), temp)
    ref = referencia_liga_tarjetas(equipos, temp)
    r = h2h["resumen"]
    q_ambos = conclusion_mercado(m.loc["ambos_marcan"], L, V, tt)
    if r["n"]:
        q_ambos += (f" En los {r['n']} cara a cara desde {DESDE_CARA_A_CARA}, ambos marcaron en "
                    f"{pct(r['pct_ambos_marcan'])}.")
    conclusiones = {
        "q-goles": conclusion_mercado(m.loc["goles_mas_2.5"], L, V, tt),
        "q-ambos": q_ambos,
        "q-minutos": conclusion_minutos(mins["local"], L, V, tt),
        "q-corners": conclusion_par(m.loc["corners_local_mas_4.5"], m.loc["corners_visita_mas_4.5"], L, V, tt,
                                    "Córners propios sobre 4,5"),
        "q-tarjetas": f"{conclusion_mercado(m.loc['tarjetas_mas_4.5'], L, V, tt)} {frase_arbitro(arb, ref, tt)}",
        "q-forma": conclusion_forma(forma, L, V),
        "q-h2h": conclusion_cara_a_cara(r, L, V),
        "q-mercados": conclusion_mercados(mercados, con_pron),
    }
    fl, fv = forma["local"], forma["visita"]
    h2h_corto = ("Sin cara a cara desde 2020" if r["n"] == 0 else
                 f"{_plural(r['victorias_local'], 'triunfo', 'triunfos')} de {L}, "
                 f"{_plural(r['empates'], 'empate', 'empates')} y {r['victorias_visita']} de {V} · "
                 f"{est.fmt_num(r['goles_pp'], 2)} goles por partido")
    m_min = mins["local"]
    suma = m_min["pct_favor"].fillna(0) + m_min["pct_contra"].fillna(0)
    resumen = [
        {"id": "q-goles", "insignia": _insignia(m.loc["goles_mas_2.5"]), "texto": _corto(m.loc["goles_mas_2.5"], L, V)},
        {"id": "q-ambos", "insignia": _insignia(m.loc["ambos_marcan"]), "texto": _corto(m.loc["ambos_marcan"], L, V)},
        {"id": "q-minutos", "insignia": DATOS_REALES,
         "texto": f"Tramo más cargado ({L} ataca): {suma.idxmax()}" if suma.sum() else "Sin minutos de gol"},
        {"id": "q-corners", "insignia": _insignia(m.loc["corners_local_mas_4.5"], m.loc["corners_visita_mas_4.5"]),
         "texto": (f"Más de 4,5 propios: {L} {pct(m.loc['corners_local_mas_4.5', 'frec_local'])} · {V} "
                   f"{pct(m.loc['corners_visita_mas_4.5', 'frec_visita'])}")},
        {"id": "q-tarjetas", "insignia": _insignia(m.loc["tarjetas_mas_4.5"]),
         "texto": _corto(m.loc["tarjetas_mas_4.5"], L, V)
         + (" · árbitro por confirmar" if arb is None else f" · árbitro {arb['nombre']}")},
        {"id": "q-forma", "insignia": DATOS_REALES,
         "texto": f"{L} {_gep(fl)} · {V} {_gep(fv)} en sus últimos {max(len(fl), len(fv))}"},
        {"id": "q-h2h", "insignia": DATOS_REALES, "texto": h2h_corto},
    ]
    return {"encabezado": encabezado(fila, etiqueta_temporada, zona), "temporada": temp, "con_pronostico": con_pron,
            "pronostico": pp, "mercados": mercados, "goles": tabla_goles(p_temp, L, V),
            "corners_tarjetas": tabla_corners_tarjetas(eq_temp, L, V), "minutos": mins, "forma": forma,
            "cara_a_cara": h2h, "valla_invicta": valla_invicta(g_temp, L, V), "arbitro": arb, "referencia_tarjetas": ref, "conclusiones": conclusiones,
            "resumen": resumen, "partidos_liga": len(p_temp)}
