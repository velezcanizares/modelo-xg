"""Contenido de cada página del sitio: arma los contextos a partir de ``Datos`` reutilizando los cálculos
puros de ``app/`` (``previa_stats``, ``equipos_stats``, ``modelo_app``). No escribe archivos ni conoce HTML.

Cada página es un ``Pagina``: ruta (carpeta con ``index.html``), plantilla, contexto, textos SEO y migas.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

import equipos_stats as eqs
import estadisticas as est
import modelo_app as ma
import previa_stats as ps
from sitio import formato as fm
from sitio.config import (DIAS_SIN_JORNADA_JUGADOS, JORNADAS_JUGADAS, LIGA, LINEA_TARJETAS_ARBITRO, NOMBRE_LIGA,
                          NOMBRE_SITIO, ZONA)
from sitio.datos import Datos
from sitio.slugs import Registro

SECCIONES_MERCADO = {  # id de la pregunta -> títulos y mercados que muestra (el resto sale de ``informe``)
    "q-corners": ["corners_local_mas_3.5", "corners_local_mas_4.5", "corners_local_mas_5.5",
                  "corners_visita_mas_3.5", "corners_visita_mas_4.5", "corners_visita_mas_5.5",
                  "corners_mas_8.5", "corners_mas_9.5", "corners_mas_10.5"],
    "q-tarjetas": ["tarjetas_mas_3.5", "tarjetas_mas_4.5", "tarjetas_mas_5.5", "tarjetas_local_mas_1.5",
                   "tarjetas_local_mas_2.5", "tarjetas_visita_mas_1.5", "tarjetas_visita_mas_2.5"],
    "q-goles": ["goles_mas_1.5", "goles_mas_2.5", "goles_mas_3.5", "goles_local_mas_0.5", "goles_local_mas_1.5",
                "goles_visita_mas_0.5", "goles_visita_mas_1.5"],
    "q-ambos": ["ambos_marcan"],
}
ORDEN_RESUMEN = ["q-corners", "q-tarjetas", "q-goles", "q-ambos", "q-forma", "q-h2h", "q-minutos"]
CLASE_INSIGNIA = {ps.CONFIABLE: "ok", ps.CONFIABLE_EN_PARTE: "ok-parte", ps.ORIENTATIVO: "or", ps.DATOS_REALES: "re"}
MIN_PARTIDOS_PAGINA = 1


@dataclass
class Pagina:
    ruta: str                    # carpeta relativa ("" = inicio, "previa/x/"); el archivo es <ruta>index.html
    plantilla: str
    titulo: str
    descripcion: str
    tipo: str                    # inicio | previa | equipo | equipo_corners | equipo_tarjetas | arbitro | error
    contexto: dict = field(default_factory=dict)
    migas: list[tuple[str, str]] = field(default_factory=list)   # (nombre, ruta) sin el inicio
    schema: dict = field(default_factory=dict)
    lastmod: str | None = None
    indexable: bool = True
    og_tipo: str = "website"


def _f(v):
    """NaN/NA -> None; número de numpy -> float de Python."""
    if v is None or v is pd.NA or v is pd.NaT:
        return None
    try:
        return None if v != v else (float(v) if not isinstance(v, (str, bool, int)) else v)
    except (TypeError, ValueError):
        return v


def _vacio(v) -> bool:
    return v is None or (isinstance(v, float) and v != v) or (not isinstance(v, str) and pd.isna(v)) \
        or str(v).strip() == ""


# ---------------------------------------------------------------- partidos a publicar
def temporada_actual(d: Datos) -> int:
    """Temporada del próximo partido por jugar; si no hay, la última con partidos jugados."""
    prox = ps.por_jugar(d.calendario, d.hoy)
    if len(prox):
        return int(prox["temporada"].iloc[0])
    return int(d.partidos["temporada"].max()) if len(d.partidos) else int(d.hoy.year)


def _filas_desde_pron(d: Datos) -> pd.DataFrame:
    """Respaldo si el calendario no trae partidos por jugar: la próxima fecha de ``pronosticos_ml``."""
    if len(d.pron) == 0:
        return pd.DataFrame(columns=ps.COLUMNAS_PARTIDO)
    p = d.pron[d.pron["fecha"] >= d.hoy].drop_duplicates(["fecha", "local", "visita"]).copy()
    if len(p) == 0:
        return pd.DataFrame(columns=ps.COLUMNAS_PARTIDO)
    p = p.sort_values(["fecha", "local"], kind="stable")
    p = p[p["fecha"] < p["fecha"].min() + pd.Timedelta(days=ps.DIAS_SIN_JORNADA)]
    out = pd.DataFrame({"temporada": p["temporada"].astype("int64"), "jornada": p["jornada"].astype("Int64"),
                        "fecha": p["fecha"], "hora": None, "local": p["local"], "visita": p["visita"],
                        "estadio": None, "arbitro": None})
    out["etiqueta"] = [ps.etiqueta_partido(l, v, f, None) for l, v, f in zip(out["local"], out["visita"], out["fecha"])]
    return out.reset_index(drop=True)


def partidos_por_jugar(d: Datos) -> pd.DataFrame:
    """Partidos de la próxima fecha (``ps.proxima_jornada``), con respaldo en los pronósticos."""
    prox = ps.proxima_jornada(d.calendario, d.hoy)
    return prox if len(prox) else _filas_desde_pron(d)


def partidos_jugados(d: Datos, temporada: int, excluir_jornada=None) -> pd.DataFrame:
    """Partidos con marcador de las últimas ``JORNADAS_JUGADAS`` jornadas jugadas de la temporada (sin jornada en el
    calendario: los últimos ``DIAS_SIN_JORNADA_JUGADOS`` días)."""
    cal = d.calendario
    if len(cal) == 0:
        return pd.DataFrame(columns=ps.COLUMNAS_PARTIDO)
    con_marcador = cal["marcador"].notna() & (cal["marcador"].astype(str).str.strip() != "")
    sel = cal[con_marcador & (cal["temporada"] == temporada) & cal["fecha"].notna()
              & (cal["fecha"] < d.hoy + pd.Timedelta(days=1))].copy()
    sel["jornada"] = pd.to_numeric(sel["wk"], errors="coerce").astype("Int64")
    if sel["jornada"].notna().any():
        jornadas = sorted(sel["jornada"].dropna().unique(), reverse=True)
        if excluir_jornada is not None and not pd.isna(excluir_jornada):
            jornadas = [j for j in jornadas if j != excluir_jornada]
        sel = sel[sel["jornada"].isin(jornadas[:JORNADAS_JUGADAS])]
    else:
        sel = sel[sel["fecha"] >= d.hoy - pd.Timedelta(days=DIAS_SIN_JORNADA_JUGADOS)]
    sel["etiqueta"] = [ps.etiqueta_partido(l, v, f, h) for l, v, f, h in
                       zip(sel["local"], sel["visita"], sel["fecha"], sel["hora"])]
    return sel.sort_values(["fecha", "hora", "local"], kind="stable")[ps.COLUMNAS_PARTIDO].reset_index(drop=True)


# ---------------------------------------------------------------- mercados
def resultado_de_mercado(slug: str, res: dict) -> bool | None:
    """¿Se cumplió el mercado? ``res``: ``{"goles": (local, visita), "corners": …, "tarjetas": …}`` (``None`` si falta)."""
    if slug == "ambos_marcan":
        g = res.get("goles")
        return None if g is None else bool(g[0] > 0 and g[1] > 0)
    partes = slug.split("_")
    par = res.get(partes[0])
    if par is None or par[0] is None or par[1] is None:
        return None
    valor = (par[0] if partes[1] == "local" else par[1]) if len(partes) == 4 else par[0] + par[1]
    return bool(valor > float(partes[-1]))


def _resultado_partido(d: Datos, fila) -> dict | None:
    """Marcador, córners y tarjetas reales de un partido jugado (``None`` si no está en la base de partidos)."""
    p = d.partidos[(d.partidos["temporada"] == fila["temporada"]) & (d.partidos["local"] == fila["local"])
                   & (d.partidos["visita"] == fila["visita"])]
    if len(p) == 0:
        return None
    gl, gv = int(p["goles_local"].iloc[0]), int(p["goles_visita"].iloc[0])
    res = {"goles": (gl, gv), "corners": None, "tarjetas": None, "marcador": f"{gl}-{gv}"}
    e = d.equipos[(d.equipos["temporada"] == fila["temporada"]) & (d.equipos["local"] == fila["local"])
                  & (d.equipos["visita"] == fila["visita"])]
    if len(e) == 2:
        loc, vis = e[e["equipo"] == fila["local"]], e[e["equipo"] == fila["visita"]]
        if len(loc) and len(vis):
            res["corners"] = (_f(loc["corners"].iloc[0]), _f(vis["corners"].iloc[0]))
            res["tarjetas"] = (int(loc["tarjetas"].iloc[0]), int(vis["tarjetas"].iloc[0]))
    return res


def _fila_mercado(m: pd.Series, cuota: float | None, res: dict | None) -> dict:
    prob = _f(m["prob"])
    insignia = ps.SIN_PRONOSTICO if prob is None else (ps.CONFIABLE if m["confiable"] else ps.ORIENTATIVO)
    lado = m["lado"]
    return {"slug": m["mercado"], "etiqueta": m["etiqueta"], "lado": lado, "prob": prob,
            "prob_txt": fm.pct(None if prob is None else prob * 100),
            "menos_txt": fm.pct(None if prob is None else (1 - prob) * 100),
            "cuota_txt": fm.num(cuota), "confiable": bool(m["confiable"]),
            "insignia": insignia, "clase": CLASE_INSIGNIA.get(insignia, "re") if prob is not None else "re",
            "frec_local": _f(m["frec_local"]), "frec_visita": _f(m["frec_visita"]), "liga": _f(m["liga"]),
            "cumplido": None if res is None else resultado_de_mercado(m["mercado"], res)}


# ---------------------------------------------------------------- equipos y árbitros (registros)
class Indice:
    """Slugs de equipos y árbitros del sitio y escudos usados."""

    def __init__(self, d: Datos, temporada: int):
        self.temporada = temporada
        nombres = set()
        for df in (d.partidos, d.calendario):
            if len(df):
                s = df[df["temporada"] == temporada]
                nombres |= set(s["local"]) | set(s["visita"])
        self.reg_equipos, self.reg_arbitros = Registro("equipos"), Registro("árbitros")
        self.equipos = {n: self.reg_equipos.asignar(n) for n in sorted(nombres, key=lambda x: (str(x).lower(), x))}
        eq_temp = d.equipos[d.equipos["temporada"] == temporada]
        tabla = eqs.arbitros(eq_temp, LINEA_TARJETAS_ARBITRO) if len(eq_temp) else pd.DataFrame(columns=["arbitro"])
        self.tabla_arbitros = tabla
        self.arbitros = {n: self.reg_arbitros.asignar(n)
                         for n in sorted(tabla["arbitro"], key=lambda x: (str(x).lower(), x))}


# ---------------------------------------------------------------- previa
def ruta_previa(ix: Indice, local: str, visita: str, dia) -> str:
    return f"previa/{ix.equipos[local]}-vs-{ix.equipos[visita]}-{pd.Timestamp(dia):%Y-%m-%d}/"


def _forma_filas(df: pd.DataFrame) -> list[dict]:
    return [{"fecha": fm.fecha_corta(r.fecha), "rival": r.rival, "cond": r.condicion, "marcador": r.marcador,
             "resultado": r.resultado, "corners": _f(r.corners_total), "tarjetas": _f(r.tarjetas_total)}
            for r in df.itertuples()]


def contexto_previa(d: Datos, ix: Indice, fila, jugado: bool) -> Pagina:
    """Página de la previa de un partido (por jugar o ya jugado)."""
    L, V, temp = fila["local"], fila["visita"], int(fila["temporada"])
    dia, hora = ps.a_hora_chile(fila["fecha"], fila["hora"], ps.zona_liga(LIGA))
    if jugado:  # solo lo que se sabía antes del partido
        antes = lambda df: df[df["fecha"] < pd.Timestamp(fila["fecha"]).normalize()]  # noqa: E731
        partidos, equipos, eventos, pron = antes(d.partidos), antes(d.equipos), antes(d.eventos), d.archivo
    else:
        partidos, equipos, eventos, pron = d.partidos, d.equipos, d.eventos, d.pron
    inf = ps.informe(fila, partidos, equipos, eventos, pron, d.validacion, str, ps.zona_liga(LIGA))
    res = _resultado_partido(d, fila) if jugado else None
    tabla_cuotas = ma.tabla_mercados(inf["pronostico"], d.validacion) if inf["con_pronostico"] else None
    cuota = ({} if tabla_cuotas is None else dict(zip(tabla_cuotas["mercado"], tabla_cuotas["cuota_justa"])))
    m = inf["mercados"].set_index("mercado", drop=False)
    filas = {s: _fila_mercado(m.loc[s], _f(cuota.get(ma.etiqueta_mercado(s))), res) for s in ma.MERCADOS}
    bloques = {k: [filas[s] for s in slugs] for k, slugs in SECCIONES_MERCADO.items()}
    resumen = {r["id"]: r for r in inf["resumen"]}
    preguntas = {a: q for a, q, _ in ps.PREGUNTAS}
    resumen_lista = [{"id": i, "pregunta": preguntas[i], "insignia": resumen[i]["insignia"],
                      "clase": CLASE_INSIGNIA.get(resumen[i]["insignia"], "re"), "texto": resumen[i]["texto"]}
                     for i in ORDEN_RESUMEN]
    h2h = inf["cara_a_cara"]
    arb = inf["arbitro"]
    nombre_arb = None if arb is None else arb["nombre"]
    ruta = ruta_previa(ix, L, V, dia)
    enc = inf["encabezado"]
    marcador_txt = f"{L} {res['marcador'].replace('-', '–')} {V}" if res else None
    if jugado and res:
        titulo = f"{L} {res['marcador']} {V}: resultado y qué dijo el modelo · {fm.fecha_corta(dia)}"
        desc = (f"{L} {res['marcador']} {V} (jornada {enc['jornada'].split(' · ')[0]}, "
                f"{fm.fecha_larga(dia)}): resultado, córners, tarjetas y qué había pronosticado el modelo antes del partido.")
    else:
        titulo = f"{L} vs {V}: pronóstico, córners y tarjetas · {fm.fecha_corta(dia)}"
        desc = (f"Previa de {L} vs {V} ({fm.fecha_larga(dia)}"
                f"{'' if hora is None else ', ' + hora + ' h de Chile'}): pronóstico del modelo para córners por equipo, "
                "tarjetas, goles y ambos marcan, árbitro, forma reciente y cuotas justas.")
    contexto = {
        "local": L, "visita": V, "dia": dia, "fecha_txt": enc["fecha"], "hora": hora, "estadio": enc["estadio"],
        "jornada_txt": "Jornada " + enc["jornada"], "arbitro": enc["arbitro"], "arbitro_slug": ix.arbitros.get(nombre_arb),
        "jugado": jugado, "resultado": res, "marcador_txt": marcador_txt,
        "con_pronostico": inf["con_pronostico"], "resumen": resumen_lista,
        "conclusiones": inf["conclusiones"], "bloques": bloques, "todos": [filas[s] for s in ma.MERCADOS],
        "minutos": inf["minutos"], "forma": {k: _forma_filas(v) for k, v in inf["forma"].items()},
        "h2h": {"resumen": h2h["resumen"], "partidos": [
            {"fecha": fm.fecha_corta(r.fecha), "local": r.local, "visita": r.visita, "marcador": r.marcador}
            for r in h2h["partidos"].head(5).itertuples()]},
        "arbitro_datos": arb, "referencia": inf["referencia_tarjetas"],
        "avisos": ps.avisos_pocos_datos(partidos, temp, [L, V]) if len(partidos) else [],
        "corners_tarjetas": inf["corners_tarjetas"].to_dict("records"), "goles_tabla": inf["goles"].to_dict("records"),
        "temporada": temp, "fuente_mercados_txt": "validación walk-forward del modelo",
    }
    return Pagina(ruta=ruta, plantilla="previa.html", titulo=titulo, descripcion=fm.recortar(desc), tipo="previa",
                  contexto=contexto, migas=[(f"{L} vs {V}", ruta)],
                  schema={"local": L, "visita": V, "inicio": fm.iso_chile(dia, hora), "estadio": None
                          if enc["estadio"] == "—" else enc["estadio"], "jugado": jugado},
                  lastmod=None, og_tipo="article")


# ---------------------------------------------------------------- equipos
def _kpis(df: pd.DataFrame, equipo: str) -> dict:
    return {k["clave"]: k for k in eqs.ficha_kpis(df, equipo)}


def _por_condicion(eq: pd.DataFrame, equipo: str, col: str, col_rival: str) -> list[dict]:
    filas = []
    for cond, nombre in (("local", "De local"), ("visita", "De visita")):
        g = eq[(eq["equipo"] == equipo) & (eq["condicion"] == cond)]
        favor = None if not len(g) else _f(g[col].mean())
        contra = None if not len(g) else _f(g[col_rival].mean())
        filas.append({"nombre": nombre, "pj": len(g), "favor": favor, "contra": contra,
                      "total": None if favor is None or contra is None else favor + contra})
    g = eq[eq["equipo"] == equipo]
    favor, contra = (_f(g[col].mean()), _f(g[col_rival].mean())) if len(g) else (None, None)
    filas.append({"nombre": "Todos los partidos", "pj": len(g), "favor": favor, "contra": contra,
                  "total": None if favor is None or contra is None else favor + contra})
    return filas


def _lineas(tabla: pd.DataFrame, secciones: list[str]) -> list[dict]:
    t = tabla[tabla["seccion"].isin(secciones)]
    return [{"seccion": r.seccion, "linea": r.linea_txt, "equipo": _f(r.equipo_pct), "liga": _f(r.liga_pct),
             "historico": _f(r.historico_pct)} for r in t.itertuples()]


def _ultimos(eq: pd.DataFrame, equipo: str, n: int, cols: tuple[str, str]) -> list[dict]:
    g = eq[eq["equipo"] == equipo].sort_values("fecha", ascending=False, kind="stable").head(n)
    return [{"fecha": fm.fecha_corta(r.fecha), "rival": r.rival, "cond": "L" if r.condicion == "local" else "V",
             "favor": _f(getattr(r, cols[0])), "contra": _f(getattr(r, cols[1])),
             "marcador": f"{int(r.goles)}-{int(r.goles_rival)}"} for r in g.itertuples()]


def _proximo(previas: list[dict], equipo: str) -> dict | None:
    for p in previas:
        if equipo in (p["local"], p["visita"]) and not p["jugado"]:
            return p
    return None


def paginas_equipo(d: Datos, ix: Indice, equipo: str, previas: list[dict]) -> list[Pagina]:
    temp = ix.temporada
    slug_eq = ix.equipos[equipo]
    p_temp = d.partidos[d.partidos["temporada"] == temp]
    eq_temp = d.equipos[d.equipos["temporada"] == temp]
    eq_hist = d.equipos[d.equipos["temporada"] < temp]
    g_temp = ps.filas_goles(p_temp, eq_temp)
    tiene = len(eq_temp) > 0 and equipo in set(eq_temp["equipo"])
    juega = len(g_temp) > 0 and equipo in set(g_temp["equipo"])
    prox = _proximo(previas, equipo)
    base = f"equipo/{slug_eq}/"
    ruta_prox = None if prox is None else prox["ruta"]
    comunes = {"equipo": equipo, "slug": slug_eq, "temporada": temp, "prox": prox, "ruta_prox": ruta_prox,
               "tiene_stats": tiene, "pj": 0}
    paginas = []

    # --- resumen
    ctx = dict(comunes)
    if juega:
        mios = g_temp[g_temp["equipo"] == equipo]
        ctx["pj"] = len(mios)
        ctx["g"], ctx["e"], ctx["p"] = (int((mios["goles"] > mios["goles_rival"]).sum()),
                                        int((mios["goles"] == mios["goles_rival"]).sum()),
                                        int((mios["goles"] < mios["goles_rival"]).sum()))
        ctx["gf"], ctx["gc"] = int(mios["goles"].sum()), int(mios["goles_rival"].sum())
        forma = eqs.forma_reciente(g_temp, equipo, 5)
        ctx["forma"] = _forma_filas(forma)
        ctx["frase_forma"] = eqs.frase_forma(forma)
        ficha = eqs.ficha_goles(g_temp, equipo, None)
        ctx["goles"] = [{"etiqueta": r.etiqueta, "seccion": r.seccion, "equipo": _f(r.equipo), "liga": _f(r.liga)}
                        for r in ficha.itertuples()]
    if tiene:
        k = _kpis(eq_temp, equipo)
        ctx["kpis"] = [{"clave": c, "valor": k[c]["valor"], "liga": k[c]["liga"], "puesto": k[c]["puesto"],
                        "total": k[c]["total"], "dif_pct": _f(k[c]["dif_pct"]), "etiqueta": et}
                       for c, et in (("corners_favor_pp", "Córners a favor por partido"),
                                     ("tarjetas_pp", "Tarjetas por partido"),
                                     ("arco_favor_pp", "Tiros al arco por partido"),
                                     ("faltas_pp", "Faltas por partido"))]
    ctx["base_pronostico"] = _mercados_equipo(prox, equipo, "corners") + _mercados_equipo(prox, equipo, "tarjetas")
    paginas.append(Pagina(
        ruta=base, plantilla="equipo.html", tipo="equipo", contexto=ctx,
        titulo=f"{equipo} {temp}: estadísticas, forma y próximo partido · {NOMBRE_LIGA}",
        descripcion=fm.recortar(f"{equipo} en la {NOMBRE_LIGA} {temp}: forma reciente, goles, córners y tarjetas por "
                                "partido, ranking frente a la liga y pronóstico del modelo para su próximo partido."),
        migas=[(equipo, base)], schema={"nombre": equipo}))
    if not tiene:
        return paginas

    # --- córners y tarjetas
    for clave, nombre, favor, contra, secciones, cols in (
            ("corners", "Córners", "corners", "corners_rival", ["Córners · partido", "Córners · propios"],
             ("corners", "corners_rival")),
            ("tarjetas", "Tarjetas", "tarjetas", "tarjetas_rival", ["Tarjetas · partido", "Tarjetas · propias"],
             ("tarjetas", "tarjetas_rival"))):
        k = _kpis(eq_temp, equipo)
        lineas = eqs.ficha_lineas(eq_temp, equipo, eq_hist if len(eq_hist) else None)
        valores = eqs.ficha_valores(eq_temp, equipo, None)
        faltas = [{"etiqueta": r.etiqueta, "equipo": _f(r.equipo), "liga": _f(r.liga)} for r in valores.itertuples()
                  if r.seccion == "Faltas"] if clave == "tarjetas" else []
        ctx = dict(comunes)
        ctx.update({"nombre_mercado": nombre, "clave": clave,
                    "puesto": k["corners_favor_pp" if clave == "corners" else "tarjetas_pp"],
                    "condicion": _por_condicion(eq_temp, equipo, favor, contra),
                    "lineas": _lineas(lineas, secciones), "faltas": faltas,
                    "ultimos": _ultimos(eq_temp, equipo, 8, cols),
                    "pronostico": _mercados_equipo(prox, equipo, clave),
                    "liga_pp": _f(eq_temp[favor].mean()), "pj": int((eq_temp["equipo"] == equipo).sum())})
        ruta = f"{base}{clave}/"
        art = "los" if clave == "tarjetas" else "los"
        paginas.append(Pagina(
            ruta=ruta, plantilla="equipo_mercado.html", tipo=f"equipo_{clave}", contexto=ctx,
            titulo=f"{nombre} de {equipo} {temp}: a favor, en contra y % sobre línea",
            descripcion=fm.recortar(f"{nombre} de {equipo} en {temp}: promedio a favor y en contra, de local y de "
                                    f"visita, porcentaje de partidos sobre las líneas típicas y últimos partidos"
                                    f"{', más lo que dice el modelo para su próximo partido' if prox else ''}."),
            migas=[(equipo, base), (nombre, ruta)], schema={"nombre": equipo}))
    return paginas


def _mercados_equipo(prox: dict | None, equipo: str, objetivo: str) -> list[dict]:
    """Mercados propios del equipo (córners o tarjetas) en su próximo partido, tomados de la previa ya armada."""
    if prox is None or not prox["contexto"]["con_pronostico"]:
        return []
    lado = "local" if prox["local"] == equipo else "visita"
    return [dict(f, rival=prox["visita"] if lado == "local" else prox["local"])
            for f in prox["contexto"]["todos"] if f["lado"] == lado and f["slug"].startswith(objetivo)]


# ---------------------------------------------------------------- árbitros
def pagina_arbitro(d: Datos, ix: Indice, nombre: str, previas: list[dict]) -> Pagina:
    temp = ix.temporada
    info = ps.arbitro(d.equipos, nombre, temp)
    ref = ps.referencia_liga_tarjetas(d.equipos, temp)
    suyos = d.equipos[d.equipos["arbitro"] == nombre]
    u = eqs.partidos_unicos(suyos[suyos["temporada"] == temp]) if len(suyos) else suyos
    u = u.sort_values("fecha", ascending=False, kind="stable").head(10) if len(u) else u
    ultimos = [{"fecha": fm.fecha_corta(r.fecha), "local": r.local, "visita": r.visita,
                "tarjetas": int(r.tarjetas_total), "marcador": f"{int(r.goles) if r.equipo == r.local else int(r.goles_rival)}"
                f"-{int(r.goles_rival) if r.equipo == r.local else int(r.goles)}"} for r in u.itertuples()]
    designados = [p for p in previas if p["contexto"]["arbitro"] == nombre and not p["jugado"]]
    t = info["temporada"]
    dif = None if t["tarjetas_pp"] is None or ref["temporada"]["tarjetas_pp"] is None \
        else t["tarjetas_pp"] - ref["temporada"]["tarjetas_pp"]
    ruta = f"arbitro/{ix.arbitros[nombre]}/"
    return Pagina(
        ruta=ruta, plantilla="arbitro.html", tipo="arbitro",
        titulo=f"{nombre}: tarjetas por partido y % sobre 4,5 · árbitro {temp}",
        descripcion=fm.recortar(f"{nombre}, árbitro de la {NOMBRE_LIGA} {temp}: tarjetas por partido, porcentaje de "
                                f"partidos con más de 4,5 tarjetas, comparación con la liga y últimos partidos "
                                f"dirigidos ({t['partidos']} en la temporada)."),
        contexto={"nombre": nombre, "temporada": temp, "info": info, "ref": ref, "dif": dif,
                  "minimo": ps.MUESTRA_MINIMA_ARBITRO, "ultimos": ultimos, "designados": designados,
                  "linea": LINEA_TARJETAS_ARBITRO}, migas=[(nombre, ruta)], schema={"nombre": nombre})


# ---------------------------------------------------------------- inicio
def _tarjeta_partido(p: dict) -> dict:
    c = p["contexto"]
    return {"local": c["local"], "visita": c["visita"], "hora": c["hora"], "estadio": c["estadio"],
            "arbitro": c["arbitro"], "ruta": p["ruta"], "marcador": None if c["resultado"] is None
            else c["resultado"]["marcador"].replace("-", "–"), "dia": c["dia"]}


def _grupos_por_dia(previas: list[dict]) -> list[dict]:
    grupos: list[dict] = []
    for p in sorted(previas, key=lambda x: (x["contexto"]["dia"], x["contexto"]["hora"] or "99:99", x["local"])):
        t = _tarjeta_partido(p)
        if not grupos or grupos[-1]["dia"] != t["dia"]:
            grupos.append({"dia": t["dia"], "titulo": ps.titulo_dia(t["dia"]), "partidos": []})
        grupos[-1]["partidos"].append(t)
    return grupos


def mercados_confiables_texto(d: Datos) -> dict:
    """Mercados que superaron a las dos referencias en la validación, agrupados por objetivo, en texto."""
    ok = ps.mercados_confiables(d.validacion)
    por_obj: dict[str, list[str]] = {}
    for slug in ma.MERCADOS:
        if slug in ok:
            por_obj.setdefault(ma.NOMBRE_OBJETIVO[ma.objetivo_de(slug)], []).append(ma.etiqueta_mercado(slug).lower())
    return {"n": len(ok), "por_objetivo": por_obj,
            "periodo": (str(d.validacion["periodo"].dropna().iloc[0])
                        if len(d.validacion) and "periodo" in d.validacion and d.validacion["periodo"].notna().any()
                        else None)}


def pagina_inicio(d: Datos, ix: Indice, previas: list[dict]) -> Pagina:
    prox = [p for p in previas if not p["jugado"]]
    jug = [p for p in previas if p["jugado"]]
    jornada = prox[0]["contexto"]["jornada_txt"].split(" · ")[0].replace("Jornada ", "") if prox else None
    ctx = {"proximos": _grupos_por_dia(prox), "jugados": _grupos_por_dia(jug), "jornada": jornada,
           "n_proximos": len(prox), "equipos": [{"nombre": n, "slug": s} for n, s in ix.equipos.items()],
           "arbitros": [{"nombre": r.arbitro, "slug": ix.arbitros[r.arbitro], "partidos": int(r.partidos)}
                        for r in ix.tabla_arbitros.sort_values("arbitro").itertuples()],
           "confiables": mercados_confiables_texto(d), "temporada": ix.temporada}
    return Pagina(
        ruta="", plantilla="inicio.html", tipo="inicio", contexto=ctx,
        titulo=f"Pronósticos {NOMBRE_LIGA}: córners, tarjetas y goles · {NOMBRE_SITIO}",
        descripcion=fm.recortar(f"Previas y pronósticos de la próxima fecha de la {NOMBRE_LIGA}: córners por equipo, "
                                "tarjetas, goles, árbitros y forma de los equipos, con un modelo estadístico "
                                "validado y sus límites a la vista."))


def pagina_404() -> Pagina:
    return Pagina(ruta="404.html", plantilla="404.html", tipo="error", titulo=f"Página no encontrada · {NOMBRE_SITIO}",
                  descripcion="La página que buscas no existe o ya no está publicada.", indexable=False)


# ---------------------------------------------------------------- todo el sitio
def construir_paginas(d: Datos) -> tuple[list[Pagina], Indice]:
    """Todas las páginas del sitio (sin el 404, que se agrega al escribir) y el índice de slugs."""
    temp = temporada_actual(d)
    ix = Indice(d, temp)
    por_jugar = partidos_por_jugar(d)
    jornada = por_jugar["jornada"].iloc[0] if len(por_jugar) else None
    jugados = partidos_jugados(d, temp, excluir_jornada=jornada)
    previas: list[dict] = []
    vistos: set[str] = set()
    for df, jugado in ((por_jugar, False), (jugados, True)):
        for fila in df.to_dict("records"):
            if fila["local"] not in ix.equipos or fila["visita"] not in ix.equipos:
                continue
            pag = contexto_previa(d, ix, fila, jugado)
            if pag.ruta in vistos:
                continue
            vistos.add(pag.ruta)
            previas.append({"ruta": pag.ruta, "local": pag.contexto["local"], "visita": pag.contexto["visita"],
                            "jugado": jugado, "contexto": pag.contexto, "pagina": pag})
    paginas = [pagina_inicio(d, ix, previas)] + [p["pagina"] for p in previas]
    for equipo in ix.equipos:
        paginas += paginas_equipo(d, ix, equipo, previas)
    for nombre in ix.arbitros:
        paginas.append(pagina_arbitro(d, ix, nombre, previas))
    return paginas, ix
