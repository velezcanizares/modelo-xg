"""Archivo de pronósticos (A1): qué dijo el modelo antes de cada partido de la próxima fecha.

``pronosticos_ml`` se borra y se reescribe cada día, así que no queda registro público de lo que
el modelo decía antes del partido. Este módulo arma y guarda un archivo de solo-agregar
(``pronosticos_archivo``, migración 006) para poder mostrar «dijimos X, pasó Y».

Reglas para que quepa en el plan gratuito de Supabase (500 MB):

- Solo se archiva la próxima fecha (la jornada del primer partido por jugar), no toda la
  temporada.
- Una fila por partido, no por mercado: los 24 mercados van en un ``jsonb`` y las variables de
  entrada del modelo (por equipo) se guardan una sola vez por partido.
- Si nada cambió desde la última foto del partido (misma huella), no se vuelve a guardar.

Tamaño estimado por corrida: ~8 partidos × ~5 KB (24 mercados ≈ 2,5 KB; ~45 variables por equipo
≈ 2,5 KB) ≈ 40 KB si todo cambió. Aun cambiando todos los días de una temporada (~250 corridas)
serían ~10 MB, frente a ~10 MB por día del diseño de «todos los partidos × 24 filas».

Errores: solo una tabla inexistente (migración 006 sin aplicar) se tolera, con aviso. Cualquier
otro error (columna faltante, permisos, restricciones) se propaga para que la corrida salga con
código 1 y el flujo de GitHub quede en rojo.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re

import numpy as np
import pandas as pd

from modelo.variables import IDENTIFICADORES, OBJETIVOS

TABLA = "pronosticos_archivo"
CONFLICTO = "liga,fecha,local,visita,huella"
DECIMALES = 4
DIAS_SIN_JORNADA = 6
# Columnas de X_fut que no son variables del modelo (identificadores, objetivos, marcas).
_NO_VARIABLES = set(IDENTIFICADORES) | set(OBJETIVOS) | {"por_jugar", "jornada", "wk", "es_local"}
AVISO_SIN_TABLA = f"falta aplicar la migración 006 (tabla {TABLA}); no se archivó"


# ------------------------------------------------------------------ próxima fecha


def proxima_fecha(pron: pd.DataFrame) -> pd.DataFrame:
    """Filas de ``pron`` de los partidos de la próxima fecha.

    Es la jornada del partido más temprano (misma temporada). Si esa jornada falta (NaN), son los
    partidos con fecha <= la más temprana + 6 días. No modifica ``pron``.
    """
    if len(pron) == 0:
        return pron.copy()
    f = pd.to_datetime(pron["fecha"])
    primero = f.idxmin()
    fecha0 = f[primero]
    base = pron
    if "temporada" in pron.columns and pd.notna(pron.loc[primero, "temporada"]):
        base = pron[pron["temporada"] == pron.loc[primero, "temporada"]]
    jornada = pd.to_numeric(pron["jornada"], errors="coerce") if "jornada" in pron.columns \
        else pd.Series(np.nan, index=pron.index)
    if pd.notna(jornada[primero]):
        sel = base.index[(jornada[base.index] == jornada[primero]).to_numpy()]
    else:
        sel = base.index[(f[base.index] <= fecha0 + pd.Timedelta(days=DIAS_SIN_JORNADA)).to_numpy()]
    return pron.loc[sel].copy()


# ------------------------------------------------------------------ huella y filas


def _num(v, decimales: int = DECIMALES):
    """Valor JSON: NaN/inf -> None, flotante redondeado, entero tal cual, -0.0 -> 0.0."""
    if v is None or v is pd.NA or v is pd.NaT:
        return None
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    v = float(v)
    if not math.isfinite(v):
        return None
    return round(v, decimales) + 0.0


def huella(version_modelo: str, mercados: dict, variables: dict | None) -> str:
    """sha256 (hex) del JSON canónico de versión + mercados + variables, flotantes a 4 decimales.

    Determinista: no depende del orden de filas, columnas ni claves. El ruido mucho menor que
    1e-4 no la cambia (salvo que justo cruce un borde de redondeo).
    """
    def limpio(o):
        if isinstance(o, dict):
            return {str(k): limpio(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [limpio(v) for v in o]
        if isinstance(o, str):
            return o
        return _num(o)

    canon = json.dumps({"version_modelo": version_modelo, "mercados": limpio(mercados),
                        "variables": limpio(variables)},
                       sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def _variables_partido(X_fut: pd.DataFrame, fecha, local, visita) -> dict | None:
    cols = [c for c in X_fut.columns if c not in _NO_VARIABLES
            and (pd.api.types.is_numeric_dtype(X_fut[c]) or pd.api.types.is_bool_dtype(X_fut[c]))]
    f = pd.to_datetime(X_fut["fecha"])
    sub = X_fut[(f == fecha) & (X_fut["local"] == local) & (X_fut["visita"] == visita)]
    if len(sub) == 0:
        return None
    out = {}
    for lado, equipo in (("local", local), ("visita", visita)):
        fila = sub[sub["equipo"] == equipo]
        if len(fila):
            r = fila.iloc[0]
            out[lado] = {c: _num(r[c]) for c in sorted(cols)}
    return out or None


def filas_archivo(pron: pd.DataFrame, X_fut: pd.DataFrame, version_modelo: str,
                  liga: str = "CHI") -> pd.DataFrame:
    """Una fila por partido de ``pron`` lista para ``pronosticos_archivo``.

    Columnas: ``version_modelo, liga, temporada, fecha (ISO), jornada, local, visita, mercados,
    variables, huella``. ``mercados`` es {mercado: {prob, lambda_local, lambda_visita, modelo}};
    ``variables`` es {"local": {...}, "visita": {...}} con las variables del modelo de ``X_fut``,
    una sola vez por partido. No modifica sus argumentos.
    """
    cols = ["version_modelo", "liga", "temporada", "fecha", "jornada", "local", "visita",
            "mercados", "variables", "huella"]
    if len(pron) == 0:
        return pd.DataFrame(columns=cols)
    p = pron.copy()
    p["fecha"] = pd.to_datetime(p["fecha"])
    filas = []
    for (fecha, local, visita), g in p.groupby(["fecha", "local", "visita"], sort=True):
        mercados = {}
        for r in g.sort_values("mercado").itertuples(index=False):
            mercados[r.mercado] = {"prob": _num(r.prob), "lambda_local": _num(r.lambda_local),
                                   "lambda_visita": _num(r.lambda_visita), "modelo": r.modelo}
        variables = _variables_partido(X_fut, fecha, local, visita)
        jor = pd.to_numeric(g["jornada"], errors="coerce").iloc[0] if "jornada" in g.columns else np.nan
        temp = pd.to_numeric(g["temporada"], errors="coerce").iloc[0] if "temporada" in g.columns else np.nan
        filas.append({
            "version_modelo": version_modelo, "liga": liga,
            "temporada": None if pd.isna(temp) else int(temp), "fecha": f"{fecha:%Y-%m-%d}",
            "jornada": None if pd.isna(jor) else int(jor), "local": local, "visita": visita,
            "mercados": mercados, "variables": variables,
            "huella": huella(version_modelo, mercados, variables)})
    return pd.DataFrame(filas, columns=cols)


# ------------------------------------------------------------------ base de datos


def es_tabla_inexistente(exc: BaseException) -> bool:
    """True solo si el error es una tabla que no existe (PGRST205 o 42P01 «relation ... does not exist»).

    Una columna faltante (PGRST204, 42703), permisos o restricciones NO cuentan.
    """
    codigos = {getattr(exc, "code", None)}
    for a in getattr(exc, "args", ()):
        if isinstance(a, dict):
            codigos.add(a.get("code"))
    if codigos & {"PGRST205", "42P01"}:
        return True
    if any(c for c in codigos):  # con código conocido, solo cuentan los dos de arriba
        return False
    texto = str(exc)
    if re.search(r"PGRST205|42P01", texto):
        return True
    # «relation "x" does not exist», pero no «column "c" of relation "x" does not exist»
    return bool(re.search(r"(?<!of )relation\s+\"?[\w.]+\"?\s+does not exist", texto, re.I))


def _esquema() -> str:
    return os.environ.get("SUPABASE_SCHEMA", "public")


def _ultimas_huellas(db_supabase, filas: pd.DataFrame) -> dict:
    """Última huella archivada por (liga, fecha, local, visita) entre las fechas de ``filas``."""
    res = (db_supabase.cliente().schema(_esquema()).table(TABLA)
           .select("liga,fecha,local,visita,huella,generado")
           .gte("fecha", filas["fecha"].min()).lte("fecha", filas["fecha"].max())
           .order("generado", desc=False).execute())
    ultimas = {}
    for r in res.data or []:  # orden ascendente: la última fila pisa a las anteriores
        ultimas[(r["liga"], str(r["fecha"])[:10], r["local"], r["visita"])] = r["huella"]
    return ultimas


def archivar(db_supabase, filas: pd.DataFrame) -> tuple[int, str | None]:
    """Guarda las fotos nuevas y devuelve ``(n_insertados, aviso)``.

    Salta los partidos cuya última huella archivada es igual a la actual. Inserta el resto con
    ``upsert(..., on_conflict=liga,fecha,local,visita,huella, ignore_duplicates=True)``, es decir
    ``ON CONFLICT DO NOTHING``: ``service_role`` solo tiene INSERT (no UPDATE), y un upsert normal
    haría UPDATE en el conflicto y fallaría. Así, repetir una foto ya guardada (p. ej. si el modelo
    vuelve a un estado anterior) tampoco falla. Si la tabla no existe devuelve ``(0, aviso)``; todo
    otro error se propaga.
    """
    if len(filas) == 0:
        return 0, None
    try:
        ultimas = _ultimas_huellas(db_supabase, filas)
        nuevas = [r for r in filas.to_dict("records")
                  if ultimas.get((r["liga"], r["fecha"], r["local"], r["visita"])) != r["huella"]]
        if not nuevas:
            return 0, None
        res = (db_supabase.cliente_escritura().schema(_esquema()).table(TABLA)
               .upsert(nuevas, on_conflict=CONFLICTO, ignore_duplicates=True).execute())
        return len(res.data or []), None
    except Exception as e:
        if es_tabla_inexistente(e):
            return 0, AVISO_SIN_TABLA
        raise
