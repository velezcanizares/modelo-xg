"""Pronósticos de partidos por jugar y su persistencia (M5, spec S16).

Para cada partido del calendario sin marcador, estima el valor esperado de goles, tarjetas y
córners de cada equipo (``ModeloPoisson`` de producción, alpha = 1.0, entrenado con todas las
filas entrenables anteriores al primer partido por jugar) y de ahí la probabilidad de los 24
mercados de S14 (``modelo.modelos``: Poisson o binomial negativa según la dispersión
estimada en el entrenamiento).

Regla anti-fuga: las filas por jugar no aportan nada al historial. Primero se calculan las
variables históricas; cada fecha por jugar se calcula aparte, como si el partido se jugara
ese día, solo con la historia (así un partido por jugar nunca afecta a otro).

Uso (desde la raíz del repositorio)::

    python -m modelo.pronosticar               # solo imprime; no escribe
    python -m modelo.pronosticar --guardar     # reemplaza pronosticos_ml (fecha >= hoy en Chile)
    python -m modelo.pronosticar --validar     # corre además la validación walk-forward (M3)
    python -m modelo.pronosticar --guardar --validar   # y reemplaza validacion_ml y calibracion_ml

Con --guardar, después de escribir pronosticos_ml agrega (solo agrega) a ``pronosticos_archivo``
los partidos de la próxima fecha cuyo pronóstico cambió (A1, ``modelo/archivo.py``).

Lee con las credenciales de ``db_supabase`` (SUPABASE_URL y SUPABASE_KEY, o secrets.toml).
Escribir exige ``SUPABASE_SECRET_KEY`` en el entorno; la clave nunca se imprime. Todo se valida
antes de escribir: si algo falla, sale con código 1 y no toca la base.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from modelo.archivo import archivar, es_tabla_inexistente, filas_archivo, proxima_fecha
from modelo.modelos import ModeloPoisson, estimar_dispersion, filas_entrenables
from modelo.validacion import OBJETIVOS, probabilidades_mercados
from modelo.variables import VERSION, construir_variables, filas_equipo_partido

ZONA = ZoneInfo("America/Santiago")
MODELO = "poisson"
CONFIABLE = "mejora significativa"
COLUMNAS_PRON = ["temporada", "fecha", "jornada", "local", "visita", "mercado", "prob",
                 "lambda_local", "lambda_visita", "modelo"]


def hoy_chile() -> dt.date:
    """Fecha de hoy en Chile."""
    return dt.datetime.now(ZONA).date()


# ------------------------------------------------------------------ partidos por jugar


def partidos_por_jugar(calendario: pd.DataFrame, partidos: pd.DataFrame, liga: str = "CHI",
                       desde=None) -> pd.DataFrame:
    """Filas del calendario de ``liga`` sin marcador, sin partido jugado y con fecha >= ``desde``.

    ``desde`` por defecto es hoy en Chile. Un partido está jugado si su (fecha, local,
    visita) aparece en ``partidos``. Devuelve ``temporada, jornada, fecha, local, visita,
    arbitro`` (``jornada`` viene de ``wk``).
    """
    desde = pd.Timestamp(desde if desde is not None else hoy_chile())
    cal = calendario.copy()
    if "liga" in cal.columns:
        cal = cal[cal["liga"] == liga]
    cal["fecha"] = pd.to_datetime(cal["fecha"])
    marcador = cal["marcador"].astype("string").str.strip() if "marcador" in cal.columns \
        else pd.Series("", index=cal.index, dtype="string")
    cal = cal[marcador.isna() | (marcador == "")]
    cal = cal[cal["fecha"] >= desde]
    p = partidos
    if "liga" in p.columns:
        p = p[p["liga"] == liga]
    jugados = set(zip(pd.to_datetime(p["fecha"]), p["local"], p["visita"])) if len(p) else set()
    clave = list(zip(cal["fecha"], cal["local"], cal["visita"]))
    cal = cal[[k not in jugados for k in clave]]
    out = pd.DataFrame({
        "temporada": pd.to_numeric(cal["temporada"]).astype(int).to_numpy(),
        "jornada": cal["wk"].to_numpy() if "wk" in cal.columns else None,
        "fecha": cal["fecha"].to_numpy(), "local": cal["local"].to_numpy(),
        "visita": cal["visita"].to_numpy(),
        "arbitro": cal["arbitro"].to_numpy() if "arbitro" in cal.columns else None,
    })
    out = out.drop_duplicates(["temporada", "local", "visita"])
    return out.sort_values(["fecha", "local"], kind="mergesort").reset_index(drop=True)


# ------------------------------------------------------------------ variables


def _filas_futuras(por_jugar: pd.DataFrame, columnas) -> pd.DataFrame:
    """Dos filas (local y visita) por partido por jugar, con objetivos NaN."""
    filas = []
    for r in por_jugar.itertuples(index=False):
        for es_local in (1, 0):
            filas.append({
                "temporada": r.temporada, "fecha": pd.Timestamp(r.fecha), "local": r.local,
                "visita": r.visita, "equipo": r.local if es_local else r.visita,
                "rival": r.visita if es_local else r.local, "es_local": es_local, "neutral": 0,
                "arbitro": getattr(r, "arbitro", None),
                "jornada": getattr(r, "jornada", getattr(r, "wk", None))})
    f = pd.DataFrame(filas)
    for c in columnas:
        if c not in f.columns:
            f[c] = np.nan
    return f


def variables_para_pronostico(filas_hist: pd.DataFrame, por_jugar: pd.DataFrame) -> pd.DataFrame:
    """Variables de las filas históricas más dos filas por partido por jugar (objetivos NaN).

    Las históricas se calculan una vez con ``construir_variables``. Cada fecha por jugar se
    calcula aparte, sobre la historia más solo esa fecha: las filas por jugar no entran al
    historial de nadie (ni de otro partido por jugar, ni del mismo día). Agrega la columna
    booleana ``por_jugar``.
    """
    hist = construir_variables(filas_hist)
    hist["por_jugar"] = False
    if len(por_jugar) == 0:
        return hist
    fut = _filas_futuras(por_jugar, filas_hist.columns)
    fut["por_jugar"] = True
    base = filas_hist.assign(por_jugar=False)
    base_fecha = pd.to_datetime(base["fecha"])
    trozos = []
    for d in sorted(fut["fecha"].unique()):
        fd = fut[fut["fecha"] == d]
        con = pd.concat([base[base_fecha <= d], fd[list(base.columns) + ["jornada"]]],
                        ignore_index=True)
        v = construir_variables(con)
        trozos.append(v[v["por_jugar"].astype(bool)])
    out = pd.concat([hist] + trozos, ignore_index=True)
    out["por_jugar"] = out["por_jugar"].astype(bool)
    return out


# ------------------------------------------------------------------ pronóstico


def pronosticar(X_hist: pd.DataFrame, X_futuro: pd.DataFrame, modelos: dict | None = None) -> pd.DataFrame:
    """Probabilidad de cada mercado para cada partido por jugar.

    Por cada objetivo con filas entrenables, entrena ``ModeloPoisson(objetivo, alpha=1.0)`` (o
    ``modelos[objetivo]`` si se pasa) con las filas de ``X_hist`` anteriores al primer partido
    por jugar, estima la dispersión en el entrenamiento y calcula las probabilidades con
    ``modelo.modelos``. Un objetivo sin datos de entrenamiento no genera mercados. Devuelve una
    fila por partido y mercado: ``temporada, fecha, jornada, local, visita, mercado, prob,
    lambda_local, lambda_visita, modelo``. No modifica sus argumentos.
    """
    fut = X_futuro.copy()
    fut["fecha"] = pd.to_datetime(fut["fecha"])
    hist = X_hist[pd.to_datetime(X_hist["fecha"]) < fut["fecha"].min()]
    claves = [c for c in ("temporada", "fecha", "local", "visita") if c in fut.columns]
    jornada = None
    for c in ("jornada", "wk"):
        if c in fut.columns:
            jornada = fut[claves + [c]].drop_duplicates(claves).rename(columns={c: "jornada"})
            break
    trozos = []
    for o in OBJETIVOS:
        if o not in hist.columns:
            continue
        tr = filas_entrenables(hist, o)
        if len(tr) == 0:
            continue
        modelo = (modelos or {}).get(o) or ModeloPoisson(o, alpha=1.0)
        modelo.ajustar(tr, tr[o])
        disp = estimar_dispersion(tr[o].to_numpy(dtype=float),
                                  np.asarray(modelo.predecir(tr), dtype=float))
        f = fut[claves + ["equipo"]].copy()
        f[o] = np.nan
        f[f"lambda_{MODELO}"] = np.maximum(np.asarray(modelo.predecir(fut), dtype=float), 0.0)
        f[f"dispersion_{MODELO}"] = disp
        mercados = probabilidades_mercados(f)
        es_loc = fut["equipo"] == fut["local"]
        lam = f[f"lambda_{MODELO}"]
        ll = f.loc[es_loc.to_numpy(), claves].assign(lambda_local=lam[es_loc.to_numpy()].to_numpy())
        lv = f.loc[~es_loc.to_numpy(), claves].assign(lambda_visita=lam[~es_loc.to_numpy()].to_numpy())
        base = mercados[claves].merge(ll.drop_duplicates(claves), on=claves, how="left") \
            .merge(lv.drop_duplicates(claves), on=claves, how="left")
        for col in [c for c in mercados.columns if c.startswith(f"p_{MODELO}_")]:
            t = base.copy()
            t["mercado"] = col[len(f"p_{MODELO}_"):]
            t["prob"] = mercados[col].to_numpy(dtype=float)
            trozos.append(t)
    if not trozos:
        return pd.DataFrame(columns=COLUMNAS_PRON)
    out = pd.concat(trozos, ignore_index=True)
    out["modelo"] = MODELO
    out = out.merge(jornada, on=claves, how="left") if jornada is not None else out.assign(jornada=np.nan)
    out = out.sort_values(["fecha", "local", "visita"], kind="mergesort").reset_index(drop=True)
    cols = [c for c in COLUMNAS_PRON if c in out.columns]
    return out[cols]


def validar_pronosticos(pron: pd.DataFrame) -> list[str]:
    """Problemas que impiden guardar: lista vacía si todo está bien.

    Rechaza: vacío, columnas faltantes, λ no finitos o negativos, probabilidades NaN o fuera
    de [0, 1], y filas repetidas por (fecha, local, visita, mercado).
    """
    problemas = []
    if len(pron) == 0:
        return ["no hay pronósticos"]
    faltan = [c for c in ("fecha", "local", "visita", "mercado", "prob", "lambda_local",
                          "lambda_visita") if c not in pron.columns]
    if faltan:
        return [f"faltan columnas: {faltan}"]
    for c in ("lambda_local", "lambda_visita"):
        v = pron[c].to_numpy(dtype=float)
        if not np.isfinite(v).all():
            problemas.append(f"{c} no es finito en {int((~np.isfinite(v)).sum())} filas")
        elif (v < 0).any():
            problemas.append(f"{c} negativo")
    p = pron["prob"].to_numpy(dtype=float)
    if np.isnan(p).any():
        problemas.append(f"prob NaN en {int(np.isnan(p).sum())} filas")
    if ((p < 0) | (p > 1)).any():
        problemas.append("prob fuera de [0, 1]")
    if pron.duplicated(["fecha", "local", "visita", "mercado"]).any():
        problemas.append("mercados repetidos para un mismo partido")
    return problemas


def pronostico_con_confianza(pron: pd.DataFrame, validacion: pd.DataFrame) -> pd.DataFrame:
    """Agrega ``veredicto_liga``, ``veredicto_liga_condicion`` y ``confiable`` a cada mercado.

    ``confiable`` es True solo si el modelo mejora de forma significativa a las dos
    referencias. Un mercado sin validación queda no confiable, con veredictos vacíos.
    """
    cols = ["mercado", "veredicto_liga", "veredicto_liga_condicion"]
    val = validacion[cols].drop_duplicates("mercado") if len(validacion) else \
        pd.DataFrame(columns=cols)
    out = pron.merge(val, on="mercado", how="left")
    out["confiable"] = ((out["veredicto_liga"] == CONFIABLE)
                        & (out["veredicto_liga_condicion"] == CONFIABLE)).astype(bool)
    return out


# ------------------------------------------------------------------ CLI


def _filas_bd(pron: pd.DataFrame) -> pd.DataFrame:
    """Frame listo para ``pronosticos_ml`` (fecha en ISO, jornada entera)."""
    d = pron.copy()
    d["fecha"] = pd.to_datetime(d["fecha"]).dt.strftime("%Y-%m-%d")
    d["jornada"] = pd.to_numeric(d["jornada"], errors="coerce").astype("Int64")
    d["version_modelo"] = f"{VERSION}-{MODELO}"
    d["liga"] = "CHI"
    cols = ["version_modelo", "liga", "temporada", "fecha", "jornada", "local", "visita", "mercado",
            "prob", "lambda_local", "lambda_visita", "modelo"]
    return d[[c for c in cols if c in d.columns]]


def _problemas_validacion(val: pd.DataFrame, cal: pd.DataFrame) -> list[str]:
    problemas = []
    if len(val) == 0:
        problemas.append("la validación no produjo mercados")
    elif val["mercado"].isna().any() or val["mercado"].duplicated().any():
        problemas.append("validacion_ml: mercado vacío o repetido")
    if len(cal) == 0:
        problemas.append("la calibración no produjo bins")
    elif not np.isfinite(cal[["p_media", "frecuencia"]].to_numpy(dtype=float)).all():
        problemas.append("calibracion_ml: valores no finitos")
    return problemas


def _tabla_escritura(db_supabase, nombre):
    return db_supabase.cliente_escritura().schema(
        os.environ.get("SUPABASE_SCHEMA", "public")).table(nombre)


def _imprimir(pron: pd.DataFrame, con_conf: pd.DataFrame | None) -> None:
    partidos = pron.drop_duplicates(["fecha", "local", "visita"])
    print(f"partidos por jugar: {len(partidos)}; mercados: {len(pron)}")
    for r in partidos.itertuples():
        print(f"  jornada {r.jornada} · {pd.Timestamp(r.fecha):%Y-%m-%d} · {r.local} - {r.visita} "
              f"(λ goles {r.lambda_local:.2f}/{r.lambda_visita:.2f})")
    if con_conf is not None and con_conf["confiable"].any():
        print("mercados confiables: " + ", ".join(sorted(set(con_conf.loc[con_conf["confiable"],
                                                                         "mercado"]))))


def main(argv: list[str] | None = None) -> int:
    """CLI: ``python -m modelo.pronosticar [--guardar] [--validar]`` (ver el docstring del módulo)."""
    ap = argparse.ArgumentParser(prog="python -m modelo.pronosticar", description=__doc__.split("\n")[0])
    ap.add_argument("--guardar", action="store_true",
                    help="reemplaza pronosticos_ml (y con --validar, validacion_ml y calibracion_ml)")
    ap.add_argument("--validar", action="store_true",
                    help="corre también la validación walk-forward de M3")
    args = ap.parse_args(argv)
    t0 = time.time()
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "supabase"))
    import db_supabase

    from modelo.validacion import (cargar_datos, correr_walk_forward, resumen_mercados,
                                   tabla_calibracion)

    d = cargar_datos(db_supabase)
    filas = filas_equipo_partido(d["partidos"], d["estadisticas"], d["eventos"], d["calendario"],
                                 liga="CHI")
    hoy = hoy_chile()
    por_jugar = partidos_por_jugar(d["calendario"], d["partidos"], liga="CHI", desde=hoy)
    print(f"datos leídos y filtrados en {time.time() - t0:.0f} s; hoy (Chile) = {hoy}")
    if len(por_jugar) == 0:
        print("no hay partidos por jugar en el calendario")
        return 0
    X = variables_para_pronostico(filas, por_jugar)
    X_hist, X_fut = X[~X["por_jugar"]], X[X["por_jugar"]]
    pron = pronosticar(X_hist, X_fut)
    problemas = validar_pronosticos(pron)

    val = cal = None
    if args.validar:
        preds = correr_walk_forward(X_hist.drop(columns=["por_jugar"]), (2025, 2026))
        fechas = pd.concat([p["fecha"] for p in preds.values()])
        periodo = f"{pd.Timestamp(fechas.min()):%Y-%m-%d} a {pd.Timestamp(fechas.max()):%Y-%m-%d}"
        val = resumen_mercados(preds, n_boot=2000, semilla=0, periodo=periodo)
        cal = tabla_calibracion(preds, val)
        problemas += _problemas_validacion(val, cal)
    else:
        try:
            leida = db_supabase.leer("validacion_ml")
            val = leida if len(leida) else None
        except Exception as e:  # solo una tabla inexistente (migración 003 sin aplicar) se tolera
            if not es_tabla_inexistente(e):
                print(f"error al leer validacion_ml: {e}")
                return 1
            val = None

    if problemas:
        print("VALIDACIÓN FALLIDA, no se escribe nada:")
        for p in problemas:
            print(f"  - {p}")
        return 1

    con_conf = pronostico_con_confianza(pron, val) if val is not None else None
    _imprimir(pron, con_conf)
    archivo = filas_archivo(proxima_fecha(pron), X_fut, f"{VERSION}-{MODELO}")
    if not args.guardar:
        print(f"(sin --guardar) se archivarían {len(archivo)} partidos de la próxima fecha")
        print(f"(sin --guardar: no se escribió nada) {time.time() - t0:.0f} s")
        return 0

    if not db_supabase.puede_escribir():
        print("falta SUPABASE_SECRET_KEY en el entorno: no se puede escribir")
        return 1
    # Todo validado: primero se borran los pronósticos por jugar y luego se insertan los nuevos.
    _tabla_escritura(db_supabase, "pronosticos_ml").delete().gte("fecha", hoy.isoformat()).execute()
    n = db_supabase.subir("pronosticos_ml", _filas_bd(pron))
    print(f"pronosticos_ml: {n} filas")
    if args.validar:
        _tabla_escritura(db_supabase, "validacion_ml").delete().neq("mercado", "").execute()
        db_supabase.subir("validacion_ml", val)
        _tabla_escritura(db_supabase, "calibracion_ml").delete().neq("mercado", "").execute()
        db_supabase.subir("calibracion_ml", cal)
        print(f"validacion_ml: {len(val)} filas; calibracion_ml: {len(cal)} filas")
    # El archivo (A1) va al final: un fallo suyo nunca impide que queden los pronósticos vigentes.
    try:
        n_arch, aviso = archivar(db_supabase, archivo)
    except Exception as e:
        print(f"ERROR al archivar los pronósticos (pronosticos_ml ya quedó guardada): {e}")
        return 1
    if aviso:
        print(f"AVISO: {aviso}")
    else:
        print(f"archivo de pronósticos: {n_arch} partidos archivados, "
              f"{len(archivo) - n_arch} sin cambios")
    print(f"listo en {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
