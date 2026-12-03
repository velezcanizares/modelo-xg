"""Vuelca a ``datos-reales.json`` lo que necesitan los bocetos x10 (solo lectura de Supabase, clave publishable).

Uso: SUPABASE_URL=... SUPABASE_KEY=... python design/sitio-x10/volcar_datos.py
No escribe en la base. Reutiliza ``sitio.datos`` y las funciones puras de ``app/``.
"""
from __future__ import annotations

import base64
import io
import json
from pathlib import Path

import pandas as pd

import sitio  # noqa: F401 - deja app/ y supabase/ en sys.path
import equipos_stats as eqs
import escudos as lib_escudos
import modelo_app as ma
import posiciones as pos
import previa_stats as ps
import db_supabase
from sitio.datos import cargar_supabase
from sitio import paginas as pg

SALIDA = Path(__file__).resolve().parent / "datos-reales.json"
CONFIABLES_LADO = ["corners_local_mas_3.5", "corners_local_mas_4.5", "corners_local_mas_5.5",
                   "corners_visita_mas_3.5", "corners_visita_mas_4.5"]


def f(x, nd=4):
    return None if x is None or x != x else round(float(x), nd)


def escudo_b64(nombre: str, lado: int = 56) -> str | None:
    ruta = lib_escudos.ruta(nombre)
    if ruta is None:
        return None
    from PIL import Image
    with Image.open(ruta) as im:
        im = im.convert("RGBA")
        im.thumbnail((lado, lado))
        b = io.BytesIO()
        im.save(b, "PNG", optimize=True)
    return base64.b64encode(b.getvalue()).decode("ascii")


def ultimos(eq: pd.DataFrame, equipo: str, n: int = 10) -> list[dict]:
    g = eq[eq["equipo"] == equipo].sort_values("fecha", ascending=False, kind="stable").head(n)
    return [{"fecha": f"{r.fecha:%Y-%m-%d}", "rival": r.rival, "cond": "L" if r.condicion == "local" else "V",
             "c_favor": f(r.corners, 1), "c_contra": f(r.corners_rival, 1), "t_favor": f(r.tarjetas, 1),
             "t_contra": f(r.tarjetas_rival, 1), "gf": int(r.goles), "gc": int(r.goles_rival)}
            for r in g.itertuples()][::-1]


def main() -> None:
    d = cargar_supabase()
    paginas, ix = pg.construir_paginas(d)
    temp = ix.temporada
    previas = [p for p in paginas if p.tipo == "previa" and not p.contexto["jugado"]]
    ok = ps.mercados_confiables(d.validacion)

    # ---- partidos de la fecha (resumen + mercados)
    partidos = []
    for p in sorted(previas, key=lambda x: (x.contexto["dia"], x.contexto["hora"] or "99", x.contexto["local"])):
        c = p.contexto
        L, V = c["local"], c["visita"]
        pr = d.pron[(d.pron["local"] == L) & (d.pron["visita"] == V) & (d.pron["fecha"] == pd.Timestamp(c["dia"]))]
        lam = ma.resumen_lambdas(pr)
        cal = d.calendario[(d.calendario["temporada"] == temp) & (d.calendario["local"] == L)
                           & (d.calendario["visita"] == V) & (d.calendario["fecha"] == pd.Timestamp(c["dia"]))]
        arb = c["arbitro"]
        mercados = [{"slug": m["slug"], "etiqueta": m["etiqueta"], "lado": m["lado"], "prob": f(m["prob"]),
                     "cuota": m["cuota_txt"], "confiable": m["confiable"], "frec_local": f(m["frec_local"], 1),
                     "frec_visita": f(m["frec_visita"], 1), "liga": f(m["liga"], 1)} for m in c["todos"]]
        partidos.append({
            "ruta": p.ruta, "local": L, "visita": V, "dia": f"{c['dia']:%Y-%m-%d}", "hora": c["hora"],
            "estadio": c["estadio"], "arbitro": arb, "jornada": int(pr["jornada"].iloc[0]) if len(pr) else None,
            "lambda": {k: {"local": f(v["local"], 2), "visita": f(v["visita"], 2)} for k, v in lam.items()},
            "mercados": mercados, "resumen": [{"id": r["id"], "texto": r["texto"], "insignia": r["insignia"]}
                                              for r in c["resumen"]],
            "forma": c["forma"], "h2h": c["h2h"], "corners_tarjetas": c["corners_tarjetas"],
            "goles_tabla": c["goles_tabla"], "referencia_tarjetas": c["referencia"],
            "arbitro_datos": c["arbitro_datos"],
            "ultimos10": {"local": ultimos(d.equipos[d.equipos["temporada"] == temp], L),
                          "visita": ultimos(d.equipos[d.equipos["temporada"] == temp], V)},
        })

    # ---- rankings
    eq_t = d.equipos[d.equipos["temporada"] == temp]
    tab = eqs.tablero(eq_t, 9.5, 4.5)
    # local / visita por separado
    por_cond = {}
    for cond in ("local", "visita"):
        t2 = eqs.tablero(eq_t[eq_t["condicion"] == cond], 9.5, 4.5)
        por_cond[cond] = {r.equipo: {"favor": f(r.corners_favor_pp, 2), "contra": f(r.corners_contra_pp, 2)}
                          for r in t2.itertuples()}
    rank = []
    for r in tab.itertuples():
        rank.append({"equipo": r.equipo, "pj": int(r.pj), "c_favor": f(r.corners_favor_pp, 2),
                     "c_contra": f(r.corners_contra_pp, 2), "pct_total_9_5": f(r.pct_corners_partido, 1),
                     "pct_propio_4_5": f(r.pct_corners_propio, 1), "t_pp": f(r.tarjetas_pp, 2),
                     "t_rival_pp": f(r.tarjetas_rival_pp, 2), "pct_t_4_5": f(r.pct_tarjetas_partido, 1),
                     "c_local": por_cond["local"].get(r.equipo), "c_visita": por_cond["visita"].get(r.equipo)})
    arbs = eqs.arbitros(eq_t, 4.5)
    arbitros = [{"arbitro": r.arbitro, "partidos": int(r.partidos), "tarjetas_pp": f(r.tarjetas_pp, 2),
                 "pct_4_5": f(r.pct_sobre_linea, 1), "muestra_baja": bool(r.muestra_baja)}
                for r in arbs.itertuples()]
    liga = eqs.kpis_liga(eq_t, 9.5, 4.5)

    # ---- posiciones (partidos jugados sin ADJ: aproximación de la tabla oficial)
    tabla = pos.tabla(d.partidos, d.calendario, temp)
    pj_sorted = d.partidos[d.partidos["temporada"] == temp].sort_values("fecha")
    forma = {}
    for eq in tabla["equipo"]:
        s = pj_sorted[(pj_sorted["local"] == eq) | (pj_sorted["visita"] == eq)].tail(5)
        res = []
        for r in s.itertuples():
            mio, su = (r.goles_local, r.goles_visita) if r.local == eq else (r.goles_visita, r.goles_local)
            res.append("G" if mio > su else "E" if mio == su else "P")
        forma[eq] = res
    posiciones = [{**{k: (int(v) if k != "equipo" else v) for k, v in r.items()}, "forma": forma[r["equipo"]]}
                  for r in tabla.to_dict("records")]

    # ---- validación y calibración
    val = d.validacion.copy()
    validacion = []
    for r in val.itertuples():
        validacion.append({"mercado": r.mercado, "etiqueta": ma.etiqueta_mercado(r.mercado), "objetivo": r.objetivo,
                           "n": int(r.n), "modelo": r.modelo_elegido, "ll_liga": f(r.ll_liga, 4),
                           "ll_liga_cond": f(r.ll_liga_condicion, 4), "ll_poisson": f(r.ll_poisson, 4),
                           "delta_liga": f(r.delta_liga, 4), "ci_liga": [f(r.ci_bajo_liga, 4), f(r.ci_alto_liga, 4)],
                           "delta_cond": f(r.delta_liga_condicion, 4),
                           "ci_cond": [f(r.ci_bajo_liga_condicion, 4), f(r.ci_alto_liga_condicion, 4)],
                           "veredicto_liga": r.veredicto_liga, "veredicto_cond": r.veredicto_liga_condicion,
                           "confiable": r.mercado in ok, "periodo": r.periodo})
    cal_df = db_supabase.leer("calibracion_ml")
    calibracion = {}
    if len(cal_df):
        for col in ("bin", "p_media", "frecuencia", "n"):
            cal_df[col] = pd.to_numeric(cal_df[col], errors="coerce")
        for slug in ("corners_local_mas_4.5", "corners_visita_mas_4.5", "goles_mas_2.5", "tarjetas_mas_4.5",
                     "corners_mas_9.5"):
            s = cal_df[cal_df["mercado"] == slug]
            elegido = s["modelo"].unique().tolist()
            # el modelo del veredicto (poisson para los confiables; si no, el elegido por validación)
            m = "poisson" if "poisson" in elegido else elegido[0]
            calibracion[slug] = {"modelos": elegido, "modelo": m, "bins": [
                {"bin": int(r.bin), "p": f(r.p_media), "freq": f(r.frecuencia), "n": int(r.n)}
                for r in s[s["modelo"] == m].sort_values("bin").itertuples()]}
    arch = db_supabase.leer("pronosticos_archivo", liga="CHI")

    escudos = {}
    nombres = set(posiciones_e["equipo"] for posiciones_e in posiciones)
    for n in nombres:
        escudos[n] = escudo_b64(n)

    out = {"generado": f"{d.ahora:%Y-%m-%d %H:%M}", "temporada": temp, "liga_kpis": {k: f(v, 2) for k, v in liga.items()},
           "partidos": partidos, "ranking_equipos": rank, "ranking_arbitros": arbitros, "posiciones": posiciones,
           "validacion": validacion, "calibracion": calibracion, "confiables": sorted(ok),
           "archivo_filas": int(len(arch)), "juego_responsable": __import__("juego_responsable").TEXTO}
    (SALIDA.parent / "escudos-56px.json").write_text(json.dumps(escudos, ensure_ascii=False), encoding="utf-8")
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("ok", SALIDA, SALIDA.stat().st_size, "bytes;", len(partidos), "partidos;", len(rank), "equipos;",
          len(arbitros), "árbitros; calibración:", list(calibracion))


if __name__ == "__main__":
    main()
