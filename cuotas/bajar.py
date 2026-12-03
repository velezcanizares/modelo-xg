"""Baja las cuotas de la próxima fecha desde OddsPapi y las guarda en ``cuotas_ml`` (migración 007).

Uso:
    python -m cuotas.bajar              # simulación: imprime la tabla y no escribe nada
    python -m cuotas.bajar --guardar    # escribe en Supabase (necesita SUPABASE_SECRET_KEY)

Variables de entorno:
    ODDSPAPI_API_KEY (u ODDSPAPI_KEY)  clave de OddsPapi; también se busca en st.secrets. Sin clave: avisa y sale con 0.
    ODDSPAPI_TORNEO_CHILE              id del torneo de la Primera División de Chile (si no, se busca una vez)
    SUPABASE_URL / SUPABASE_KEY        para leer ``pronosticos_ml`` (los partidos por jugar) y las equivalencias
    SUPABASE_SECRET_KEY                solo con --guardar

Presupuesto de solicitudes por corrida (plan gratuito: 250 al mes): partidos + cuotas = 2. El catálogo de
mercados y el torneo se piden una sola vez y se guardan 30 días en ``.cache_cuotas/`` (3 o 4 solicitudes la
primera vez; 3 si ``ODDSPAPI_TORNEO_CHILE`` está definido). Si no hay partidos por jugar en los próximos días, no se hace
ninguna. Cupo agotado: avisa y sale con 0 (no rompe el flujo diario). Otros errores: salen con 1.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
for _r in (RAIZ, RAIZ / "supabase"):
    if str(_r) not in sys.path:
        sys.path.insert(0, str(_r))

import equipos  # noqa: E402
from cuotas import oddspapi, parseo  # noqa: E402

CACHE = Path(os.environ.get("CUOTAS_CACHE", RAIZ / ".cache_cuotas")) / "oddspapi.json"
VIGENCIA_DIAS = 30
CASA = "pinnacle"
DIAS = 7
CONFLICTO = "liga,fecha,local,visita,mercado,casa"


# ---------------------------------------------------------------- caché del torneo y del catálogo

def _leer_cache(ahora: dt.datetime) -> dict:
    try:
        d = json.loads(CACHE.read_text(encoding="utf-8"))
        guardado = dt.datetime.fromisoformat(d["guardado"])
        if (ahora - guardado).days < VIGENCIA_DIAS:
            return d
    except Exception:  # noqa: BLE001  (no existe, ilegible o vencido)
        pass
    return {}


def _guardar_cache(d: dict, ahora: dt.datetime) -> None:
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps({**d, "guardado": ahora.isoformat()}, ensure_ascii=False), encoding="utf-8")
    except OSError as e:
        print(f"aviso: no se pudo guardar la caché ({e})")


def _torneo_y_mercados(cli, ahora: dt.datetime) -> tuple[object, dict]:
    """Id del torneo y mercados resueltos, usando la caché; cada pieza que falta cuesta una solicitud."""
    cache = _leer_cache(ahora)
    torneo = os.environ.get("ODDSPAPI_TORNEO_CHILE", "").strip() or cache.get("torneo_id")
    if not torneo:
        elegido = parseo.elegir_torneo_chile(cli.torneos())
        if elegido is None:
            raise oddspapi.OddsPapiError("No se encontró la Primera División de Chile en /tournaments; "
                                         "define ODDSPAPI_TORNEO_CHILE con el id del torneo")
        torneo = elegido["id"]
        print(f"torneo descubierto: {elegido['nombre']} ({elegido['categoria']}) id={torneo}; "
              f"fíjalo con ODDSPAPI_TORNEO_CHILE={torneo}")
        cache["torneo_id"] = torneo
    resolucion = cache.get("mercados")
    if not resolucion:
        resolucion = parseo.resolver_mercados(cli.mercados())
        cache["mercados"] = resolucion
        faltan = sorted(set(parseo.MERCADOS) - {v["mercado"] for v in resolucion.values()})
        print(f"catálogo de mercados: {len(resolucion)} de {len(parseo.MERCADOS)} mercados con id "
              f"(ids {', '.join(sorted(resolucion, key=lambda k: int(k) if k.isdigit() else 0))})")
        if faltan:
            print("  sin id en el catálogo (quedan sin cuota): " + ", ".join(faltan))
    _guardar_cache(cache, ahora)
    return torneo, resolucion


# ---------------------------------------------------------------- Supabase

def _supabase():
    import db_supabase
    return db_supabase


def _nuestros_partidos(db, hoy: dt.date, dias: int) -> pd.DataFrame | None:
    """Partidos por jugar de ``pronosticos_ml`` en los próximos ``dias``; ``None`` si no hay Supabase configurado."""
    if not db.configurado():
        return None
    p = db.leer("pronosticos_ml", columnas="fecha,local,visita,temporada")
    if len(p) == 0:
        return p
    p = p.drop_duplicates(["fecha", "local", "visita"]).copy()
    f = pd.to_datetime(p["fecha"]).dt.date
    return p[(f >= hoy) & (f <= hoy + dt.timedelta(days=dias))].reset_index(drop=True)


def _equivalencias(db) -> dict:
    eq = equipos.cargar_equivalencias("csv")
    if db is not None and db.configurado():
        try:
            eq.update(dict(zip(*[db.leer("equivalencia_equipos")[c] for c in ("nombre_fuente", "nombre")])))
        except Exception:  # noqa: BLE001  (sin red o sin tabla: basta la semilla)
            pass
    return eq


def filas_para_base(filas: pd.DataFrame, liga: str, ahora: dt.datetime) -> pd.DataFrame:
    """Filas con el esquema de ``cuotas_ml``: fechas como texto y ``liga``/``temporada``/``actualizado``."""
    f = filas.copy()
    f["liga"] = liga
    temporada = f["temporada"] if "temporada" in f else pd.Series(index=f.index, dtype=float)
    f["temporada"] = [int(t) if pd.notna(t) else d.year for t, d in zip(temporada, f["fecha"])]
    f["fecha"] = [d.isoformat() for d in f["fecha"]]
    f["obtenido"] = [t.isoformat() for t in f["obtenido"]]
    f["actualizado"] = ahora.astimezone(dt.timezone.utc).isoformat()
    for c in ("cuota", "linea", "prob_implicita", "prob_sin_margen"):
        f[c] = [None if pd.isna(v) else float(v) for v in f[c]]
    return f[["liga", "temporada", "fecha", "local", "visita", "mercado", "casa", "cuota", "linea",
              "prob_implicita", "prob_sin_margen", "obtenido", "actualizado"]]


def guardar(db, filas: pd.DataFrame, hoy: dt.date, ahora: dt.datetime) -> int:
    """Borra las cuotas de fechas pasadas y sube las nuevas (upsert: solo queda la última cuota)."""
    if not db.puede_escribir():
        raise oddspapi.OddsPapiError("falta SUPABASE_SECRET_KEY en el entorno: no se puede escribir")
    esquema = os.environ.get("SUPABASE_SCHEMA", "public")
    db.cliente_escritura().schema(esquema).table("cuotas_ml").delete().lt("fecha", hoy.isoformat()).execute()
    if len(filas) == 0:
        return 0
    return db.subir("cuotas_ml", filas_para_base(filas, parseo.LIGA, ahora), conflicto=CONFLICTO)


# ---------------------------------------------------------------- principal

def _imprimir(filas: pd.DataFrame) -> None:
    pd.set_option("display.width", 200)
    t = filas.copy()
    t["fecha"] = t["fecha"].astype(str)
    t["prob_sin_margen"] = t["prob_sin_margen"].map(lambda v: "" if pd.isna(v) else f"{v * 100:.1f}%")
    t["prob_implicita"] = t["prob_implicita"].map(lambda v: f"{v * 100:.1f}%")
    t["obtenido"] = [x.strftime("%d-%m %H:%M") for x in t["obtenido"]]
    print(t[parseo.COLUMNAS_SALIDA].to_string(index=False))


def main(argv: list[str] | None = None, cliente=None) -> int:
    """CLI. ``cliente`` permite inyectar uno falso en las pruebas."""
    ap = argparse.ArgumentParser(prog="python -m cuotas.bajar", description=__doc__.split("\n")[0])
    ap.add_argument("--guardar", action="store_true", help="escribe en cuotas_ml (si no, solo imprime)")
    ap.add_argument("--dias", type=int, default=DIAS, help=f"ventana de partidos desde hoy (por defecto {DIAS})")
    ap.add_argument("--casa", default=CASA, help=f"casa de apuestas (slug de OddsPapi; por defecto {CASA})")
    args = ap.parse_args(argv)
    t0 = time.time()
    ahora = dt.datetime.now(dt.timezone.utc)
    hoy = parseo.hoy_chile()

    if cliente is None:
        clave = oddspapi.obtener_clave()
        if not clave:
            print("No hay clave de OddsPapi (ODDSPAPI_API_KEY u ODDSPAPI_KEY): no se bajan cuotas.")
            return 0
        cliente = oddspapi.ClienteOddsPapi(clave)

    try:
        try:
            db = _supabase()
            nuestros = _nuestros_partidos(db, hoy, args.dias)
        except Exception as e:  # noqa: BLE001
            if args.guardar:
                raise
            print(f"aviso: sin Supabase ({oddspapi.enmascarar(e)}); se usan los partidos de OddsPapi")
            db, nuestros = None, None
        if nuestros is not None and len(nuestros) == 0:
            print(f"No hay partidos por jugar en pronosticos_ml en los próximos {args.dias} días: no se pide nada.")
            return 0
        torneo, resolucion = _torneo_y_mercados(cliente, ahora)
        desde = dt.datetime.combine(hoy, dt.time.min, tzinfo=parseo.ZONA).astimezone(dt.timezone.utc)
        hasta = desde + dt.timedelta(days=args.dias + 1)
        fmt = "%Y-%m-%dT%H:%M:%S.000Z"
        partidos = parseo.parsear_partidos(cliente.partidos(torneo, desde.strftime(fmt), hasta.strftime(fmt)))
        cuotas = parseo.parsear_cuotas(cliente.cuotas(torneo, args.casa), resolucion, ahora)
        filas, sin_eq, sin_partido = parseo.unir_partidos(cuotas, partidos, _equivalencias(db), nuestros)
        print(f"solicitudes a OddsPapi: {cliente.solicitudes}; partidos: {len(partidos)}; "
              f"cuotas: {len(cuotas)}; filas unidas: {len(filas)}")
        if sin_eq:
            print("equipos de OddsPapi sin equivalencia (agrégalos a equivalencia_equipos): " + ", ".join(sin_eq))
        if sin_partido:
            print("partidos de OddsPapi sin partido nuestro: " + "; ".join(map(str, sin_partido)))
        if len(filas):
            _imprimir(filas)
        if not args.guardar:
            print(f"(sin --guardar: no se escribió nada) {time.time() - t0:.0f} s")
            return 0
        n = guardar(db, filas, hoy, ahora)
        print(f"cuotas_ml: {n} filas guardadas; listo en {time.time() - t0:.0f} s")
        return 0
    except oddspapi.CuotaAgotada as e:
        print(f"AVISO: {oddspapi.enmascarar(e, getattr(cliente, 'clave', None))}. No se actualizan las cuotas.")
        return 0
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {oddspapi.enmascarar(e, getattr(cliente, 'clave', None))}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
