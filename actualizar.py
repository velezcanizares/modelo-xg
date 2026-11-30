"""Actualización incremental de todas las ligas (E13): la usan el botón «Actualizar datos» de la app y las
rutinas programadas.

Por liga, para la temporada en curso, pide a ESPN el calendario y baja SOLO los partidos terminados que todavía
no están en la base (más rápido que ``bajar_espn.py``, que reemplaza temporadas completas):

- Ligas ESPN (ARG, BRA, ENG, ESP, ITA, GER, FRA): agrega partidos, eventos, estadísticas y planillas de los
  partidos nuevos y rehace el calendario de la temporada (marcadores, jornadas y partidos por jugar),
  conservando árbitro, asistencia y estadio de los partidos ya cargados.
- Chile (CHI): la base es de FBref; ESPN solo completa. Agrega los partidos jugados que falten (por temporada,
  local y visita, con los nombres del catálogo) con sus eventos, estadísticas y planillas, pone el marcador en
  ``fbref_calendario`` y agrega planillas de partidos que ya estaban pero no las tenían. Nunca borra ni cambia
  filas de FBref. Cuando corras ``bajar_soccerdata.py`` / ``extraer_eventos_fbref.py``, la temporada se
  reemplaza con FBref como siempre.

Cada corrida queda en la tabla ``actualizaciones`` (migración 003): inicio, fin, origen, estado y detalle.

Uso (con SUPABASE_URL y la clave secreta en SUPABASE_KEY o SUPABASE_SECRET_KEY):
    python3 actualizar.py                 # todas las ligas, temporada en curso
    python3 actualizar.py ENG CHI         # solo esas ligas
    python3 actualizar.py --origen rutina # queda registrado como corrida programada
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

CARPETA = Path(__file__).parent
for _p in (CARPETA / "supabase", CARPETA):
    sys.path.insert(0, str(_p))

import bajar_espn as be  # noqa: E402

ESPERA_MINUTOS = 15        # entre corridas desde la app
EN_CURSO_MAXIMO = 20       # una corrida «en curso» más antigua se considera caída

ORDEN = ["CHI", "ARG", "BRA", "ENG", "ESP", "ITA", "GER", "FRA"]


def temporadas_en_curso(liga: str, hoy: date | None = None) -> list[int]:
    """Temporadas a revisar: la en curso y, cerca del cambio de temporada, también la anterior."""
    hoy = hoy or date.today()
    cruzada = be.LIGAS[liga][2]
    if cruzada:
        actual = hoy.year if hoy.month >= 7 else hoy.year - 1
        return [actual - 1, actual] if hoy.month in (7, 8) else [actual]
    return [hoy.year - 1, hoy.year] if hoy.month <= 2 else [hoy.year]


def _id_espn(url) -> str | None:
    m = re.search(r"gameId/(\d+)", str(url or ""))
    return m.group(1) if m else None


def _terminado(e: dict) -> bool:
    return e["status"]["type"]["name"] in be.TERMINADOS


# ------------------------------------------------------------------ ligas ESPN
def plan_liga(liga: str, temporada: int, eventos: list[dict], calendario_base: pd.DataFrame,
              resumenes: dict[str, dict]) -> dict:
    """Qué escribir (puro, sin red): filas nuevas y el calendario completo de la temporada."""
    previos = {}
    for r in calendario_base.to_dict("records"):
        i = _id_espn(r.get("match_report"))
        if i and r.get("marcador") not in (None, "") and not pd.isna(r.get("marcador")):
            previos[i] = r
    partidos = [be.leer_partido(e, resumenes.get(e["id"]), liga, temporada) for e in eventos]
    nuevos = [p for p in partidos if p["jugado"] and p["id"] not in previos]
    malos = [p for p in nuevos if not be.es_consistente(p)]
    ids_malos = {p["id"] for p in malos}
    buenos = [p for p in nuevos if p["id"] not in ids_malos]
    wk = be.jornadas(partidos)
    ids_nuevos = {x["id"] for x in nuevos}
    cal = []
    for p in partidos:
        if p["id"] in previos and p["id"] not in ids_nuevos:
            fila = {k: previos[p["id"]].get(k) for k in be.COLS_CAL}
            fila.update({"liga": liga, "temporada": p["calendario"]["temporada"]})
        else:
            fila = dict(p["calendario"])
            if p["id"] in ids_malos:
                fila["marcador"] = None  # se vuelve a intentar en la próxima corrida
        fila["wk"] = str(wk[p["id"]]) if p["id"] in wk else None
        cal.append(fila)
    tablas, _ = be.construir_tablas(buenos)
    return {"tablas": tablas, "calendario": pd.DataFrame(cal, columns=be.COLS_CAL), "nuevos": buenos,
            "malos": malos}


def escribir_liga(db, liga: str, plan: dict) -> None:
    t = plan["tablas"]
    if len(t["partidos"]):
        ids = sorted({f"espn_{p['id']}" for p in plan["nuevos"]})
        db.subir("partidos", t["partidos"], "fecha,local,visita")
        db.borrar("eventos_partido", "match_id", ids, liga=liga)
        db.subir("eventos_partido", t["eventos_partido"])
        db.subir("estadisticas_equipo_partido", t["estadisticas_equipo_partido"], "match_id,equipo")
        db.borrar("jugadores_partido", "match_id", ids, liga=liga)
        db.subir("jugadores_partido", t["jugadores_partido"])
        db.subir("equivalencia_equipos", be.catalogo(t, liga), "nombre_fuente")
    cal = plan["calendario"]
    for codigo in sorted(set(cal["temporada"])):
        db.reemplazar("fbref_calendario", cal[cal["temporada"] == codigo], liga=liga, temporada=int(codigo))


def actualizar_liga(db, liga: str, temporada: int, log=print) -> dict:
    eventos = be.eventos_temporada(liga, temporada)
    if not eventos:
        return {"liga": liga, "temporada": temporada, "nuevos": 0, "malos": []}
    ids = {e["id"] for e in eventos}
    base = db.leer("fbref_calendario", liga=liga, columnas=",".join(c for c in be.COLS_CAL if c != "liga"))
    if len(base):
        base = base[base["match_report"].map(_id_espn).isin(ids)]
    previos = {_id_espn(u) for u, m in zip(base.get("match_report", []), base.get("marcador", [])) if m}
    faltan = [e for e in eventos if _terminado(e) and e["id"] not in previos]
    res = be.resumenes(liga, faltan)
    plan = plan_liga(liga, temporada, eventos, base, res)
    escribir_liga(db, liga, plan)
    return {"liga": liga, "temporada": temporada, "nuevos": len(plan["nuevos"]),
            "malos": [f"{p['local']}–{p['visita']}" for p in plan["malos"]]}


# ------------------------------------------------------------------ Chile (complemento)
def _homologar_partido(p: dict, nombres: dict[str, str]) -> dict | None:
    """Pone los nombres del catálogo en todas las filas del partido; None si algún equipo no está."""
    if p["local"] not in nombres or p["visita"] not in nombres:
        return None
    m = nombres
    p = {**p, "local": m[p["local"]], "visita": m[p["visita"]]}
    for clave in ("partido", "calendario"):
        if p.get(clave):
            p[clave] = {**p[clave], "local": m.get(p[clave]["local"], p[clave]["local"]),
                        "visita": m.get(p[clave]["visita"], p[clave]["visita"])}
    for clave in ("eventos", "stats", "jugadores"):
        p[clave] = [{**f, "local": p["local"], "visita": p["visita"], "equipo": m.get(f["equipo"], f["equipo"])}
                    for f in p[clave]]
    return p


def _clave_nombre(n) -> list[str]:
    import unicodedata  # noqa: PLC0415
    n = "".join(c for c in unicodedata.normalize("NFD", str(n)) if unicodedata.category(c) != "Mn")
    n = n.lower().replace("'", "").replace("’", "")  # «L'Huillier» = «Lhuillier»
    return re.sub(r"[^a-z ]+", " ", n).split()


def nombre_conocido(nombre: str, conocidos: set[str]) -> str:
    """Nombre del jugador como ya está en la base (FBref) si es la misma persona; si no, el de ESPN.

    Misma persona = mismo nombre sin tildes; mismo primer nombre y mismo último apellido
    («Javier Correa» = «Javier Marcelo Correa»); o todas las palabras de uno dentro del otro
    («Marco Collao Ramos» = «Marco Collao»). Siempre con un solo candidato en el equipo.
    """
    if not nombre or nombre in conocidos:
        return nombre
    k = _clave_nombre(nombre)
    if not k:
        return nombre
    exactos = [c for c in conocidos if _clave_nombre(c) == k]
    if len(exactos) == 1:
        return exactos[0]
    cand = [c for c in conocidos if (ck := _clave_nombre(c)) and ck[0] == k[0] and ck[-1] == k[-1]]
    if len(cand) == 1:
        return cand[0]
    # nombre completo en una fuente y corto en la otra («Marco Collao Ramos» = «Marco Collao»)
    cand = [c for c in conocidos if (ck := _clave_nombre(c)) and min(len(ck), len(k)) >= 2
            and (set(ck) <= set(k) or set(k) <= set(ck))]
    if len(cand) == 1:
        return cand[0]
    # misma persona con una letra distinta en el nombre («Stefan Pino» = «Steffan Pino»)
    from difflib import SequenceMatcher  # noqa: PLC0415
    cand = [c for c in conocidos if (ck := _clave_nombre(c)) and len(ck) >= 2 and len(k) >= 2 and ck[-1] == k[-1]
            and SequenceMatcher(None, ck[0], k[0]).ratio() >= 0.8]
    if len(cand) == 1:
        return cand[0]
    # mismo nombre y apellido con una letra distinta («Aaron Astullido» = «Aaron Astudillo»)
    cand = [c for c in conocidos if (ck := _clave_nombre(c)) and len(ck) >= 2 and len(k) >= 2 and ck[0] == k[0]
            and SequenceMatcher(None, ck[-1], k[-1]).ratio() >= 0.75]
    if len(cand) == 1:
        return cand[0]
    # apodo del mismo jugador: mismo apellido y nombre que empieza igual («Lolo Reyes» = «Lorenzo Reyes»)
    cand = [c for c in conocidos if (ck := _clave_nombre(c)) and len(ck) >= 2 and len(k) >= 2 and ck[-1] == k[-1]
            and ck[0][:2] == k[0][:2]]
    if len(cand) == 1:
        return cand[0]
    if len(k) == 1:  # ESPN a veces publica un solo nombre («Arturo» o «Vidal»)
        cand = [c for c in conocidos if k[0] in _clave_nombre(c)]
        if len(cand) == 1:
            return cand[0]
    return nombre


def alinear_jugadores(p: dict, conocidos: dict[str, set[str]]) -> dict:
    """Pone en eventos y planillas del partido los nombres de jugador que ya usa la base para su equipo."""
    def fix(f):
        if f.get("jugador") is None:
            return f
        return {**f, "jugador": nombre_conocido(f["jugador"], conocidos.get(f["equipo"], set()))}
    return {**p, "eventos": [fix(f) for f in p["eventos"]], "jugadores": [fix(f) for f in p["jugadores"]]}


def plan_chile(temporada: int, eventos: list[dict], resumenes: dict[str, dict], nombres: dict[str, str],
               partidos_base: set[tuple[str, str]], jugadores_base: set[tuple[str, str]],
               conocidos: dict[str, set[str]] | None = None) -> dict:
    """Partidos de Chile que faltan (completos) y planillas que faltan (solo jugadores). Puro."""
    completos, solo_jug, desconocidos, malos = [], [], [], []
    for e in eventos:
        if e["id"] not in resumenes:
            continue
        p = be.leer_partido(e, resumenes[e["id"]], "CHI", temporada)
        h = _homologar_partido(p, nombres)
        if h is None:
            desconocidos.append(f"{p['local']}–{p['visita']}")
            continue
        h = alinear_jugadores(h, conocidos or {})
        clave = (h["local"], h["visita"])
        if clave not in partidos_base:
            (completos if be.es_consistente(h) else malos).append(h)
        elif clave not in jugadores_base and h["jugadores"]:
            solo_jug.append(h)
    return {"completos": completos, "solo_jugadores": solo_jug, "desconocidos": desconocidos, "malos": malos}


def escribir_chile(db, temporada: int, plan: dict) -> None:
    comp = plan["completos"]
    if comp:
        tablas, _ = be.construir_tablas(comp)
        ids = sorted({f"espn_{p['id']}" for p in comp})
        db.subir("partidos", tablas["partidos"], "fecha,local,visita")
        db.borrar("eventos_partido", "match_id", ids, liga="CHI")
        db.subir("eventos_partido", tablas["eventos_partido"])
        db.subir("estadisticas_equipo_partido", tablas["estadisticas_equipo_partido"], "match_id,equipo")
        for p in comp:
            db.actualizar("fbref_calendario", {"marcador": p["calendario"]["marcador"]}, liga="CHI",
                          temporada=int(temporada), local=p["local"], visita=p["visita"])
    con_jug = comp + plan["solo_jugadores"]
    filas = [j for p in con_jug for j in p["jugadores"]]
    if filas:
        ids = sorted({f"espn_{p['id']}" for p in con_jug})
        db.borrar("jugadores_partido", "match_id", ids, liga="CHI")
        db.subir("jugadores_partido", pd.DataFrame(filas, columns=be.COLS_JUG))


def actualizar_chile(db, temporada: int, log=print) -> dict:
    import equipos  # noqa: PLC0415
    eventos = [e for e in be.eventos_temporada("CHI", temporada) if _terminado(e)]
    catalogo = equipos.cargar_equivalencias("csv")
    nombres = {}
    for e in eventos:
        for c in e["competitions"][0]["competitors"]:
            n = c["team"]["displayName"]
            canon = equipos.normalizar(n, catalogo)
            if canon:
                nombres[n] = canon
    pb = db.leer("partidos", liga="CHI", temporada=int(temporada), columnas="local,visita")
    jb = db.leer("jugadores_partido", liga="CHI", temporada=int(temporada), columnas="local,visita,equipo,jugador")
    partidos_base = set(zip(pb.get("local", []), pb.get("visita", [])))
    jugadores_base = set(zip(jb.get("local", []), jb.get("visita", [])))
    conocidos: dict[str, set[str]] = {}
    for eq, jug in zip(jb.get("equipo", []), jb.get("jugador", [])):
        conocidos.setdefault(eq, set()).add(jug)

    def falta(e):
        lados = {c["homeAway"]: c["team"]["displayName"] for c in e["competitions"][0]["competitors"]}
        clave = (nombres.get(lados["home"]), nombres.get(lados["away"]))
        return None in clave or clave not in partidos_base or clave not in jugadores_base

    res = be.resumenes("CHI", [e for e in eventos if falta(e)])
    plan = plan_chile(temporada, eventos, res, nombres, partidos_base, jugadores_base, conocidos)
    escribir_chile(db, temporada, plan)
    return {"liga": "CHI", "temporada": temporada, "nuevos": len(plan["completos"]),
            "planillas": len(plan["solo_jugadores"]), "malos": [f"{p['local']}–{p['visita']}" for p in plan["malos"]],
            "desconocidos": plan["desconocidos"]}


# ------------------------------------------------------------------ registro y orquestación
def ultima_corrida(db) -> dict | None:
    try:
        df = db.leer("actualizaciones", orden="inicio")
    except Exception:  # noqa: BLE001 - base sin la migración 003
        return None
    return None if len(df) == 0 else df.iloc[-1].to_dict()


def puede_correr(db, ahora: datetime | None = None, espera: int = ESPERA_MINUTOS) -> tuple[bool, str]:
    """Evita corridas seguidas o simultáneas desde la app."""
    u = ultima_corrida(db)
    if not u:
        return True, ""
    ahora = ahora or datetime.now(timezone.utc)
    inicio = pd.to_datetime(u["inicio"], utc=True)
    minutos = (ahora - inicio).total_seconds() / 60
    if u.get("estado") == "en_curso" and minutos < EN_CURSO_MAXIMO:
        return False, "Ya hay una actualización en curso."
    if u.get("estado") == "ok" and minutos < espera:
        return False, f"La última actualización fue hace {int(minutos)} min; espera {espera} min entre corridas."
    return True, ""


def resumen_texto(resultados: list[dict]) -> str:
    partes = []
    for r in resultados:
        if "error" in r:
            partes.append(f"{r['liga']} {r['temporada']}: error ({r['error']})")
            continue
        txt = f"{r['liga']} {r['temporada']}: {r['nuevos']} partidos nuevos"
        if r.get("planillas"):
            txt += f", {r['planillas']} planillas"
        if r.get("malos"):
            txt += f", {len(r['malos'])} sin cuadrar"
        if r.get("desconocidos"):
            txt += f", equipos fuera del catálogo: {', '.join(r['desconocidos'][:3])}"
        partes.append(txt)
    return "; ".join(partes)


def actualizar_todo(db, ligas: list[str] | None = None, origen: str = "manual", log=print,
                    hoy: date | None = None) -> list[dict]:
    """Actualiza las ligas pedidas (todas por defecto) y deja el registro en ``actualizaciones``."""
    ligas = [x for x in ORDEN if x in (ligas or ORDEN)]
    registro = None
    try:
        registro = db.insertar("actualizaciones", {"origen": origen, "estado": "en_curso"})
    except Exception as e:  # noqa: BLE001 - sin tabla de registro igual se actualiza
        log(f"(sin registro de actualizaciones: {e})")
    resultados = []
    for liga in ligas:
        for t in temporadas_en_curso(liga, hoy):
            t0 = time.time()
            try:
                r = actualizar_chile(db, t, log) if liga == "CHI" else actualizar_liga(db, liga, t, log)
            except Exception as e:  # noqa: BLE001 - una liga con error no frena las demás
                r = {"liga": liga, "temporada": t, "error": str(e)[:200]}
            resultados.append(r)
            log(f"{resumen_texto([r])} ({time.time() - t0:.0f} s)")
    estado = "error" if any("error" in r for r in resultados) else "ok"
    if registro is not None:
        try:
            db.actualizar("actualizaciones", {"estado": estado, "fin": datetime.now(timezone.utc).isoformat(),
                                               "detalle": resumen_texto(resultados)[:4000]}, id=registro["id"])
        except Exception as e:  # noqa: BLE001
            log(f"(no se pudo cerrar el registro: {e})")
    return resultados


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ligas", nargs="*", help=f"ligas ({', '.join(ORDEN)}); por defecto todas")
    ap.add_argument("--origen", default="manual", help="se guarda en el registro (manual, rutina, app)")
    a = ap.parse_args(argv)
    import db_supabase as db  # noqa: PLC0415
    ligas = [x.upper() for x in a.ligas] or None
    if ligas and set(ligas) - set(ORDEN):
        ap.error(f"ligas desconocidas: {sorted(set(ligas) - set(ORDEN))}")
    res = actualizar_todo(db, ligas, a.origen)
    return 1 if any("error" in r for r in res) else 0


if __name__ == "__main__":
    sys.exit(main())
