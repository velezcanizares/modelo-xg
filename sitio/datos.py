"""Datos del sitio: lectura de Supabase (solo lectura, clave publishable) y datos falsos para pruebas.

Las dos rutas pasan por ``construir_datos``, que aplica las mismas conversiones que ``app/datos.py``
(sin Streamlit ni caché) y deja todo listo para las funciones puras de ``app/``.
"""
from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass, field

import pandas as pd

import equipos_stats as eqs
import estadisticas as est
import modelo_app as ma
from sitio.config import LIGA, ZONA

COLUMNAS_PRON = ["generado", "version_modelo", "liga", "temporada", "fecha", "jornada", "local", "visita",
                 "mercado", "prob", "lambda_local", "lambda_visita", "modelo"]
COLUMNAS_CAL = ["temporada", "wk", "fecha", "hora", "local", "visita", "marcador", "estadio", "arbitro"]


@dataclass
class Datos:
    """Todo lo que necesitan las páginas, ya convertido."""
    partidos: pd.DataFrame      # partidos jugados (sin ADJ) con jornada: ``estadisticas.preparar``
    equipos: pd.DataFrame       # una fila por equipo y partido: ``equipos_stats.preparar_equipos``
    eventos: pd.DataFrame
    calendario: pd.DataFrame    # fbref_calendario: fecha, hora, marcador, estadio, árbitro
    pron: pd.DataFrame          # pronosticos_ml (partidos por jugar)
    validacion: pd.DataFrame    # validacion_ml
    archivo: pd.DataFrame       # pronosticos_archivo con la forma de ``pron`` (última foto por partido)
    ahora: pd.Timestamp         # instante de la corrida, con zona
    ficticios: bool = False
    avisos: list[str] = field(default_factory=list)
    # Tablas opcionales (con valor por defecto vacío para que ``Datos(...)`` siga funcionando sin ellas).
    partidos_todos: pd.DataFrame = field(default_factory=pd.DataFrame)  # ``partidos`` crudos, con adjudicados (ADJ)
    calibracion: pd.DataFrame = field(default_factory=pd.DataFrame)     # calibracion_ml
    cuotas: pd.DataFrame = field(default_factory=pd.DataFrame)          # cuotas_ml (puede no existir o estar vacía)
    cuotas_archivo: pd.DataFrame = field(default_factory=pd.DataFrame)  # cuotas_archivo: última cuota antes del partido

    @property
    def hoy(self) -> pd.Timestamp:
        """Día de hoy en Chile, sin zona."""
        return self.ahora.tz_convert(ZONA).tz_localize(None).normalize()

    @property
    def fecha_datos(self) -> pd.Timestamp:
        """Día de los datos más recientes (pronóstico generado o último partido jugado); se usa en el sitemap."""
        candidatos = []
        if len(self.pron) and self.pron["generado"].notna().any():
            candidatos.append(self.pron["generado"].max().tz_convert(ZONA).tz_localize(None).normalize())
        if len(self.partidos):
            candidatos.append(self.partidos["fecha"].max().normalize())
        return max(candidatos) if candidatos else self.hoy


# ---------------------------------------------------------------- conversiones (como app/datos.py)
def _num(df: pd.DataFrame, columnas) -> None:
    for c in columnas:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")


def _partidos(df: pd.DataFrame) -> pd.DataFrame:
    if len(df) == 0:
        return pd.DataFrame(columns=["temporada", "fecha", "local", "visita", "goles_local", "goles_visita",
                                     "neutral", "fin_partido", "total_goles"])
    df = df.copy()
    _num(df, ("temporada", "goles_local", "goles_visita", "total_goles", "neutral"))
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    df = df.dropna(subset=["temporada", "goles_local", "goles_visita"]).copy()
    for c in ("temporada", "goles_local", "goles_visita"):
        df[c] = df[c].astype("int64")
    df["total_goles"] = df["goles_local"] + df["goles_visita"]
    return df.reset_index(drop=True)


def _calendario(df: pd.DataFrame) -> pd.DataFrame:
    if len(df) == 0:
        return pd.DataFrame(columns=COLUMNAS_CAL)
    df = df.copy()
    for c in COLUMNAS_CAL:
        if c not in df:
            df[c] = None
    df = df[COLUMNAS_CAL].copy()
    df["temporada"] = pd.to_numeric(df["temporada"], errors="coerce")
    df = df.dropna(subset=["temporada"])
    df["temporada"] = df["temporada"].astype("int64")
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    return df.reset_index(drop=True)


def _eventos(df: pd.DataFrame) -> pd.DataFrame:
    if len(df) == 0:
        return pd.DataFrame(columns=["temporada", "fecha", "match_id", "local", "visita", "equipo", "jugador",
                                     "tipo", "minuto", "minuto_extra"])
    df = df.copy()
    _num(df, ("temporada", "minuto", "minuto_extra"))
    df = df.dropna(subset=["temporada", "minuto"]).copy()
    df["temporada"] = df["temporada"].astype("int64")
    df["minuto"] = df["minuto"].astype("int64")
    df["minuto_extra"] = df["minuto_extra"].fillna(0).astype("int64")
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    return df.reset_index(drop=True)


def _stats(df: pd.DataFrame) -> pd.DataFrame:
    if len(df) == 0:
        return pd.DataFrame(columns=["temporada", "fecha", "match_id", "local", "visita", "equipo", "condicion",
                                     "posesion", "faltas", "corners", "tiros", "tiros_al_arco"])
    df = df.copy()
    _num(df, ("temporada", "posesion", "faltas", "corners", "tiros", "tiros_al_arco"))
    df = df.dropna(subset=["temporada"]).copy()
    df["temporada"] = df["temporada"].astype("int64")
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    return df.reset_index(drop=True)


def _pron(df: pd.DataFrame) -> pd.DataFrame:
    if len(df) == 0:
        return pd.DataFrame(columns=COLUMNAS_PRON)
    df = df.copy()
    _num(df, ("temporada", "jornada", "prob", "lambda_local", "lambda_visita"))
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    df["generado"] = pd.to_datetime(df["generado"], utc=True, errors="coerce")
    return df.dropna(subset=["fecha", "prob"]).reset_index(drop=True)


def _validacion(df: pd.DataFrame) -> pd.DataFrame:
    if len(df) == 0:
        return pd.DataFrame()
    df = df.copy()
    for c in df.columns:
        if c.startswith(("ll_", "delta_", "ci_")) or c == "n":
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["generado"] = pd.to_datetime(df["generado"], utc=True, errors="coerce")
    return df.reset_index(drop=True)


def _calibracion(df: pd.DataFrame) -> pd.DataFrame:
    if len(df) == 0:
        return pd.DataFrame()
    df = df.copy()
    _num(df, ("bin", "p_media", "frecuencia", "n"))
    return df.dropna(subset=["bin", "p_media", "frecuencia"]).reset_index(drop=True)


def _cuotas(df: pd.DataFrame) -> pd.DataFrame:
    if len(df) == 0:
        return pd.DataFrame()
    df = df.copy()
    _num(df, ("temporada", "cuota", "linea", "prob_implicita", "prob_sin_margen"))
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    for c in ("obtenido", "actualizado"):
        if c in df:
            df[c] = pd.to_datetime(df[c], utc=True, errors="coerce")
    return df.dropna(subset=["fecha", "cuota"]).reset_index(drop=True)


def archivo_a_pron(df: pd.DataFrame) -> pd.DataFrame:
    """``pronosticos_archivo`` (una fila por partido, mercados en ``jsonb``) -> filas por mercado como
    ``pronosticos_ml``, con la última foto de cada partido. Tolera tabla vacía o filas ilegibles."""
    if df is None or len(df) == 0:
        return pd.DataFrame(columns=COLUMNAS_PRON)
    d = df.copy()
    d["generado"] = pd.to_datetime(d["generado"], utc=True, errors="coerce")
    d["fecha"] = pd.to_datetime(d["fecha"], errors="coerce")
    d = d.dropna(subset=["fecha", "generado"]).sort_values("generado", kind="stable")
    d = d.drop_duplicates(["fecha", "local", "visita"], keep="last")
    filas = []
    for r in d.to_dict("records"):
        merc = r.get("mercados")
        if isinstance(merc, str):
            try:
                merc = json.loads(merc)
            except ValueError:
                continue
        if not isinstance(merc, dict):
            continue
        for slug, v in merc.items():
            prob = v.get("prob") if isinstance(v, dict) else None
            if prob is None or prob != prob:
                continue
            filas.append({"generado": r["generado"], "version_modelo": r.get("version_modelo"),
                          "liga": r.get("liga", LIGA), "temporada": r.get("temporada"), "fecha": r["fecha"],
                          "jornada": r.get("jornada"), "local": r["local"], "visita": r["visita"],
                          "mercado": slug, "prob": float(prob), "lambda_local": v.get("lambda_local"),
                          "lambda_visita": v.get("lambda_visita"), "modelo": v.get("modelo")})
    return _pron(pd.DataFrame(filas, columns=COLUMNAS_PRON))


def construir_datos(t: dict, ahora, ficticios: bool = False) -> Datos:
    """Arma ``Datos`` desde las tablas crudas (como llegan de Supabase). Las tablas opcionales pueden faltar."""
    vacia = pd.DataFrame
    ahora = pd.Timestamp(ahora)
    ahora = ahora.tz_localize("UTC") if ahora.tzinfo is None else ahora
    partidos_crudos = _partidos(t["partidos"])
    cal = _calendario(t["fbref_calendario"])
    stats, eventos = _stats(t["estadisticas_equipo_partido"]), _eventos(t["eventos_partido"])
    return Datos(
        partidos=est.preparar(partidos_crudos, cal[["temporada", "local", "visita", "wk"]]),
        equipos=eqs.preparar_equipos(stats, eventos, partidos_crudos, cal),
        eventos=eventos, calendario=cal,
        pron=_pron(t.get("pronosticos_ml", vacia())), validacion=_validacion(t.get("validacion_ml", vacia())),
        archivo=archivo_a_pron(t.get("pronosticos_archivo", vacia())), ahora=ahora.tz_convert(ZONA),
        ficticios=ficticios, partidos_todos=partidos_crudos,
        calibracion=_calibracion(t.get("calibracion_ml", vacia())), cuotas=_cuotas(t.get("cuotas_ml", vacia())),
        cuotas_archivo=_cuotas(t.get("cuotas_archivo", vacia())))


# ---------------------------------------------------------------- Supabase
def _tabla_ausente(e: Exception) -> bool:
    texto = str(e).lower()
    return ("does not exist" in texto or "could not find the table" in texto
            or "pgrst205" in texto or "schema cache" in texto)


def cargar_supabase(ahora=None) -> Datos:
    """Lee la liga de Chile de Supabase con ``SUPABASE_URL`` y ``SUPABASE_KEY`` (clave publishable: solo lectura).
    Las tablas del modelo pueden no existir todavía (cuentan como vacías); cualquier otro error se propaga."""
    import db_supabase  # noqa: PLC0415 - necesita la librería supabase solo al leer de verdad
    if not db_supabase.configurado():
        raise RuntimeError("Faltan SUPABASE_URL y SUPABASE_KEY (variables de entorno); "
                           "para probar sin red usa --datos-falsos")
    t = {}
    for tabla in ("partidos", "fbref_calendario", "eventos_partido", "estadisticas_equipo_partido"):
        t[tabla] = db_supabase.leer(tabla, liga=LIGA)
    for tabla, con_liga in (("pronosticos_ml", True), ("validacion_ml", False), ("pronosticos_archivo", True),
                            ("calibracion_ml", False), ("cuotas_ml", True), ("cuotas_archivo", True)):
        try:
            t[tabla] = db_supabase.leer(tabla, liga=LIGA) if con_liga else db_supabase.leer(tabla)
        except Exception as e:  # noqa: BLE001 - solo se tolera la tabla inexistente
            if not _tabla_ausente(e):
                raise
            t[tabla] = pd.DataFrame()
    return construir_datos(t, ahora if ahora is not None else pd.Timestamp.now(tz="UTC"))


# ---------------------------------------------------------------- datos falsos
EQUIPOS_FALSOS = ["Cobresal", "Colo-Colo", "U. de Chile", "Unión La Calera", "O'Higgins", "Audax Italiano",
                  "Palestino", "Everton"]
ARBITROS_FALSOS = ["José Cabero", "Piero Maza", "Cristián Garay", "Felipe Gutiérrez", "Nicolás Gamboa"]
CONFIABLES_FALSOS = ["corners_mas_9.5", "corners_local_mas_3.5", "corners_local_mas_4.5",
                     "corners_visita_mas_3.5", "corners_visita_mas_4.5"]
FUERZA = [1.0, 1.25, 1.15, 0.85, 0.95, 0.9, 0.8, 0.75]  # multiplicador de goles de cada equipo falso


def _pares(equipos: list[str]) -> list[list[tuple[str, str]]]:
    """Fixture de todos contra todos (ida y vuelta) por el método del círculo."""
    n, rot = len(equipos), list(equipos)
    ida = []
    for r in range(n - 1):
        ronda = [(rot[i], rot[n - 1 - i]) if (i + r) % 2 == 0 else (rot[n - 1 - i], rot[i])
                 for i in range(n // 2)]
        ida.append(ronda)
        rot = [rot[0], rot[-1]] + rot[1:-1]
    return ida + [[(v, l) for l, v in ronda] for ronda in ida]


def _poisson_sf(lam: float, linea: float) -> float:
    """P(X > linea) para X ~ Poisson(lam)."""
    k = int(math.floor(linea))
    return 1.0 - sum(math.exp(-lam) * lam ** i / math.factorial(i) for i in range(k + 1))


def _mercados_falsos(ll: float, lv: float, cl: float, cv: float, tl: float, tv: float) -> dict[str, tuple]:
    """24 mercados con Poisson independiente: slug -> (prob, lambda_local, lambda_visita)."""
    out = {}
    for slug in ma.MERCADOS:
        obj, partes = ma.objetivo_de(slug), slug.split("_")
        a, b = {"goles": (ll, lv), "corners": (cl, cv), "tarjetas": (tl, tv)}[obj]
        if slug == "ambos_marcan":
            p = (1 - math.exp(-a)) * (1 - math.exp(-b))
        elif len(partes) == 4:
            p = _poisson_sf(a if partes[1] == "local" else b, float(partes[-1]))
        else:
            p = _poisson_sf(a + b, float(partes[-1]))
        out[slug] = (round(min(max(p, 0.01), 0.99), 4), a, b)
    return out


def _tablas_falsas(ahora: pd.Timestamp, jugadas: int = 10) -> dict:
    """Dos temporadas sintéticas de 8 equipos (la anterior completa y la actual con ``jugadas`` jornadas
    jugadas), más pronósticos, validación y archivo, con la forma de las tablas de Supabase."""
    rng = random.Random(2026)
    hoy = ahora.tz_convert(ZONA).tz_localize(None).normalize()
    fixture = _pares(EQUIPOS_FALSOS)
    prox_sab = hoy + pd.Timedelta(days=(5 - hoy.weekday()) % 7 or 7)  # próximo sábado (nunca hoy)
    anio = prox_sab.year
    partidos, cal, stats, eventos = [], [], [], []
    mid = 0
    for temporada in (anio - 1, anio):
        for r, ronda in enumerate(fixture, start=1):
            if temporada == anio - 1:
                dia = prox_sab - pd.Timedelta(days=365 + 7 * (jugadas + 1 - r))
            else:
                dia = prox_sab + pd.Timedelta(days=7 * (r - jugadas - 1))
            jugado = temporada == anio - 1 or r <= jugadas
            for i, (loc, vis) in enumerate(ronda):
                fila_cal = {"temporada": temporada, "wk": str(r), "fecha": f"{dia + pd.Timedelta(days=i % 2):%Y-%m-%d}",
                            "hora": ("12:30", "15:00", "17:30", "20:00")[i % 4], "local": loc, "visita": vis,
                            "marcador": None, "estadio": f"Estadio de {loc}",
                            "arbitro": ARBITROS_FALSOS[(mid + i) % len(ARBITROS_FALSOS)]}
                if jugado:
                    mid += 1
                    fl, fv = FUERZA[EQUIPOS_FALSOS.index(loc)], FUERZA[EQUIPOS_FALSOS.index(vis)]
                    gl = max(min(int(rng.gauss(1.4 * fl / fv, 1.1)), 6), 0)
                    gv = max(min(int(rng.gauss(1.1 * fv / fl, 1.0)), 5), 0)
                    fila_cal["marcador"] = f"{gl}–{gv}"
                    partidos.append({"temporada": temporada, "fecha": fila_cal["fecha"], "local": loc,
                                     "visita": vis, "goles_local": gl, "goles_visita": gv, "neutral": 0,
                                     "fin_partido": "F"})
                    tarj = {loc: rng.randint(0, 4), vis: rng.randint(1, 5)}
                    for equipo, cond in ((loc, "local"), (vis, "visita")):
                        cor = max(0, int(rng.gauss(5.6 if cond == "local" else 4.4, 1.9)))
                        stats.append({"temporada": temporada, "fecha": fila_cal["fecha"], "match_id": str(mid),
                                      "local": loc, "visita": vis, "equipo": equipo, "condicion": cond,
                                      "posesion": rng.randint(35, 65), "faltas": rng.randint(8, 18),
                                      "corners": cor, "tiros": rng.randint(6, 18),
                                      "tiros_al_arco": rng.randint(1, 8)})
                        for _ in range(tarj[equipo]):
                            eventos.append({"temporada": temporada, "fecha": fila_cal["fecha"],
                                            "match_id": str(mid), "local": loc, "visita": vis,
                                            "equipo": equipo, "jugador": "Jugador", "tipo": "amarilla",
                                            "minuto": rng.randint(10, 88), "minuto_extra": 0})
                    for equipo, n in ((loc, gl), (vis, gv)):
                        for _ in range(n):
                            eventos.append({"temporada": temporada, "fecha": fila_cal["fecha"],
                                            "match_id": str(mid), "local": loc, "visita": vis,
                                            "equipo": equipo, "jugador": "Jugador", "tipo": "gol",
                                            "minuto": rng.randint(1, 90), "minuto_extra": 0})
                cal.append(fila_cal)
    # Pronósticos de la próxima jornada y archivo de una de las dos últimas jugadas.
    generado = f"{hoy:%Y-%m-%d}T11:00:00+00:00"
    pron, archivo = [], []
    for fila in cal:
        r = int(fila["wk"])
        if fila["temporada"] != anio or r < jugadas - 1 or r > jugadas + 1:
            continue
        fl, fv = FUERZA[EQUIPOS_FALSOS.index(fila["local"])], FUERZA[EQUIPOS_FALSOS.index(fila["visita"])]
        m = _mercados_falsos(1.4 * fl / fv, 1.1 * fv / fl, 5.6, 4.4, 2.1, 2.4)
        if r == jugadas + 1:
            pron += [{"generado": generado, "version_modelo": "falso-v1", "liga": LIGA, "temporada": anio,
                      "fecha": fila["fecha"], "jornada": r, "local": fila["local"], "visita": fila["visita"],
                      "mercado": s, "prob": p, "lambda_local": a, "lambda_visita": b, "modelo": "poisson"}
                     for s, (p, a, b) in m.items()]
        elif r == jugadas:  # solo una de las dos últimas jornadas tiene archivo: la otra prueba el caso vacío
            previo = pd.Timestamp(fila["fecha"]) - pd.Timedelta(days=2)
            archivo.append({"generado": f"{previo:%Y-%m-%d}T11:00:00+00:00",
                            "version_modelo": "falso-v1", "liga": LIGA, "temporada": anio, "fecha": fila["fecha"],
                            "jornada": r, "local": fila["local"], "visita": fila["visita"],
                            "mercados": {s: {"prob": p, "lambda_local": a, "lambda_visita": b, "modelo": "poisson"}
                                         for s, (p, a, b) in m.items()}})
    # Cuotas archivadas (última antes del partido) de los partidos con pronóstico archivado: Pinnacle para goles y
    # ambos marcan, bet365 para córners del partido; la casa queda algo más cerca o más lejos según el mercado.
    cuotas_arch = []
    for a in archivo:
        for slug, casa, ajuste in (("goles_mas_2.5", "pinnacle", 0.04), ("ambos_marcan", "pinnacle", -0.03),
                                   ("corners_mas_9.5", "bet365", 0.06), ("tarjetas_mas_4.5", "bet365", None)):
            p = a["mercados"][slug]["prob"]
            pm = None if ajuste is None else round(min(max(p + ajuste, 0.05), 0.95), 4)
            cuota = round(1 / ((pm if pm is not None else p) * 1.05), 2)
            cuotas_arch.append({"liga": LIGA, "temporada": anio, "fecha": a["fecha"], "local": a["local"],
                                "visita": a["visita"], "mercado": slug, "casa": casa, "cuota": max(cuota, 1.01),
                                "linea": None, "prob_implicita": 1 / max(cuota, 1.01), "prob_sin_margen": pm,
                                "obtenido": a["generado"], "actualizado": a["generado"]})
    # Un partido de la temporada actual adjudicado en mesa (3-0), de un cruce que no se juega aún: la tabla de
    # posiciones lo cuenta y el resto de las estadísticas lo ignora.
    loc_adj, vis_adj = fixture[jugadas + 3][0]
    partidos.append({"temporada": anio, "fecha": f"{hoy - pd.Timedelta(days=20):%Y-%m-%d}", "local": loc_adj,
                     "visita": vis_adj, "goles_local": 3, "goles_visita": 0, "neutral": 0, "fin_partido": "ADJ"})
    calibracion = []
    for slug, modelo in (("corners_local_mas_4.5", "poisson"), ("corners_visita_mas_4.5", "poisson"),
                         ("goles_mas_2.5", "liga_condicion")) + tuple((s, "liga") for s in (
                             "corners_local_mas_4.5", "corners_visita_mas_4.5", "goles_mas_2.5")):
        ancho = 0.5 if modelo == "poisson" else 0.1
        for i in range(10):
            p = 0.5 - ancho / 2 + ancho * i / 9
            calibracion.append({"generado": generado, "mercado": slug, "modelo": modelo, "bin": i, "p_media": round(p, 4),
                                "frecuencia": round(min(max(p + 0.05 * math.sin(i * 2.1), 0.05), 0.95), 4), "n": 47})
    validacion = []
    for slug in ma.MERCADOS:
        v = "mejora significativa" if slug in CONFIABLES_FALSOS else "sin diferencia significativa"
        validacion.append({"generado": generado, "mercado": slug, "objetivo": ma.objetivo_de(slug), "n": 470,
                           "modelo_elegido": "poisson", "ll_liga": 0.6, "ll_liga_condicion": 0.6, "ll_poisson": 0.59,
                           "ll_gbm": 0.6, "delta_liga": 0.01, "ci_bajo_liga": 0.0, "ci_alto_liga": 0.02,
                           "veredicto_liga": v, "delta_liga_condicion": 0.01, "ci_bajo_liga_condicion": 0.0,
                           "ci_alto_liga_condicion": 0.02, "veredicto_liga_condicion": v,
                           "periodo": "2025-02-15 a 2026-11-29"})
    return {"partidos": pd.DataFrame(partidos), "fbref_calendario": pd.DataFrame(cal),
            "eventos_partido": pd.DataFrame(eventos), "estadisticas_equipo_partido": pd.DataFrame(stats),
            "pronosticos_ml": pd.DataFrame(pron), "validacion_ml": pd.DataFrame(validacion),
            "pronosticos_archivo": pd.DataFrame(archivo), "calibracion_ml": pd.DataFrame(calibracion),
            "cuotas_ml": pd.DataFrame(), "cuotas_archivo": pd.DataFrame(cuotas_arch)}


def datos_falsos(ahora=None, renombres: dict[str, str] | None = None) -> Datos:
    """Conjunto sintético y determinista (8 equipos, 2 temporadas) para pruebas y para ver el sitio sin red.
    ``renombres`` cambia el nombre de equipos o árbitros en todas las tablas (p. ej. para probar el escapado)."""
    ahora = pd.Timestamp.now(tz="UTC") if ahora is None else pd.Timestamp(ahora)
    ahora = ahora.tz_localize("UTC") if ahora.tzinfo is None else ahora
    t = _tablas_falsas(ahora)
    if renombres:
        for df in t.values():
            for c in ("local", "visita", "equipo", "arbitro"):
                if c in df:
                    df[c] = df[c].replace(renombres)
    return construir_datos(t, ahora, ficticios=True)
