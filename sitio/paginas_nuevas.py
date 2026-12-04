"""Páginas nuevas del rediseño: hub por fecha, rankings, posiciones, índices de equipos y árbitros e historial.

Mismo esquema que ``sitio.paginas``: arman contextos con las funciones puras de ``app/`` y devuelven ``Pagina``.
Nada se inventa: todo sale de las tablas (``partidos``, ``estadisticas_equipo_partido``, ``validacion_ml``,
``calibracion_ml``, ``pronosticos_archivo``…). ``construir`` es el punto de entrada que llama ``construir_paginas``.
"""
from __future__ import annotations

import pandas as pd

import equipos_stats as eqs
import modelo_app as ma
import posiciones as pos
import previa_stats as ps
from sitio import formato as fm, graficos, reglas
from sitio.config import NOMBRE_LIGA, NOMBRE_SITIO
from sitio.datos import Datos
from sitio.paginas import Indice, Pagina, _f, _grupos_por_dia, _resultado_partido, resultado_de_mercado, \
    mercados_confiables_texto, ruta_fecha, texto_mercado

CAL_MERCADOS = [("corners_local_mas_4.5", "Córners del local, más de 4,5"),
                ("corners_visita_mas_4.5", "Córners de la visita, más de 4,5"),
                ("goles_mas_2.5", "Goles, más de 2,5")]
NOMBRE_MODELO = {"poisson": "Modelo (Poisson)", "gbm": "Modelo (GBM)", "liga": "Liga", "liga_condicion": "Liga + condición"}
MAX_FECHAS_DIJIMOS = 6
MUESTRA_MINIMA_CASA = 30  # partidos con cuota archivada y resultado antes de comparar en serio modelo y casa


def _lista(items: list[tuple[str, str]]) -> dict:
    return {"items": items}


# ---------------------------------------------------------------- fecha
def paginas_fecha(d: Datos, ix: Indice, previas: list[dict]) -> list[Pagina]:
    """Una página ``/fecha/<n>/`` por jornada con previas, con enlaces solo a las fechas que tienen página."""
    paginas = []
    for j in ix.jornadas:
        de_la_fecha = [p for p in previas if p["contexto"]["jornada"] == j]
        jugada = all(p["jugado"] for p in de_la_fecha)
        antes, despues = reglas.fechas_vecinas(ix.jornadas, j)
        dias = [p["contexto"]["dia"] for p in de_la_fecha]
        n = len(de_la_fecha)
        cuando = fm.rango_dias(dias)
        if jugada:
            titulo = f"Fecha {j} · {NOMBRE_LIGA} {ix.temporada}: resultados y qué dijo el modelo"
            desc = (f"Los {n} partidos de la fecha {j} de la {NOMBRE_LIGA} {ix.temporada}, jugados {cuando}: resultado y "
                    "lo que había pronosticado el modelo en córners, tarjetas y goles.")
        else:
            titulo = f"Fecha {j} · {NOMBRE_LIGA} {ix.temporada}: pronósticos de córners, tarjetas y goles"
            desc = (f"Los {n} partidos de la fecha {j} de la {NOMBRE_LIGA} {ix.temporada} ({cuando}): probabilidad de "
                    "más de 4,5 córners por equipo, tarjetas y goles, con la señal «mejor que el promedio» a la vista.")
        ctx = {"jornada": j, "temporada": ix.temporada, "n": n, "jugada": jugada, "cuando": cuando,
               "grupos": _grupos_por_dia(de_la_fecha), "antes": antes, "despues": despues,
               "ruta_antes": None if antes is None else ruta_fecha(antes),
               "ruta_despues": None if despues is None else ruta_fecha(despues),
               "confiables": mercados_confiables_texto(d)}
        ruta = ruta_fecha(j)
        paginas.append(Pagina(
            ruta=ruta, plantilla="fecha.html", tipo="fecha", titulo=titulo, descripcion=fm.recortar(desc),
            contexto=ctx, migas=[(f"Fecha {j}", ruta)], seccion="fecha",
            schema=_lista([(f"{p['local']} vs {p['visita']}", p["ruta"]) for p in sorted(
                de_la_fecha, key=lambda x: (x["contexto"]["dia"], x["contexto"]["hora"] or "99:99", x["local"]))])))
    return paginas


# ---------------------------------------------------------------- rankings
def _tableros(d: Datos, ix: Indice):
    eq = d.equipos[d.equipos["temporada"] == ix.temporada]
    if len(eq) == 0:
        return eq, None, {}
    tab = eqs.tablero(eq, 9.5, 4.5)
    por_cond = {c: eqs.tablero(eq[eq["condicion"] == c], 9.5, 4.5).set_index("equipo") for c in ("local", "visita")}
    return eq, tab, por_cond


def _celda(tab: pd.DataFrame, equipo: str, col: str):
    return _f(tab.loc[equipo, col]) if equipo in tab.index else None


def datos_ranking_corners(d: Datos, ix: Indice) -> dict | None:
    eq, tab, cond = _tableros(d, ix)
    if tab is None:
        return None
    filas = []
    for i, r in enumerate(tab.itertuples(), start=1):
        filas.append({"pos": i, "nombre": r.equipo, "corto": fm.corto(r.equipo), "slug": ix.equipos.get(r.equipo),
                      "pj": int(r.pj), "favor": _f(r.corners_favor_pp), "contra": _f(r.corners_contra_pp),
                      "local": _celda(cond["local"], r.equipo, "corners_favor_pp"),
                      "visita": _celda(cond["visita"], r.equipo, "corners_favor_pp"),
                      "pct45": _f(r.pct_corners_propio), "pct95": _f(r.pct_corners_partido)})
    liga = _f(eq["corners"].mean())
    return {"filas": filas, "liga": liga, "temporada": ix.temporada}


def datos_ranking_tarjetas(d: Datos, ix: Indice) -> dict | None:
    eq, tab, cond = _tableros(d, ix)
    if tab is None:
        return None
    tab = eqs.ordenar_tablero(tab, "tarjetas_pp")
    filas = []
    for i, r in enumerate(tab.itertuples(), start=1):
        filas.append({"pos": i, "nombre": r.equipo, "corto": fm.corto(r.equipo), "slug": ix.equipos.get(r.equipo),
                      "pj": int(r.pj), "favor": _f(r.tarjetas_pp), "contra": _f(r.tarjetas_rival_pp),
                      "local": _celda(cond["local"], r.equipo, "tarjetas_pp"),
                      "visita": _celda(cond["visita"], r.equipo, "tarjetas_pp"),
                      "pct45": _f(r.pct_tarjetas_partido), "pct15": _f(r.pct_tarjetas_propio)})
    return {"filas": filas, "liga": _f(eq["tarjetas"].mean()), "temporada": ix.temporada}


def datos_ranking_arbitros(d: Datos, ix: Indice) -> dict | None:
    t = ix.tabla_arbitros
    if len(t) == 0:
        return None
    filas = [{"pos": i, "nombre": r.arbitro, "slug": ix.arbitros[r.arbitro], "partidos": int(r.partidos),
              "tarjetas_pp": _f(r.tarjetas_pp), "pct45": _f(r.pct_sobre_linea), "muestra_baja": bool(r.muestra_baja)}
             for i, r in enumerate(t.itertuples(), start=1)]
    eq = d.equipos[d.equipos["temporada"] == ix.temporada]
    ref = _f(eqs.kpis_liga(eq, 9.5, 4.5)["tarjetas_pp"]) if len(eq) else None
    return {"filas": filas, "liga": ref, "minimo": ps.MUESTRA_MINIMA_ARBITRO, "temporada": ix.temporada}


def paginas_rankings(d: Datos, ix: Indice) -> list[Pagina]:
    temp = ix.temporada
    out: list[Pagina] = []
    sub = {}
    rc, rt, ra = datos_ranking_corners(d, ix), datos_ranking_tarjetas(d, ix), datos_ranking_arbitros(d, ix)
    if rc:
        top = rc["filas"][0]
        sub["corners"] = f"{top['nombre']}: {fm.num(top['favor'], 1)} córners a favor por partido"
        menos = min(rc["filas"], key=lambda r: r["contra"] if r["contra"] is not None else 99)
        frase = (f"{top['nombre']} saca {fm.num(top['favor'], 1)} córners a favor por partido ({top['pj']} partidos), "
                 f"frente a {fm.num(rc['liga'], 1)} del promedio de la liga.")
        if menos["nombre"] == top["nombre"]:
            frase += f" Es también el que menos concede ({fm.num(top['contra'], 1)})."
        else:
            frase += f" El que menos concede es {menos['nombre']} ({fm.num(menos['contra'], 1)})."
        rc["pregunta"], rc["respuesta"] = "¿Qué equipo saca más córners en Chile?", frase
        rc["grafico"] = graficos.mancuernas(
            [{"nombre": r["corto"], "a": r["favor"], "b": r["contra"]} for r in rc["filas"]
             if r["favor"] is not None and r["contra"] is not None], rc["liga"],
            f"Córners a favor y en contra por partido de cada equipo, temporada {temp}")
        ruta = "rankings/corners/"
        out.append(Pagina(
            ruta=ruta, plantilla="ranking_corners.html", tipo="ranking", contexto=rc, seccion="rankings",
            titulo=f"Equipos con más córners · {NOMBRE_LIGA} {temp}",
            descripcion=fm.recortar(f"Ranking de córners a favor y en contra por partido de los {len(rc['filas'])} equipos "
                                    f"de la {NOMBRE_LIGA} {temp}, de local y de visita. {frase}"),
            migas=[("Rankings", "rankings/"), ("Córners", ruta)],
            schema=_lista([(r["nombre"], f"equipo/{r['slug']}/corners/") for r in rc["filas"] if r["slug"]])))
    if rt:
        top = rt["filas"][0]
        sub["tarjetas"] = f"{top['nombre']}: {fm.num(top['favor'], 2)} tarjetas por partido"
        frase = (f"{top['nombre']} recibe {fm.num(top['favor'], 2)} tarjetas por partido ({top['pj']} partidos), "
                 f"frente a {fm.num(rt['liga'], 2)} del promedio de la liga.")
        rt["pregunta"], rt["respuesta"] = "¿Qué equipo recibe más tarjetas en Chile?", frase
        rt["grafico"] = graficos.mancuernas(
            [{"nombre": r["corto"], "a": r["favor"], "b": r["contra"]} for r in rt["filas"]
             if r["favor"] is not None and r["contra"] is not None], rt["liga"],
            f"Tarjetas propias y del rival por partido de cada equipo, temporada {temp}",
            etq_a="Propias", etq_b="Del rival", etq_ref="Promedio liga por equipo")
        ruta = "rankings/tarjetas/"
        out.append(Pagina(
            ruta=ruta, plantilla="ranking_tarjetas.html", tipo="ranking", contexto=rt, seccion="rankings",
            titulo=f"Equipos con más tarjetas · {NOMBRE_LIGA} {temp}",
            descripcion=fm.recortar(f"Ranking de tarjetas por partido de los {len(rt['filas'])} equipos de la "
                                    f"{NOMBRE_LIGA} {temp}, de local y de visita. {frase}"),
            migas=[("Rankings", "rankings/"), ("Tarjetas", ruta)],
            schema=_lista([(r["nombre"], f"equipo/{r['slug']}/tarjetas/") for r in rt["filas"] if r["slug"]])))
    if ra:
        firmes = [r for r in ra["filas"] if not r["muestra_baja"]]
        top = (firmes or ra["filas"])[0]
        sub["arbitros"] = f"{top['nombre']}: {fm.num(top['tarjetas_pp'], 2)} tarjetas por partido"
        frase = (f"{top['nombre']} saca {fm.num(top['tarjetas_pp'], 2)} tarjetas por partido en {top['partidos']} "
                 f"partidos, frente a {fm.num(ra['liga'], 2)} del promedio de la liga.")
        if not firmes:
            frase += f" Ningún árbitro llega a {ra['minimo']} partidos: toma los promedios con cautela."
        ra["pregunta"], ra["respuesta"] = "¿Qué árbitro saca más tarjetas en Chile?", frase
        ruta = "rankings/arbitros/"
        out.append(Pagina(
            ruta=ruta, plantilla="ranking_arbitros.html", tipo="ranking", contexto=ra, seccion="rankings",
            titulo=f"Árbitros con más tarjetas por partido · {NOMBRE_LIGA} {temp}",
            descripcion=fm.recortar(f"Ranking de árbitros de la {NOMBRE_LIGA} {temp} por tarjetas por partido, con "
                                    f"el porcentaje de partidos sobre 4,5 y la muestra. {frase}"),
            migas=[("Rankings", "rankings/"), ("Árbitros", ruta)],
            schema=_lista([(r["nombre"], f"arbitro/{r['slug']}/") for r in ra["filas"]])))
    ruta = "rankings/"
    enlaces = [(k, t, f"rankings/{k}/") for k, t in (("corners", "Córners por equipo"),
                                                       ("tarjetas", "Tarjetas por equipo"),
                                                       ("arbitros", "Árbitros")) if k in sub]
    indice = Pagina(
        ruta=ruta, plantilla="rankings.html", tipo="rankings", seccion="rankings",
        titulo=f"Rankings de córners, tarjetas y árbitros · {NOMBRE_LIGA} {temp}",
        descripcion=fm.recortar(f"Rankings de la {NOMBRE_LIGA} {temp}: qué equipos sacan más córners y tarjetas y qué "
                                "árbitros reparten más tarjetas por partido."),
        contexto={"enlaces": [{"titulo": t, "ruta": r, "respuesta": sub[k]} for k, t, r in enlaces], "temporada": temp},
        migas=[("Rankings", ruta)], schema=_lista([(t, r) for _, t, r in enlaces]))
    return [indice] + out


# ---------------------------------------------------------------- posiciones
def _ultimos5(partidos: pd.DataFrame, equipo: str) -> list[str]:
    s = partidos[(partidos["local"] == equipo) | (partidos["visita"] == equipo)].sort_values("fecha", kind="stable").tail(5)
    out = []
    for r in s.itertuples():
        mio, su = (r.goles_local, r.goles_visita) if r.local == equipo else (r.goles_visita, r.goles_local)
        out.append("G" if mio > su else "E" if mio == su else "P")
    return out


def tabla_posiciones(d: Datos, temporada: int) -> tuple[pd.DataFrame, dict[str, list[str]], int]:
    """Tabla de ``app/posiciones`` con los partidos adjudicados en mesa incluidos (``partidos_todos``), los últimos 5
    de cada equipo y cuántos partidos adjudicados cuentan. Misma regla de puntos y orden que la app."""
    base = d.partidos_todos if len(d.partidos_todos) else d.partidos
    tabla = pos.tabla(base, d.calendario, temporada)
    sel = base[base["temporada"] == temporada]
    if "fase" in sel:
        sel = sel[sel["fase"].fillna("regular") == "regular"]
    forma = {e: _ultimos5(sel, e) for e in tabla["equipo"]}
    n_adj = int((sel["fin_partido"] == "ADJ").sum()) if "fin_partido" in sel else 0
    return tabla, forma, n_adj


NOMBRE_RESULTADO = {"G": "ganó", "E": "empató", "P": "perdió"}


def pagina_posiciones(d: Datos, ix: Indice) -> Pagina | None:
    tabla, forma, n_adj = tabla_posiciones(d, ix.temporada)
    if len(tabla) == 0:
        return None
    filas = []
    for r in tabla.to_dict("records"):
        f = forma[r["equipo"]]
        filas.append({**{k: (int(v) if k != "equipo" else v) for k, v in r.items()}, "corto": fm.corto(r["equipo"]),
                      "slug": ix.equipos.get(r["equipo"]), "forma": f,
                      "forma_txt": "Últimos 5, del más antiguo al más reciente: "
                                   + ", ".join(NOMBRE_RESULTADO[x] for x in f) if f else "Sin partidos"})
    lider = filas[0]
    temp = ix.temporada
    ruta = "posiciones/"
    return Pagina(
        ruta=ruta, plantilla="posiciones.html", tipo="posiciones", seccion="posiciones",
        titulo=f"Tabla de posiciones · {NOMBRE_LIGA} {temp}",
        descripcion=fm.recortar(f"Tabla de posiciones de la {NOMBRE_LIGA} {temp}: {lider['equipo']} lidera con "
                                f"{lider['pts']} puntos tras {lider['pj']} partidos. Incluye partidos adjudicados en mesa "
                                "y los resultados de los últimos 5 partidos de cada equipo."),
        contexto={"filas": filas, "lider": lider, "temporada": temp, "n_adj": n_adj,
                  "ultima_fecha": fm.fecha_corta(d.partidos_todos[d.partidos_todos["temporada"] == temp]["fecha"].max())
                  if len(d.partidos_todos) else None},
        migas=[("Posiciones", ruta)], schema=_lista([(f["equipo"], f"equipo/{f['slug']}/") for f in filas if f["slug"]]))


# ---------------------------------------------------------------- índices
def pagina_equipos(d: Datos, ix: Indice) -> Pagina:
    temp, ruta = ix.temporada, "equipos/"
    equipos = [{"nombre": n, "slug": s, "tiene_stats": bool(len(d.equipos[(d.equipos["temporada"] == temp)
                                                                           & (d.equipos["equipo"] == n)]))}
               for n, s in ix.equipos.items()]
    return Pagina(
        ruta=ruta, plantilla="equipos.html", tipo="equipos", seccion="equipos",
        titulo=f"Equipos de la {NOMBRE_LIGA} {temp}: estadísticas, córners y tarjetas",
        descripcion=fm.recortar(f"Los {len(equipos)} equipos de la {NOMBRE_LIGA} {temp}: forma, goles, córners y tarjetas "
                                "por partido y próximo partido de cada uno."),
        contexto={"equipos": equipos, "temporada": temp}, migas=[("Equipos", ruta)],
        schema=_lista([(e["nombre"], f"equipo/{e['slug']}/") for e in equipos]))


def pagina_arbitros(d: Datos, ix: Indice) -> Pagina:
    temp, ruta = ix.temporada, "arbitros/"
    t = ix.tabla_arbitros.sort_values("arbitro", key=lambda s: s.str.lower(), kind="stable")
    arbitros = [{"nombre": r.arbitro, "slug": ix.arbitros[r.arbitro], "partidos": int(r.partidos),
                 "tarjetas_pp": _f(r.tarjetas_pp), "pct45": _f(r.pct_sobre_linea), "muestra_baja": bool(r.muestra_baja)}
                for r in t.itertuples()]
    return Pagina(
        ruta=ruta, plantilla="arbitros.html", tipo="arbitros", seccion="arbitros",
        titulo=f"Árbitros de la {NOMBRE_LIGA} {temp}: tarjetas por partido",
        descripcion=fm.recortar(f"Los {len(arbitros)} árbitros de la {NOMBRE_LIGA} {temp}: partidos dirigidos, tarjetas por "
                                "partido y porcentaje de partidos con más de 4,5 tarjetas."),
        contexto={"arbitros": arbitros, "temporada": temp, "minimo": ps.MUESTRA_MINIMA_ARBITRO},
        migas=[("Árbitros", ruta)], schema=_lista([(a["nombre"], f"arbitro/{a['slug']}/") for a in arbitros]))


# ---------------------------------------------------------------- historial
ORDEN_OBJETIVO = {"corners": 0, "tarjetas": 1, "goles": 2}


def razon_veredicto(vl: str, vc: str) -> str:
    a, b = str(vl).startswith("mejora"), str(vc).startswith("mejora")
    return ("Superó a las dos referencias" if a and b else "Superó a una referencia, no a las dos" if a or b
            else "No superó a ninguna referencia")


def _lado(slug: str) -> str:
    p = slug.split("_")
    return p[1] if len(p) == 4 else "partido"


def filas_validacion(d: Datos) -> list[dict]:
    """Una fila por mercado de ``validacion_ml``: confiables primero, luego por objetivo y por el orden de la app."""
    if len(d.validacion) == 0:
        return []
    ok = ps.mercados_confiables(d.validacion)
    orden = {s: i for i, s in enumerate(ma.MERCADOS)}
    filas = []
    for r in d.validacion.itertuples():
        filas.append({
            "slug": r.mercado, "etiqueta": ma.etiqueta_mercado(r.mercado), "objetivo": r.objetivo, "n": int(r.n),
            "modelo": r.modelo_elegido, "confiable": r.mercado in ok,
            "razon": razon_veredicto(r.veredicto_liga, r.veredicto_liga_condicion),
            "d_liga": _f(r.delta_liga), "ci_liga": (_f(r.ci_bajo_liga), _f(r.ci_alto_liga)),
            "d_cond": _f(r.delta_liga_condicion), "ci_cond": (_f(r.ci_bajo_liga_condicion), _f(r.ci_alto_liga_condicion)),
            "periodo": getattr(r, "periodo", None)})
    filas.sort(key=lambda f: (not f["confiable"], ORDEN_OBJETIVO.get(f["objetivo"], 9), orden.get(f["slug"], 99)))
    return filas


def _bins(cal: pd.DataFrame, mercado: str, modelo: str) -> list[dict]:
    s = cal[(cal["mercado"] == mercado) & (cal["modelo"] == modelo)].sort_values("bin")
    return [{"p": float(r.p_media), "freq": float(r.frecuencia), "n": int(r.n)} for r in s.itertuples()]


def graficos_calibracion(d: Datos, filas_val: list[dict]) -> list[dict]:
    """Curvas de calibración del modelo elegido en cada mercado de ``CAL_MERCADOS`` frente a la referencia (liga)."""
    if len(d.calibracion) == 0:
        return []
    por_slug = {f["slug"]: f for f in filas_val}
    out = []
    for slug, titulo in CAL_MERCADOS:
        modelo = por_slug.get(slug, {}).get("modelo") or "poisson"
        if modelo not in set(d.calibracion[d.calibracion["mercado"] == slug]["modelo"]):
            modelo = "poisson"
        mod = _bins(d.calibracion, slug, modelo)
        if not mod:
            continue
        ref = _bins(d.calibracion, slug, "liga") if modelo != "liga" else []
        conf = por_slug.get(slug, {}).get("confiable", False)
        out.append({"slug": slug, "titulo": titulo, "confiable": conf, "modelo": NOMBRE_MODELO.get(modelo, modelo),
                    "nota": reglas.nota_calibracion(mod, conf),
                    "svg": graficos.calibracion(mod, ref or None, titulo, NOMBRE_MODELO.get(modelo, modelo),
                                                "Referencia (liga)")})
    return out


def _cuotas_archivadas(d: Datos, fecha, local: str, visita: str) -> dict:
    """Última cuota archivada antes del partido, por mercado (``ma.cuotas_por_mercado``; vacío si no hay)."""
    if len(d.cuotas_archivo) == 0:
        return {}
    return ma.cuotas_por_mercado(ma.cuotas_del_partido(d.cuotas_archivo, fecha, local, visita))


def _brier(pares: list[dict], clave: str) -> float:
    return sum((x[clave] - x["y"]) ** 2 for x in pares) / len(pares)


def _resumen_casa(nombre: str, pares: list[dict]) -> dict:
    bm, bc = _brier(pares, "p"), _brier(pares, "q")
    cerca = sum(1 for x in pares if abs(x["p"] - x["y"]) < abs(x["q"] - x["y"]))
    return {"nombre": nombre, "n": len(pares), "brier_modelo": bm, "brier_casa": bc,
            "brier_modelo_txt": fm.num(bm, 3), "brier_casa_txt": fm.num(bc, 3),
            "gana": "modelo" if bm < bc else "casa" if bc < bm else None,
            "mas_cerca": cerca, "mas_cerca_txt": fm.pct(cerca / len(pares) * 100, 0)}


def modelo_vs_casa(d: Datos) -> dict | None:
    """Modelo frente a la casa en partidos ya jugados: para cada mercado con pronóstico archivado
    (``pronosticos_archivo``) y última cuota archivada antes del partido (``cuotas_archivo``, con probabilidad sin
    margen), el error cuadrático (Brier) del modelo y de la casa frente a lo que pasó. ``None`` si no hay pares."""
    if len(d.archivo) == 0 or len(d.cuotas_archivo) == 0:
        return None
    pares = []
    for (fecha, local, visita), g in d.archivo.groupby(["fecha", "local", "visita"], sort=True):
        cm = _cuotas_archivadas(d, fecha, local, visita)
        if not cm:
            continue
        temp_s = pd.to_numeric(g["temporada"], errors="coerce").dropna()
        temp = int(temp_s.iloc[0]) if len(temp_s) else int(pd.Timestamp(fecha).year)
        res = _resultado_partido(d, {"temporada": temp, "local": local, "visita": visita})
        if res is None:
            continue
        for r in g.itertuples():
            c = cm.get(r.mercado)
            if c is None or c["prob_mercado"] is None:
                continue
            y = resultado_de_mercado(r.mercado, res)
            if y is None:
                continue
            pares.append({"partido": (fecha, local, visita), "obj": ma.objetivo_de(r.mercado), "p": float(r.prob),
                          "q": c["prob_mercado"], "y": 1.0 if y else 0.0, "casa": c["casa"]})
    if not pares:
        return None
    filas = [_resumen_casa(ma.NOMBRE_OBJETIVO[o].capitalize(), [x for x in pares if x["obj"] == o])
             for o in ORDEN_OBJETIVO if any(x["obj"] == o for x in pares)]
    total = _resumen_casa("Todos", pares)
    n_partidos = len({x["partido"] for x in pares})
    casas = sorted({x["casa"] for x in pares})
    if n_partidos < MUESTRA_MINIMA_CASA:
        veredicto = (f"Muestra chica: con {n_partidos} {'partido' if n_partidos == 1 else 'partidos'} no se puede concluir "
                     f"quién predice mejor (hacen falta al menos {MUESTRA_MINIMA_CASA}).")
    elif total["gana"] == "modelo":
        veredicto = "Hasta ahora el modelo tuvo un error algo menor que la casa en estos mercados."
    elif total["gana"] == "casa":
        veredicto = "Hasta ahora la casa tuvo un error menor que el modelo en estos mercados."
    else:
        veredicto = "Hasta ahora el modelo y la casa tuvieron el mismo error."
    return {"filas": filas, "total": total, "n_partidos": n_partidos, "casas": casas, "veredicto": veredicto,
            "muestra_chica": n_partidos < MUESTRA_MINIMA_CASA}


def _fila_dijimos(slug: str, texto: str, f: dict, res: dict, titulo: str, casa: dict | None = None) -> dict:
    cumplido = resultado_de_mercado(slug, res)
    obj, lado = slug.split("_")[0], f["lado"]
    par = res.get(obj) if obj != "ambos" else None
    real = None
    if par is not None and par[0] is not None and par[1] is not None:
        valor = par[0] if lado == "local" else par[1] if lado == "visita" else par[0] + par[1]
        real = f"{int(valor)} {ma.NOMBRE_OBJETIVO[obj]}"
    pm = None if casa is None else casa["prob_mercado"]
    return {"titulo": titulo, "texto": texto, "prob": f["prob"], "prob_txt": fm.pct_prob(f["prob"]),
            "confiable": f["confiable"], "cumplido": cumplido, "real": real,
            "casa": None if casa is None else casa["casa"], "casa_prob": pm,
            "casa_txt": None if casa is None else (fm.pct_prob(pm) if pm is not None else f"cuota {fm.num(casa['cuota'])}")}


def dijimos_y_paso(d: Datos, ix: Indice, rutas_previas: set[str]) -> dict:
    """«Dijimos / pasó»: pronósticos archivados de partidos que ya se jugaron, cruzados con el resultado real.
    Por partido, el número de córners titular, tarjetas +4,5 y goles +2,5. Sin partidos archivados jugados:
    ``fechas`` vacía y la página muestra el estado vacío."""
    vacio = {"fechas": [], "resumen": None}
    if len(d.archivo) == 0:
        return vacio
    ok = ps.mercados_confiables(d.validacion)
    por_fecha: dict = {}
    for (fecha, local, visita), g in d.archivo.groupby(["fecha", "local", "visita"], sort=True):
        temp_s = pd.to_numeric(g["temporada"], errors="coerce").dropna()
        temp = int(temp_s.iloc[0]) if len(temp_s) else ix.temporada
        res = _resultado_partido(d, {"temporada": temp, "local": local, "visita": visita})
        if res is None:
            continue
        filas = {r.mercado: {"slug": r.mercado, "lado": _lado(r.mercado), "prob": float(r.prob),
                             "confiable": r.mercado in ok, "frec_local": None, "frec_visita": None, "liga": None}
                 for r in g.itertuples()}
        jornada = pd.to_numeric(g["jornada"], errors="coerce").dropna()
        jornada = int(jornada.iloc[0]) if len(jornada) else None
        cm = _cuotas_archivadas(d, fecha, local, visita)
        lineas = []
        t = reglas.corners_titular(filas, local, visita)
        if t is not None:
            lineas.append(_fila_dijimos(t["slug"], texto_mercado(filas[t["slug"]], local, visita), {
                **filas[t["slug"]], "confiable": t["confiable"]}, res, "Córners", cm.get(t["slug"])))
        for slug, titulo in (("tarjetas_mas_4.5", "Tarjetas"), ("goles_mas_2.5", "Goles")):
            if slug in filas:
                lineas.append(_fila_dijimos(slug, texto_mercado(filas[slug], local, visita), filas[slug], res, titulo,
                                            cm.get(slug)))
        dia = pd.Timestamp(fecha)
        ruta = f"previa/{ix.equipos.get(local)}-vs-{ix.equipos.get(visita)}-{dia:%Y-%m-%d}/"
        por_fecha.setdefault(jornada, []).append({
            "titulo": f"{local} {res['marcador'].replace('-', '–')} {visita}", "dia": fm.fecha_corta(dia),
            "ruta": ruta if ruta in rutas_previas else None, "filas": lineas,
            # todos los mercados confiables del partido, para el acumulado
            "_confiables": [(f["prob"], resultado_de_mercado(s, res)) for s, f in filas.items() if f["confiable"]]})
    if not por_fecha:
        return vacio
    fechas = []
    todos: list[tuple[float, bool]] = []
    for jornada in sorted(por_fecha, key=lambda j: (j is None, -(j or 0)))[:MAX_FECHAS_DIJIMOS]:
        partidos = por_fecha[jornada]
        conf = [x for p in partidos for x in p["_confiables"] if x[1] is not None]
        todos += conf
        fecha = {"titulo": f"Fecha {jornada}" if jornada is not None else "Fecha sin número", "partidos": partidos,
                 "resumen": None, "con_casa": any(r["casa"] for p in partidos for r in p["filas"])}
        if conf:
            aciertos = sum(1 for _, c in conf if c)
            fecha["resumen"] = (f"En los {len(conf)} pronósticos «mejor que el promedio» de esta fecha, se cumplieron {aciertos} "
                                f"({fm.pct(aciertos / len(conf) * 100, 0)}); dijimos en promedio "
                                f"{fm.pct(sum(p for p, _ in conf) / len(conf) * 100, 0)}.")
        fechas.append(fecha)
    resumen = None
    if todos:
        resumen = {"n": len(todos), "dijimos": sum(p for p, _ in todos) / len(todos),
                   "paso": sum(1 for _, c in todos if c) / len(todos)}
    return {"fechas": fechas, "resumen": resumen}


def pagina_historial(d: Datos, ix: Indice, previas: list[dict]) -> Pagina:
    filas = filas_validacion(d)
    conf = mercados_confiables_texto(d)
    periodo = next((f["periodo"] for f in filas if f["periodo"]), None)
    dp = dijimos_y_paso(d, ix, {p["ruta"] for p in previas})
    ctx = {"filas": filas, "confiables": conf, "n_partidos": max((f["n"] for f in filas), default=None),
           "periodo": periodo, "graficos": graficos_calibracion(d, filas), "dijimos": dp, "casa": modelo_vs_casa(d),
           "muestra_minima_casa": MUESTRA_MINIMA_CASA,
           "validado": fm.fecha_corta(d.validacion["generado"].max()) if len(d.validacion) and d.validacion["generado"].notna().any() else None,
           "temporada": ix.temporada}
    ruta = "historial/"
    n_txt = f"{conf['n']} de {conf['total']}" if filas else "ninguno de"
    return Pagina(
        ruta=ruta, plantilla="historial.html", tipo="historial", seccion="historial",
        titulo=f"¿Qué tan bueno es el modelo? Historial y validación · {NOMBRE_SITIO}",
        descripcion=fm.recortar(f"Validación walk-forward del modelo: {n_txt} mercados son mejores que el promedio de la liga, cuánto mejoran a "
                                "las referencias y qué tan calibradas están sus probabilidades, con los fallos a la vista."),
        contexto=ctx, migas=[("Historial", ruta)])


# ---------------------------------------------------------------- punto de entrada
def construir(d: Datos, ix: Indice, previas: list[dict]) -> list[Pagina]:
    paginas = paginas_fecha(d, ix, previas) + paginas_rankings(d, ix)
    p = pagina_posiciones(d, ix)
    if p is not None:
        paginas.append(p)
    paginas += [pagina_equipos(d, ix), pagina_arbitros(d, ix), pagina_historial(d, ix, previas)]
    return paginas
