"""Baja las cuotas de la próxima fecha desde OddsPapi y las guarda en ``cuotas_ml`` (migración 007) y en
``cuotas_archivo`` (migración 008, la última cuota antes de cada partido; si no existe, solo avisa).

Uso:
    python -m cuotas.bajar              # simulación: imprime la tabla y no escribe nada
    python -m cuotas.bajar --guardar    # escribe en Supabase (necesita SUPABASE_SECRET_KEY)
    python -m cuotas.bajar --guardar --casa bet365        # una sola casa
    python -m cuotas.bajar --guardar --casa pinnacle,bet365  # varias, separadas por coma (por defecto, ambas)

Variables de entorno:
    ODDSPAPI_API_KEY (u ODDSPAPI_KEY)  clave de OddsPapi; también se busca en st.secrets. Sin clave: avisa y sale con 0.
    ODDSPAPI_TORNEO_CHILE              id del torneo de la Primera División de Chile (si no, se busca una vez)
    SUPABASE_URL / SUPABASE_KEY        para leer ``pronosticos_ml`` (los partidos por jugar) y las equivalencias
    SUPABASE_SECRET_KEY                solo con --guardar

Presupuesto de solicitudes por corrida (plan gratuito: 250 al mes): partidos (una vez) + cuotas de cada casa
(una por casa) = 3 con las dos casas por defecto; unas 90 al mes con 30 corridas. El catálogo de mercados y el
torneo se piden una sola vez y se guardan 30 días en ``.cache_cuotas/``: la primera corrida suma 1 o 2 más
(catálogo, y torneo si ``ODDSPAPI_TORNEO_CHILE`` no está definido), en total 4 o 5. Si no hay partidos por jugar
en los próximos días, no se hace ninguna. Una casa que falla con un error de OddsPapi o no trae cuotas avisa y
no detiene a la otra; si ninguna trae cuotas y hubo algún error, sale con 1. Cupo agotado: avisa, guarda lo ya
bajado (si lo hay) y sale con 0 (no rompe el flujo diario). Clave inválida y otros errores: salen con 1.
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
from modelo.archivo import es_tabla_inexistente  # noqa: E402

CACHE = Path(os.environ.get("CUOTAS_CACHE", RAIZ / ".cache_cuotas")) / "oddspapi.json"
VIGENCIA_DIAS = 30
VERSION_CACHE = 2       # subirla descarta lo guardado (la 1 podía traer un torneo antiguo)
CASAS = ("pinnacle", "bet365")  # por defecto; Bet365 trae córners y Pinnacle no
DIAS = 7
CONFLICTO = "liga,fecha,local,visita,mercado,casa"
TABLA_ARCHIVO = "cuotas_archivo"  # migración 008: última cuota antes de cada partido


# ---------------------------------------------------------------- caché del torneo y del catálogo

def _leer_cache(ahora: dt.datetime) -> dict:
    try:
        d = json.loads(CACHE.read_text(encoding="utf-8"))
        guardado = dt.datetime.fromisoformat(d["guardado"])
        if d.get("version") == VERSION_CACHE and (ahora - guardado).days < VIGENCIA_DIAS:
            return d
    except Exception:  # noqa: BLE001  (no existe, ilegible o vencido)
        pass
    return {}


def _guardar_cache(d: dict, ahora: dt.datetime) -> None:
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps({**d, "version": VERSION_CACHE, "guardado": ahora.isoformat()}, ensure_ascii=False), encoding="utf-8")
    except OSError as e:
        print(f"aviso: no se pudo guardar la caché ({e})")


# ---------------------------------------------------------------- casas

def _casas(texto: str) -> list[str]:
    """``--casa``: una o varias casas separadas por coma, sin repetir y en el orden dado."""
    out: list[str] = []
    for c in str(texto).split(","):
        c = c.strip().lower()
        if c and c not in out:
            out.append(c)
    if not out:
        raise argparse.ArgumentTypeError("indica al menos una casa (p. ej. pinnacle,bet365)")
    return out


def _juntar(partes: list[pd.DataFrame]) -> pd.DataFrame:
    partes = [p for p in partes if len(p)]
    if not partes:
        return pd.DataFrame(columns=parseo.COLUMNAS_CUOTAS)
    return pd.concat(partes, ignore_index=True)


def _bajar_cuotas(cliente, torneo, casas: list[str], resolucion: dict, ahora: dt.datetime):
    """Una solicitud a ``odds-by-tournaments`` por casa (la espera mínima la pone el cliente).

    Una casa que falla con ``OddsPapiError`` o llega sin cuotas avisa y no detiene a las demás. La clave
    inválida sale del todo. El cupo agotado corta las demás casas y devuelve lo ya bajado.
    Devuelve ``(cuotas, casas_con_error, cupo_agotado)``.
    """
    partes, fallas = [], []
    for casa in casas:
        try:
            resp = cliente.cuotas(torneo, casa)
        except oddspapi.CuotaAgotada as e:
            return _juntar(partes), fallas, e
        except oddspapi.ClaveInvalida:
            raise
        except oddspapi.OddsPapiError as e:
            print(f"aviso: {casa}: {oddspapi.enmascarar(e, getattr(cliente, 'clave', None))}; se sigue sin {casa}")
            fallas.append(casa)
            continue
        c = parseo.parsear_cuotas(resp, resolucion, ahora)
        if len(c) == 0:
            print(f"aviso: OddsPapi no trajo cuotas de {casa} para el torneo {torneo}")
        partes.append(c)
    return _juntar(partes), fallas, None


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
    """Borra las cuotas de fechas pasadas y sube las nuevas (upsert: solo queda la última cuota).

    Después actualiza ``cuotas_archivo`` (migración 008) con las mismas filas de hoy en adelante, para conservar
    la última cuota de antes de cada partido. Sin esa tabla solo avisa; otro error se propaga.
    """
    if not db.puede_escribir():
        raise oddspapi.OddsPapiError("falta SUPABASE_SECRET_KEY en el entorno: no se puede escribir")
    esquema = os.environ.get("SUPABASE_SCHEMA", "public")
    db.cliente_escritura().schema(esquema).table("cuotas_ml").delete().lt("fecha", hoy.isoformat()).execute()
    if len(filas) == 0:
        return 0
    base = filas_para_base(filas, parseo.LIGA, ahora)
    n = db.subir("cuotas_ml", base, conflicto=CONFLICTO)
    archivar(db, base, hoy)
    return n


def archivar(db, base: pd.DataFrame, hoy: dt.date) -> int:
    """Upsert en ``cuotas_archivo`` de las filas (ya con el esquema de la base) de partidos de hoy en adelante.
    La base rechaza los partidos pasados; se filtran antes para no perder el lote entero."""
    futuras = base[base["fecha"] >= hoy.isoformat()]
    if len(futuras) == 0:
        return 0
    try:
        n = db.subir(TABLA_ARCHIVO, futuras, conflicto=CONFLICTO)
    except Exception as e:  # noqa: BLE001 - solo se tolera la tabla inexistente
        if not es_tabla_inexistente(e):
            raise
        print(f"aviso: no existe {TABLA_ARCHIVO} (aplica supabase/migraciones/008_cuotas_archivo.sql); "
              "las cuotas no se archivan")
        return 0
    print(f"{TABLA_ARCHIVO}: {n} filas archivadas")
    return n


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
    ap.add_argument("--casa", type=_casas, default=",".join(CASAS),
                    help="casa o casas de apuestas (slugs de OddsPapi, separados por coma; "
                         f"por defecto {','.join(CASAS)})")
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
        if len(partidos) == 0:  # torneo terminado o cambiado: se olvida para buscarlo de nuevo
            cache = _leer_cache(ahora)
            if cache.pop("torneo_id", None) is not None:
                _guardar_cache(cache, ahora)
            print(f"OddsPapi no tiene partidos del torneo {torneo} en la ventana: no se actualizan las cuotas.")
            return 0
        cuotas, fallas, agotado = _bajar_cuotas(cliente, torneo, args.casa, resolucion, ahora)
        if len(cuotas) == 0:
            if agotado is not None:
                raise agotado  # lo trata el aviso de abajo: sale con 0
            if fallas:
                print("ERROR: ninguna casa trajo cuotas (con error: " + ", ".join(fallas) + ")")
                return 1
        filas, sin_eq, sin_partido = parseo.unir_partidos(cuotas, partidos, _equivalencias(db), nuestros)
        print(f"solicitudes a OddsPapi: {cliente.solicitudes}; casas: {', '.join(args.casa)}; "
              f"partidos: {len(partidos)}; cuotas: {len(cuotas)}; filas unidas: {len(filas)}")
        if sin_eq:
            print("equipos de OddsPapi sin equivalencia (agrégalos a equivalencia_equipos): " + ", ".join(sin_eq))
        if sin_partido:
            print("partidos de OddsPapi sin partido nuestro: " + "; ".join(map(str, sin_partido)))
        if len(filas):
            _imprimir(filas)
        if not args.guardar:
            print(f"(sin --guardar: no se escribió nada) {time.time() - t0:.0f} s")
        else:
            n = guardar(db, filas, hoy, ahora)
            print(f"cuotas_ml: {n} filas guardadas; listo en {time.time() - t0:.0f} s")
        if agotado is not None:
            print(f"AVISO: {oddspapi.enmascarar(agotado, getattr(cliente, 'clave', None))}. "
                  "Solo se actualizaron las casas ya bajadas.")
        return 0
    except oddspapi.CuotaAgotada as e:
        print(f"AVISO: {oddspapi.enmascarar(e, getattr(cliente, 'clave', None))}. No se actualizan las cuotas.")
        return 0
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {oddspapi.enmascarar(e, getattr(cliente, 'clave', None))}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
