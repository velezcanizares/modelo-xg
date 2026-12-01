"""Actualización incremental de todas las ligas (E13): la usan el botón «Actualizar datos» de la app y las
rutinas programadas.

Por liga, para la temporada en curso, pide a ESPN el calendario y baja SOLO los partidos terminados que todavía
no están en la base (más rápido que ``bajar_espn.py``, que reemplaza temporadas completas):

- Ligas ESPN (ARG, BRA, ENG, ESP, ITA, GER, FRA): agrega partidos, eventos, estadísticas y planillas de los
  partidos nuevos y rehace el calendario de la temporada (marcadores, jornadas y partidos por jugar),
  conservando árbitro, asistencia y estadio de los partidos ya cargados.
- Chile (CHI): mismo camino ESPN que las otras ligas, pero solo desde ``FECHA_CORTE_CHI`` (2026-11-29, ver
  ``fuente_chile.py``). Los partidos anteriores al corte vienen de FBref y nunca se agregan, cambian ni borran
  (``partidos``, ``fbref_calendario``, ``eventos_partido``, ``estadisticas_equipo_partido``); las planillas
  2026 anteriores al corte las recarga ``bajar_espn.py``. Desde el corte escribe solo ids ``espn_`` y no deja
  filas de otra fuente para el mismo partido. Los scripts FBref de Chile quedaron solo para consulta.

Cada corrida queda en la tabla ``actualizaciones`` (migración 003): inicio, fin, origen, estado y detalle.
Antes de empezar, la corrida se reserva en la base con ``reservar_actualizacion`` (migración 005, E14): una sola
en curso a la vez y 15 minutos entre corridas (salvo ``--origen rutina``). Si la base no concede la reserva, no
se actualiza nada, se muestra el motivo y el comando sale con código 0. Sin la migración 005, sigue como antes.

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
from fuente_chile import FECHA_CORTE_CHI  # noqa: E402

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
def _desde(liga: str) -> date | None:
    """Primera fecha que se escribe: el corte para Chile; el resto de las ligas, todas."""
    return FECHA_CORTE_CHI if liga == "CHI" else None


def plan_liga(liga: str, temporada: int, eventos: list[dict], calendario_base: pd.DataFrame,
              resumenes: dict[str, dict], desde: date | None = None,
              catalogo: dict[str, str] | None = None) -> dict:
    """Qué escribir (puro, sin red): filas nuevas y el calendario completo de la temporada.

    Con ``desde`` solo se escriben partidos con fecha >= ``desde`` (las jornadas se cuentan con todos).
    Con ``catalogo`` esos partidos salen con los nombres canónicos; un equipo desconocido levanta
    ``EquipoSinEquivalencia`` antes de escribir nada.
    """
    previos = {}
    for r in calendario_base.to_dict("records"):
        i = _id_espn(r.get("match_report"))
        if i and r.get("marcador") not in (None, "") and not pd.isna(r.get("marcador")):
            previos[i] = r
    partidos = [be.leer_partido(e, resumenes.get(e["id"]), liga, temporada) for e in eventos]
    visibles = [p for p in partidos if desde is None or p["calendario"]["fecha"] >= desde.isoformat()]
    if catalogo is not None:
        visibles = be.homologar_partidos(visibles, catalogo)
    nuevos = [p for p in visibles if p["jugado"] and p["id"] not in previos]
    malos = [p for p in nuevos if not be.es_consistente(p)]
    ids_malos = {p["id"] for p in malos}
    buenos = [p for p in nuevos if p["id"] not in ids_malos]
    wk = be.jornadas(partidos)
    ids_nuevos = {x["id"] for x in nuevos}
    cal = []
    for p in visibles:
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
        if liga == "CHI":  # una sola fuente por partido: fuera cualquier fila de otra fuente del mismo partido
            for p in plan["nuevos"]:
                c = p["calendario"]
                for tabla in ("eventos_partido", "estadisticas_equipo_partido", "jugadores_partido"):
                    db.borrar(tabla, "fecha", [c["fecha"]], liga=liga, temporada=c["temporada"],
                              local=c["local"], visita=c["visita"])
        db.subir("partidos", t["partidos"], "fecha,local,visita")
        db.borrar("eventos_partido", "match_id", ids, liga=liga)
        db.subir("eventos_partido", t["eventos_partido"])
        est = t["estadisticas_equipo_partido"]
        if liga == "CHI":
            est = be.alinear_columnas(db, "estadisticas_equipo_partido", est, liga, t["partidos"]["temporada"].iloc[0])
        db.subir("estadisticas_equipo_partido", est, "match_id,equipo")
        db.borrar("jugadores_partido", "match_id", ids, liga=liga)
        db.subir("jugadores_partido", t["jugadores_partido"])
        if liga != "CHI":  # el catálogo de Chile es el de FBref: no se pisa con nombres de ESPN
            db.subir("equivalencia_equipos", be.catalogo(t, liga), "nombre_fuente")
    cal = plan["calendario"]
    for codigo in sorted(set(cal["temporada"])):
        sub = cal[cal["temporada"] == codigo]
        if liga == "CHI":  # solo las filas desde el corte; las de FBref anteriores no se tocan
            be.borrar_desde_corte(db, "fbref_calendario", liga, int(codigo), sub["fecha"])
            if len(sub):
                db.subir("fbref_calendario", be.alinear_columnas(db, "fbref_calendario", sub, liga, int(codigo)))
        else:
            db.reemplazar("fbref_calendario", sub, liga=liga, temporada=int(codigo))


def actualizar_liga(db, liga: str, temporada: int, log=print) -> dict:
    eventos = be.eventos_temporada(liga, temporada)
    if not eventos:
        return {"liga": liga, "temporada": temporada, "nuevos": 0, "malos": []}
    desde = _desde(liga)
    ids = {e["id"] for e in eventos}
    base = db.leer("fbref_calendario", liga=liga, columnas=",".join(c for c in be.COLS_CAL if c != "liga"))
    if len(base):
        base = base[base["match_report"].map(_id_espn).isin(ids)]
    previos = {_id_espn(u) for u, m in zip(base.get("match_report", []), base.get("marcador", [])) if m}
    faltan = [e for e in eventos if _terminado(e) and e["id"] not in previos
              and (desde is None or be.fecha_evento(e, liga) >= desde)]
    res = be.resumenes(liga, faltan)
    catalogo = None
    if liga == "CHI":  # nombres canónicos del catálogo, como en la historia FBref
        import equipos  # noqa: PLC0415
        catalogo = equipos.cargar_equivalencias("csv")
    plan = plan_liga(liga, temporada, eventos, base, res, desde, catalogo)
    escribir_liga(db, liga, plan)
    return {"liga": liga, "temporada": temporada, "nuevos": len(plan["nuevos"]),
            "malos": [f"{p['local']}–{p['visita']}" for p in plan["malos"]]}


# ------------------------------------------------------------------ Chile (homologación de nombres)
def _homologar_partido(p: dict, nombres: dict[str, str]) -> dict | None:
    """Pone los nombres del catálogo en todas las filas del partido; None si algún equipo no está."""
    return be.homologar_partido(p, nombres)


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
    """Partidos de Chile con fecha >= corte que faltan (completos) y planillas que faltan (solo jugadores). Puro."""
    completos, solo_jug, desconocidos, malos = [], [], [], []
    for e in eventos:
        if e["id"] not in resumenes:
            continue
        p = be.leer_partido(e, resumenes[e["id"]], "CHI", temporada)
        if p["calendario"]["fecha"] < FECHA_CORTE_CHI.isoformat():
            continue  # antes del corte es de FBref: no se agrega ni se completa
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


def actualizar_chile(db, temporada: int, log=print) -> dict:
    """Chile usa el mismo camino ESPN que las demás ligas, solo desde ``FECHA_CORTE_CHI``."""
    return actualizar_liga(db, "CHI", temporada, log)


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
        if "rechazada" in r:
            partes.append(f"No se actualizó: {r['rechazada']}")
            continue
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


def reservar(db, origen: str) -> tuple[bool, int | None, str]:
    """Reserva atómica de la corrida con ``reservar_actualizacion`` (migración 005).

    Devuelve ``(True, id, "")`` si la base concede la reserva (ya insertó la fila ``en_curso``),
    ``(False, None, motivo)`` si la rechaza, y levanta la excepción del cliente si la función no existe.
    """
    filas = db.rpc("reservar_actualizacion", {"p_origen": origen, "p_espera_min": ESPERA_MINUTOS,
                                               "p_en_curso_max": EN_CURSO_MAXIMO})
    fila = (filas[0] if filas else {}) if isinstance(filas, list) else (filas or {})
    if fila.get("id") is None:
        return False, None, fila.get("motivo") or "La base no concedió la actualización."
    return True, int(fila["id"]), ""


def _funcion_inexistente(e: Exception) -> bool:
    """La base no tiene ``reservar_actualizacion`` (sin la migración 005) o el cliente no sabe llamar funciones.
    Cualquier otro error (permiso, red, índice único) no es motivo para correr sin reserva (L49)."""
    if isinstance(e, AttributeError):
        return True
    return getattr(e, "code", None) in ("PGRST202", "42883") or "Could not find the function" in str(e)


def _registro_sin_reserva(db, origen: str, log) -> tuple[dict | None, str]:
    """Camino anterior a la migración 005: la app mira la espera y después se inserta la fila."""
    if origen == "app":
        ok, motivo = puede_correr(db)
        if not ok:
            return None, motivo
    try:
        return db.insertar("actualizaciones", {"origen": origen, "estado": "en_curso"}), ""
    except Exception as e:  # noqa: BLE001 - sin tabla de registro igual se actualiza
        log(f"(sin registro de actualizaciones: {e})")
        return None, ""


def actualizar_todo(db, ligas: list[str] | None = None, origen: str = "manual", log=print,
                    hoy: date | None = None) -> list[dict]:
    """Actualiza las ligas pedidas (todas por defecto) y deja el registro en ``actualizaciones``.

    Si la base no concede la reserva (otra corrida en curso o la espera entre corridas), no escribe nada y
    devuelve ``[{"rechazada": motivo}]``.
    """
    ligas = [x for x in ORDEN if x in (ligas or ORDEN)]
    registro = None
    try:
        concedida, id_reserva, motivo = reservar(db, origen)
    except Exception as e:  # noqa: BLE001
        if not _funcion_inexistente(e):  # permiso, red, índice único...: no se corre sin reserva (L49)
            concedida, motivo = False, f"No se pudo reservar la actualización: {str(e)[:200]}"
        else:  # base sin la migración 005 (o sin rpc): como antes
            log(f"(sin reserva atómica: {str(e)[:200]})")
            registro, motivo = _registro_sin_reserva(db, origen, log)
            concedida = not motivo
    else:
        registro = {"id": id_reserva} if concedida else None
    if not concedida:
        log(motivo)
        return [{"rechazada": motivo}]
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
    falla = any("error" in r or str(r.get("rechazada", "")).startswith("No se pudo reservar") for r in res)
    return 1 if falla else 0  # rechazada por otra corrida o por la espera: 0, no es una falla


if __name__ == "__main__":
    sys.exit(main())
