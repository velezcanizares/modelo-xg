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
from sitio import formato as fm, graficos, reglas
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
    tipo: str                    # inicio | previa | equipo | equipo_corners | equipo_tarjetas | arbitro | fecha |
                                 # ranking | rankings | posiciones | equipos | arbitros | historial | error
    contexto: dict = field(default_factory=dict)
    migas: list[tuple[str, str]] = field(default_factory=list)   # (nombre, ruta) sin el inicio
    schema: dict = field(default_factory=dict)
    lastmod: str | None = None
    indexable: bool = True
    og_tipo: str = "website"
    seccion: str | None = None   # ítem activo del menú: fecha | equipos | arbitros | rankings | posiciones | historial
    imagen: str | None = None    # ruta del PNG para compartir (og:image); la pone el generador si se pudo crear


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


def etiqueta_corta(slug: str, lado: str, local: str, visita: str) -> str:
    """Nombre breve del mercado para tablas angostas: «Colo-Colo +4,5», «Total +9,5 tarj.», «Ambos marcan»."""
    if slug == "ambos_marcan":
        return "Ambos marcan"
    partes = slug.split("_")
    linea = partes[-1].replace(".", ",")
    suf = {"corners": "", "tarjetas": " tarj.", "goles": " goles"}[partes[0]]
    if lado == "partido":
        return f"Total +{linea}{suf}"
    return f"{fm.corto(local if lado == 'local' else visita)} +{linea}{suf}"


def _fila_mercado(m: pd.Series, cuota: float | None, res: dict | None, local: str = "", visita: str = "",
                  cuota_mercado: dict | None = None) -> dict:
    """``cuota_mercado``: ``{"cuota", "casa", "prob_mercado"}`` de ``ma.cuotas_por_mercado`` (o ``None``)."""
    prob = _f(m["prob"])
    pm = None if cuota_mercado is None else cuota_mercado.get("prob_mercado")
    insignia = ps.SIN_PRONOSTICO if prob is None else (ps.CONFIABLE if m["confiable"] else ps.ORIENTATIVO)
    lado = m["lado"]
    return {"slug": m["mercado"], "etiqueta": m["etiqueta"], "etq": etiqueta_corta(m["mercado"], lado, local, visita),
            "lado": lado, "prob": prob,
            "prob_txt": fm.pct(None if prob is None else prob * 100), "prob_txt0": fm.pct_prob(prob),
            "menos_txt": fm.pct(None if prob is None else (1 - prob) * 100),
            "cuota": cuota, "cuota_txt": fm.num(cuota),
            "cuota_mercado": None if cuota_mercado is None else cuota_mercado["cuota"],
            "cuota_mercado_txt": "—" if cuota_mercado is None else fm.num(cuota_mercado["cuota"]),
            "cuota_mercado_casa": None if cuota_mercado is None else cuota_mercado["casa"],
            "prob_mercado": pm, "prob_mercado_txt": fm.pct(None if pm is None else pm * 100, 0),
            "diferencia_pp": None if pm is None or prob is None else (prob - pm) * 100,
            "confiable": bool(m["confiable"]),
            "insignia": insignia, "clase": CLASE_INSIGNIA.get(insignia, "re") if prob is not None else "re",
            "frec_local": _f(m["frec_local"]), "frec_visita": _f(m["frec_visita"]), "liga": _f(m["liga"]),
            "cumplido": None if res is None else resultado_de_mercado(m["mercado"], res)}


def texto_cuotas_archivadas(cuotas_partido: pd.DataFrame) -> str:
    """Pie de las cuotas de un partido ya jugado: casas y hora de la última cuota guardada antes del partido."""
    q = ma.elegir_cuotas(cuotas_partido)
    casas = ", ".join(sorted({ma.nombre_casa(c) for c in q["casa"]}))
    col = "actualizado" if "actualizado" in q and q["actualizado"].notna().any() else "obtenido"
    return (f"Cuotas de {casas}: la última que guardamos antes del partido ({ma.hora_chile(q[col].max())}), "
            "vía OddsPapi.")


def _grupo(filas: list[dict]) -> dict:
    """Una tabla de mercados: los confiables primero y el punto donde empiezan los orientativos (solo si hay de los
    dos tipos)."""
    ordenadas = sorted(filas, key=lambda f: not f["confiable"])
    n_ok = sum(f["confiable"] for f in ordenadas)
    return {"filas": ordenadas, "n": len(ordenadas), "n_confiables": n_ok,
            "separador": n_ok if 0 < n_ok < len(ordenadas) else None,
            "con_pron": any(f["prob"] is not None for f in ordenadas)}


# ---------------------------------------------------------------- equipos y árbitros (registros)
class Indice:
    """Slugs de equipos y árbitros del sitio, jornadas con página de fecha y ruta de la fecha actual."""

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
        self.rutas: set[str] = set()         # rutas de todas las páginas (el menú solo enlaza a las que existen)
        self.jornadas: list[int] = []        # jornadas que tienen página /fecha/<n>/
        self.jornada_proxima: int | None = None

    @property
    def ruta_fecha(self) -> str | None:
        """Ruta de la fecha que enlaza el menú: la próxima si existe, si no la última publicada."""
        j = self.jornada_proxima if self.jornada_proxima in self.jornadas else (self.jornadas[-1] if self.jornadas else None)
        return None if j is None else ruta_fecha(j)


def ruta_fecha(jornada: int) -> str:
    return f"fecha/{int(jornada)}/"


# ---------------------------------------------------------------- previa
def ruta_previa(ix: Indice, local: str, visita: str, dia) -> str:
    return f"previa/{ix.equipos[local]}-vs-{ix.equipos[visita]}-{pd.Timestamp(dia):%Y-%m-%d}/"


def _forma_filas(df: pd.DataFrame) -> list[dict]:
    return [{"fecha": fm.fecha_corta(r.fecha), "rival": r.rival, "cond": r.condicion, "marcador": r.marcador,
             "resultado": r.resultado, "corners": _f(r.corners_total), "tarjetas": _f(r.tarjetas_total)}
            for r in df.itertuples()]


def _ultimos_corners(eq: pd.DataFrame, equipo: str, temp: int, n: int = 10) -> list[dict]:
    """Córners a favor y en contra de los últimos ``n`` partidos del equipo, del más antiguo al más reciente."""
    g = eq[(eq["temporada"] == temp) & (eq["equipo"] == equipo)].sort_values("fecha", kind="stable").tail(n)
    return [{"fecha": fm.fecha_corta(r.fecha), "rival": r.rival, "cond": "L" if r.condicion == "local" else "V",
             "favor": _f(r.corners), "contra": _f(r.corners_rival)} for r in g.itertuples()]


def _texto_titular(t: dict) -> str:
    lin = fm.num(t["linea"], 1)
    return f"{t['equipo']} supera {lin} córners" if t["equipo"] else f"Más de {lin} córners en el partido"


def _titular(filas: dict[str, dict], L: str, V: str, temp: int, lam: dict | None) -> dict | None:
    """Número grande de córners (regla en ``sitio.reglas``) con los textos y barras que muestra la tarjeta."""
    t = reglas.corners_titular(filas, L, V)
    if t is None:
        return None
    lin = fm.num(t["linea"], 1).replace(",", ".")
    linea_barras = lin if t["equipo"] else "4.5"
    barras = []
    for lado, nombre, color in (("local", L, "var(--loc)"), ("visita", V, "var(--vis)")):
        f = filas.get(f"corners_{lado}_mas_{linea_barras}")
        if f is not None and f["prob"] is not None:
            barras.append({"nombre": fm.corto(nombre), "completo": nombre, "valor": f["prob"], "color": color,
                           "txt": f["prob_txt0"]})
    liga = t["liga"]
    apoyo = reglas.frase_frecuencia(t["equipo"], t["linea"], t["frec"], temp) if t["equipo"] else None
    esperados = None
    if lam is not None and lam["corners"]["local"] == lam["corners"]["local"]:
        esperados = (f"{fm.corto(L)} {fm.num(lam['corners']['local'], 1)} · "
                     f"{fm.corto(V)} {fm.num(lam['corners']['visita'], 1)}")
    texto_corto = (f"{fm.corto(t['equipo'])} supera {fm.num(t['linea'], 1)} córners" if t["equipo"] else _texto_titular(t))
    return {**t, "texto": _texto_titular(t), "texto_corto": texto_corto, "prob_txt": fm.pct_prob(t["prob"]), "barras": barras,
            "liga_valor": None if liga is None else liga / 100, "liga_txt": fm.pct(liga, 0), "apoyo": apoyo,
            "esperados": esperados, "linea_barras": linea_barras.replace(".", ","),
            "insignia": "↑ Mejor que el promedio" if t["confiable"] else "≈ Orientativo", "clase": "ok" if t["confiable"] else "or"}


def _graficos_previa(L: str, V: str, temp: int, equipos: pd.DataFrame, lam: dict | None, ct: dict, gt: dict) -> dict:
    """SVG de córners (últimos partidos), tarjetas y goles esperados frente al promedio de la temporada."""
    out = {"corners": graficos.corners_ultimos(L, V, _ultimos_corners(equipos, L, temp),
                                                _ultimos_corners(equipos, V, temp))}

    def barras(clave_lam, tabla, col, ref_txt, vmin, alt):
        ref = _f(tabla.get("Liga (promedio por equipo)", {}).get(col))
        filas = []
        for eq, lado in ((L, "local"), (V, "visita")):
            modelo = None if lam is None or lam[clave_lam][lado] != lam[clave_lam][lado] else lam[clave_lam][lado]
            filas.append((fm.corto(eq), [modelo, _f(tabla.get(eq, {}).get(col))]))
        series = [("Modelo (esperado)", "var(--mod)"), (f"Temporada {temp}", "var(--liga)")]
        if all(v[0] is None for _, v in filas):
            series = series[1:]
            filas = [(e, v[1:]) for e, v in filas]
        valores = [x for _, v in filas for x in v if x is not None] + ([ref] if ref else [])
        if not valores:
            return None
        vmax = max(vmin, max(valores) * 1.15)
        return graficos.barras_agrupadas(filas, vmax, series, ref=ref, ref_txt=f"Liga {fm.num(ref, 1)}" if ref else "",
                                         alt=alt)

    out["tarjetas"] = barras("tarjetas", ct, "tarjetas_pp", "Liga", 3.0,
                             f"Tarjetas esperadas por partido de {L} y {V} frente al promedio de la temporada")
    out["goles"] = barras("goles", gt, "gf_pp", "Liga", 2.0,
                          f"Goles esperados de {L} y {V} frente al promedio de la temporada")
    return out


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
    con_pron = inf["con_pronostico"]
    tabla_cuotas = ma.tabla_mercados(inf["pronostico"], d.validacion) if con_pron else None
    cuota = ({} if tabla_cuotas is None else dict(zip(tabla_cuotas["mercado"], tabla_cuotas["cuota_justa"])))
    cuota_mercado: dict[str, dict] = {}  # slug -> {cuota, casa, prob_mercado}; una sola cuota por mercado
    cuotas_txt = None
    fuente_cuotas = d.cuotas_archivo if jugado else d.cuotas  # jugado: la última cuota guardada antes del partido
    if con_pron and len(fuente_cuotas):
        cp = ma.cuotas_del_partido(fuente_cuotas, fila["fecha"], L, V)
        if len(cp):
            cuota_mercado = {k: v for k, v in ma.cuotas_por_mercado(cp).items() if k in ma.MERCADOS}
            if cuota_mercado:
                cuotas_txt = texto_cuotas_archivadas(cp) if jugado else ma.texto_cuotas(cp)
    m = inf["mercados"].set_index("mercado", drop=False)
    filas = {s: _fila_mercado(m.loc[s], _f(cuota.get(ma.etiqueta_mercado(s))), res, L, V, cuota_mercado.get(s))
             for s in ma.MERCADOS}
    grupos = {k: _grupo([filas[s] for s in slugs]) for k, slugs in SECCIONES_MERCADO.items()}
    grupos["goles"] = _grupo([filas[s] for s in SECCIONES_MERCADO["q-goles"] + SECCIONES_MERCADO["q-ambos"]])
    grupos["corners"], grupos["tarjetas"] = grupos.pop("q-corners"), grupos.pop("q-tarjetas")
    grupos.pop("q-goles"), grupos.pop("q-ambos")
    lam = ma.resumen_lambdas(inf["pronostico"]) if con_pron else None
    titular = _titular(filas, L, V, temp, lam) if con_pron else None
    ct = {r["fila"]: r for r in inf["corners_tarjetas"].to_dict("records")}
    gt = {r["fila"]: r for r in inf["goles"].to_dict("records")}
    svg = _graficos_previa(L, V, temp, equipos, lam, ct, gt)
    h2h = inf["cara_a_cara"]
    arb = inf["arbitro"]
    nombre_arb = None if arb is None else arb["nombre"]
    ruta = ruta_previa(ix, L, V, dia)
    enc = inf["encabezado"]
    jornada = None if pd.isna(fila["jornada"]) else int(fila["jornada"])
    marcador_txt = f"{L} {res['marcador'].replace('-', '–')} {V}" if res else None
    arbitro_confirmado = not _vacio(fila["arbitro"])
    if jugado and res:
        titulo = f"{L} {res['marcador']} {V}: resultado y qué dijo el modelo · {fm.fecha_corta(dia)}"
        desc = (f"{L} {res['marcador']} {V} (jornada {enc['jornada'].split(' · ')[0]}, "
                f"{fm.fecha_larga(dia)}): resultado, córners, tarjetas y qué había pronosticado el modelo antes del partido.")
    else:
        titulo = f"{L} vs {V}: pronóstico, córners y tarjetas · {fm.fecha_corta(dia)}"
        cuando = f"{fm.fecha_larga(dia)}{'' if hora is None else ', ' + hora + ' h de Chile'}"
        if titular:
            desc = (f"Previa de {L} vs {V} ({cuando}): {titular['texto']} con {titular['prob_txt']} según el modelo "
                    f"({'mejor que el promedio' if titular['confiable'] else 'orientativo'}); tarjetas, goles, forma y cuotas justas.")
        else:
            desc = (f"Previa de {L} vs {V} ({cuando}): árbitro, forma reciente, cara a cara, córners, tarjetas y goles "
                    "de la temporada.")
    t45, g25, amb = filas["tarjetas_mas_4.5"], filas["goles_mas_2.5"], filas["ambos_marcan"]
    compartir = None
    if con_pron and titular:
        compartir = {
            "local": L, "visita": V, "marca": NOMBRE_SITIO, "url": None,
            "contexto": "Primera División" + (f" · Jornada {jornada}" if jornada else ""),
            "cuando": f"{ps.titulo_dia(dia)}{'' if hora is None else f' · {hora} h (Chile)'}"
                      f"{'' if enc['estadio'] == '—' else ' · ' + enc['estadio']}",
            "tarjetas": [
                {"titulo": "Córners", "numero": titular["prob_txt"], "texto": titular["texto_corto"],
                 "confiable": titular["confiable"]},
                {"titulo": "Tarjetas", "numero": t45["prob_txt0"], "texto": "más de 4,5 tarjetas",
                 "confiable": t45["confiable"]},
                {"titulo": "Goles", "numero": g25["prob_txt0"], "texto": "más de 2,5 goles",
                 "confiable": g25["confiable"]}]}
    contexto = {
        "local": L, "visita": V, "dia": dia, "fecha_txt": enc["fecha"], "hora": hora, "estadio": enc["estadio"],
        "jornada": jornada, "jornada_txt": "Jornada " + enc["jornada"], "arbitro": enc["arbitro"],
        "arbitro_confirmado": arbitro_confirmado, "arbitro_slug": ix.arbitros.get(nombre_arb),
        "jugado": jugado, "resultado": res, "marcador_txt": marcador_txt,
        "con_pronostico": con_pron, "filas": filas, "titular": titular, "lam": lam, "grupos": grupos, "svg": svg,
        "hay_cuota_mercado": bool(cuota_mercado), "cuotas_txt": cuotas_txt,
        "conclusiones": inf["conclusiones"], "todos": [filas[s] for s in ma.MERCADOS],
        "minutos": inf["minutos"], "forma": {k: _forma_filas(v) for k, v in inf["forma"].items()},
        "h2h": {"resumen": h2h["resumen"], "partidos": [
            {"fecha": fm.fecha_corta(r.fecha), "local": r.local, "visita": r.visita, "marcador": r.marcador}
            for r in h2h["partidos"].head(5).itertuples()]},
        "arbitro_datos": arb, "referencia": inf["referencia_tarjetas"],
        "avisos": ps.avisos_pocos_datos(partidos, temp, [L, V]) if len(partidos) else [],
        "corners_tarjetas": inf["corners_tarjetas"].to_dict("records"), "goles_tabla": inf["goles"].to_dict("records"),
        "temporada": temp, "compartir": compartir, "minimo": ps.MUESTRA_MINIMA_ARBITRO,
        "liga_tarjetas_txt": fm.pct(t45["liga"], 0), "liga_goles_txt": fm.pct(g25["liga"], 0),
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
        migas=[("Equipos", "equipos/"), (equipo, base)], schema={"nombre": equipo}, seccion="equipos"))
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
            migas=[("Equipos", "equipos/"), (equipo, base), (nombre, ruta)], schema={"nombre": equipo},
            seccion="equipos"))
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
                  "linea": LINEA_TARJETAS_ARBITRO}, migas=[("Árbitros", "arbitros/"), (nombre, ruta)],
        schema={"nombre": nombre}, seccion="arbitros")


# ---------------------------------------------------------------- inicio
def _estado_corners(fl: dict | None, fv: dict | None) -> tuple[str, str]:
    """Insignia de la barra «más de 4,5 córners» de las dos filas del partido."""
    marcas = [bool(f["confiable"]) for f in (fl, fv) if f is not None and f["prob"] is not None]
    if marcas and all(marcas):
        return "ok", "↑ Mejor que el promedio"
    if any(marcas):
        return "ok parte", "◐ En parte mejor que el promedio"
    return "or", "≈ Orientativo"


def _tarjeta_partido(p: dict) -> dict:
    """Datos de la tarjeta de un partido (inicio y página de la fecha): hora, estadio y señales del modelo."""
    c = p["contexto"]
    filas = c["filas"]
    fl, fv = filas["corners_local_mas_4.5"], filas["corners_visita_mas_4.5"]
    corners = None
    if c["con_pronostico"] and (fl["prob"] is not None or fv["prob"] is not None):
        clase, texto = _estado_corners(fl, fv)
        corners = {"clase": clase, "insignia": texto, "barras": [
            {"nombre": fm.corto(c["local"]), "valor": fl["prob"], "color": "var(--loc)", "txt": fl["prob_txt0"]},
            {"nombre": fm.corto(c["visita"]), "valor": fv["prob"], "color": "var(--vis)", "txt": fv["prob_txt0"]}]}
    t45, g25 = filas["tarjetas_mas_4.5"], filas["goles_mas_2.5"]
    return {"local": c["local"], "visita": c["visita"], "hora": c["hora"], "estadio": c["estadio"],
            "arbitro": c["arbitro"] if c["arbitro_confirmado"] else None, "ruta": p["ruta"],
            "marcador": None if c["resultado"] is None else c["resultado"]["marcador"].replace("-", "–"),
            "dia": c["dia"], "jornada": c["jornada"], "corners": corners,
            "tarjetas": t45 if t45["prob"] is not None else None, "goles": g25 if g25["prob"] is not None else None}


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
    return {"n": len(ok), "total": len(ma.MERCADOS), "por_objetivo": por_obj,
            "solo_por_equipo": bool(ok) and all(len(s.split("_")) == 4 for s in ok),
            "periodo": (str(d.validacion["periodo"].dropna().iloc[0])
                        if len(d.validacion) and "periodo" in d.validacion and d.validacion["periodo"].notna().any()
                        else None)}


def texto_mercado(f: dict, local: str, visita: str) -> str:
    """«Colo-Colo supera 4,5 córners», «Más de 2,5 goles en el partido», «Ambos marcan»."""
    if f["slug"] == "ambos_marcan":
        return "Ambos marcan"
    partes = f["slug"].split("_")
    lin, obj = fm.num(float(partes[-1]), 1), ma.NOMBRE_OBJETIVO[partes[0]]
    if f["lado"] in ("local", "visita"):
        return f"{local if f['lado'] == 'local' else visita} supera {lin} {obj}"
    return f"Más de {lin} {obj} en el partido"


def _destacados(d: Datos, ix: Indice, prox: list[dict]) -> list[dict]:
    """«Lo más destacado de la fecha»: más córners esperados, mayor probabilidad entre los mercados mejores que el promedio y árbitro más estricto."""
    out = []
    con_lam = [(p, p["contexto"]["lam"]["corners"]) for p in prox if p["contexto"]["lam"] is not None
               and p["contexto"]["lam"]["corners"]["local"] == p["contexto"]["lam"]["corners"]["local"]]
    if con_lam:
        p, lc = max(con_lam, key=lambda x: x[1]["local"] + x[1]["visita"])
        eq = d.equipos[d.equipos["temporada"] == ix.temporada]
        liga = eqs.kpis_liga(eq, 9.5, 4.5)["corners_pp"] if len(eq) else None
        out.append({"etiqueta": "Más córners esperados", "valor": fm.num(lc["local"] + lc["visita"], 1), "clase": "",
                    "ruta": p["ruta"], "enlace": f"{p['local']} vs {p['visita']}",
                    "texto": f"promedio de la liga {fm.num(liga, 1)} por partido" if liga else "esperados entre los dos equipos"})
    mejores = [(p, f) for p in prox for f in p["contexto"]["filas"].values() if f["confiable"] and f["prob"] is not None]
    if mejores:
        p, f = max(mejores, key=lambda x: x[1]["prob"])
        out.append({"etiqueta": "Mayor probabilidad entre los mercados mejores que el promedio", "valor": f["prob_txt0"], "clase": "ok", "ruta": p["ruta"],
                    "enlace": f"{p['local']} vs {p['visita']}", "insignia": "↑ Mejor que el promedio",
                    "texto": texto_mercado(f, p["local"], p["visita"])})
    t = ix.tabla_arbitros
    if len(t):
        firmes = t[~t["muestra_baja"]]
        if len(firmes):
            r = firmes.sort_values(["tarjetas_pp", "partidos"], ascending=False, kind="stable").iloc[0]
            out.append({"etiqueta": f"Árbitro más estricto de {ix.temporada}", "valor": fm.num(r["tarjetas_pp"], 1),
                        "clase": "", "ruta": f"arbitro/{ix.arbitros[r['arbitro']]}/", "enlace": r["arbitro"],
                        "texto": f"tarjetas por partido en {int(r['partidos'])} partidos"})
    return out


def pagina_inicio(d: Datos, ix: Indice, previas: list[dict]) -> Pagina:
    prox = [p for p in previas if not p["jugado"]]
    jug = [p for p in previas if p["jugado"]]
    jornada = prox[0]["contexto"]["jornada"] if prox else None
    dias = [p["contexto"]["dia"] for p in prox]
    ctx = {"proximos": _grupos_por_dia(prox), "jugados": _grupos_por_dia(jug), "jornada": jornada,
           "n_proximos": len(prox), "rango_dias": fm.rango_dias(dias),
           "equipos": [{"nombre": n, "slug": s} for n, s in ix.equipos.items()],
           "destacados": _destacados(d, ix, prox), "ruta_fecha": ix.ruta_fecha,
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
    ix.jornadas = sorted({p["contexto"]["jornada"] for p in previas if p["contexto"]["jornada"] is not None})
    prox_j = [p["contexto"]["jornada"] for p in previas if not p["jugado"] and p["contexto"]["jornada"] is not None]
    ix.jornada_proxima = min(prox_j) if prox_j else None
    for p in previas:  # migas «Fecha N» solo si esa fecha tiene página
        j = p["contexto"]["jornada"]
        if j in ix.jornadas:
            p["pagina"].migas = [(f"Fecha {j}", ruta_fecha(j))] + p["pagina"].migas
    paginas = [pagina_inicio(d, ix, previas)] + [p["pagina"] for p in previas]
    for equipo in ix.equipos:
        paginas += paginas_equipo(d, ix, equipo, previas)
    for nombre in ix.arbitros:
        paginas.append(pagina_arbitro(d, ix, nombre, previas))
    from sitio import paginas_nuevas  # noqa: PLC0415 - importa Pagina de este módulo
    paginas += paginas_nuevas.construir(d, ix, previas)
    ix.rutas = {p.ruta for p in paginas}
    return paginas, ix
