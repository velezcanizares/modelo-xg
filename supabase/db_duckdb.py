"""Base del modelo de goles en DuckDB: un solo archivo local (por ejemplo en un disco externo).

Tiene las mismas funciones que db_supabase.py (leer, subir, reemplazar, actualizar, borrar, insertar, rpc,
configurado, puede_escribir, cliente, cliente_escritura), así que el resto del código no cambia:
db_supabase.py delega aquí cuando se elige DuckDB (ver usar_duckdb()).

Dónde queda el archivo (se usa la primera opción que exista):
  1. variable de entorno GOLES_DB, p. ej.  export GOLES_DB="/Volumes/DatosFutbol/goles.duckdb"
     (también vale GOLES_DB en .streamlit/secrets.toml, o "md:goles" para MotherDuck)
  2. la ruta guardada con  python3 supabase/db_duckdb.py --ruta "/Volumes/DatosFutbol/goles.duckdb"
     (queda en ~/.config/goles/ruta_base.txt)

Comandos:
  python3 supabase/db_duckdb.py                 ruta, si el disco está conectado y filas por tabla
  python3 supabase/db_duckdb.py --ruta RUTA     guarda la ruta (y desde ahí todo usa DuckDB)
  python3 supabase/db_duckdb.py --sql "select liga, count(*) from partidos group by 1"

Si la ruta está en un disco externo (/Volumes/<disco>/...) y el disco no está conectado, falla con un
mensaje claro en vez de crear una base vacía en otro lado.

Requiere:  pip install duckdb pandas
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

CONFIG = Path.home() / ".config" / "goles" / "ruta_base.txt"
ESQUEMA = Path(__file__).with_name("esquema_duckdb.sql")
ESPERA_CANDADO_S = 60          # cuánto se reintenta si otro proceso tiene la base abierta para escribir
ZONA_CHILE = "America/Santiago"
ARCHIVO = "pronosticos_archivo"  # solo agregar: ni update ni delete (en Supabase lo imponen triggers)

_esquema_listo: set[str] = set()


class DiscoNoConectado(RuntimeError):
    pass


# ---------------------------------------------------------------- configuración

def _secreto(nombre: str) -> str | None:
    v = os.environ.get(nombre)
    if v:
        return v
    try:  # dentro de Streamlit
        import streamlit as st
        return st.secrets.get(nombre)
    except Exception:
        return None


def ruta_configurada() -> str | None:
    """GOLES_DB (entorno o secrets) o la ruta guardada con --ruta; None si no hay ninguna."""
    r = _secreto("GOLES_DB")
    if not r and CONFIG.exists():
        r = CONFIG.read_text().strip() or None
    return r


def usar_duckdb() -> bool:
    """GOLES_BACKEND=duckdb|supabase manda; si no está, se usa DuckDB cuando hay una ruta configurada."""
    b = (_secreto("GOLES_BACKEND") or "").strip().lower()
    if b in ("duckdb", "supabase"):
        return b == "duckdb"
    return bool(ruta_configurada())


def _es_motherduck(r: str) -> bool:
    return r.startswith("md:") or r.startswith("motherduck:")


def ruta() -> str:
    r = ruta_configurada()
    if not r:
        raise RuntimeError("No hay base DuckDB configurada: define GOLES_DB o corre "
                           "python3 supabase/db_duckdb.py --ruta /Volumes/<disco>/goles.duckdb")
    return r if _es_motherduck(r) else str(Path(os.path.expanduser(r)))


def revisar_disco(r: str) -> None:
    """Si la ruta está en /Volumes/<disco>, exige que el disco esté montado."""
    if _es_motherduck(r):
        return
    partes = Path(r).parts
    if len(partes) > 2 and partes[0] == "/" and partes[1] == "Volumes":
        disco = Path("/Volumes") / partes[2]
        if not disco.is_dir():
            raise DiscoNoConectado(
                f"El disco «{partes[2]}» no está conectado (no existe {disco}). Conéctalo y espera a que "
                "aparezca en Finder, o cambia la ruta con: python3 supabase/db_duckdb.py --ruta ...")


def configurado() -> bool:
    """True si hay ruta configurada y el disco está conectado (el archivo se crea al primer uso)."""
    try:
        r = ruta()
        revisar_disco(r)
        return _es_motherduck(r) or Path(r).parent.is_dir()
    except Exception:
        return False


def puede_escribir() -> bool:
    return configurado()


# ---------------------------------------------------------------- conexión

@contextmanager
def conexion(escritura: bool = False):
    """Abre la base, la usa y la cierra enseguida, para no dejar el archivo bloqueado.

    DuckDB deja escribir a un solo proceso a la vez: si otro (la app, un script) la tiene abierta,
    se reintenta hasta ESPERA_CANDADO_S segundos.
    """
    import duckdb
    r = ruta()
    revisar_disco(r)
    local = not _es_motherduck(r)
    if local and not escritura and not Path(r).exists():
        escritura = True  # primera vez: se crea el archivo con el esquema
    if local:
        Path(r).parent.mkdir(parents=True, exist_ok=True)
    limite = time.monotonic() + ESPERA_CANDADO_S
    while True:
        try:
            con = duckdb.connect(r, read_only=(local and not escritura))
            break
        except duckdb.IOException as e:
            if "lock" not in str(e).lower() or time.monotonic() > limite:
                raise RuntimeError(f"No pude abrir {r}: otro programa la tiene abierta para escribir ({e}). "
                                   "Cierra ese programa o espera a que termine.") from e
            time.sleep(1)
    try:
        if escritura and r not in _esquema_listo:
            con.execute(ESQUEMA.read_text())
            _esquema_listo.add(r)
        con.execute(f"set TimeZone = 'UTC'")
        yield con
    finally:
        con.close()


def consulta(sql: str, parametros: list | None = None) -> pd.DataFrame:
    """Cualquier SELECT en SQL de DuckDB, devuelto como DataFrame (tipos nativos, sin convertir)."""
    with conexion() as con:
        return con.execute(sql, parametros or []).df()


# ---------------------------------------------------------------- formato igual a Supabase

def _iso(serie: pd.Series) -> pd.Series:
    """Fechas como 'AAAA-MM-DD' y fechas-hora como ISO con zona, igual que la API de Supabase."""
    if isinstance(serie.dtype, pd.DatetimeTZDtype):
        texto = serie.dt.strftime("%Y-%m-%dT%H:%M:%S.%f%z").str.replace(r"(\d\d)(\d\d)$", r"\1:\2", regex=True)
    else:
        sin_hora = serie.dropna()
        if len(sin_hora) and (sin_hora.dt.normalize() == sin_hora).all():
            texto = serie.dt.strftime("%Y-%m-%d")
        else:
            texto = serie.dt.strftime("%Y-%m-%dT%H:%M:%S")
    return texto.astype(object).where(serie.notna(), None)


def _como_supabase(df: pd.DataFrame, tipos: dict[str, str]) -> pd.DataFrame:
    """Deja el DataFrame con los mismos tipos que daba db_supabase.leer (JSON de PostgREST)."""
    for c in df.columns:
        t = tipos.get(c, "")
        s = df[c]
        if t == "DATE" or pd.api.types.is_datetime64_any_dtype(s):
            if t == "DATE":
                s = pd.to_datetime(s)
            df[c] = _iso(s) if t != "DATE" else s.dt.strftime("%Y-%m-%d").astype(object).where(s.notna(), None)
        elif t == "JSON":
            df[c] = s.map(lambda v: json.loads(v) if isinstance(v, str) else v)
        elif pd.api.types.is_bool_dtype(s) or t == "BOOLEAN":
            df[c] = s.astype(object).where(s.notna(), None)
        elif pd.api.types.is_integer_dtype(s):
            df[c] = s.astype("float64") if s.isna().any() else s.astype("int64")
        elif pd.api.types.is_float_dtype(s):
            df[c] = s.astype("float64")
        elif pd.api.types.is_string_dtype(s) or s.dtype == object:
            df[c] = s.astype(object).where(s.notna(), None)
    return df


def _tipos(con, tabla: str) -> dict[str, str]:
    filas = con.execute("select column_name, data_type from information_schema.columns "
                        "where table_name = ? order by ordinal_position", [tabla]).fetchall()
    if not filas:
        raise RuntimeError(f"relation \"{tabla}\" does not exist")
    return {c: t.upper() for c, t in filas}


def _q(nombre: str) -> str:
    return '"' + nombre.replace('"', '""') + '"'


# ---------------------------------------------------------------- consultas con filtros

def _where(filtros: list[tuple[str, str, object]]) -> tuple[str, list]:
    partes, params = [], []
    for col, op, val in filtros:
        if op == "in":
            val = list(val)
            if not val:
                partes.append("false")
                continue
            partes.append(f"{_q(col)} in ({', '.join('?' * len(val))})")
            params += [_valor(v) for v in val]
        elif val is None and op in ("=", "is"):
            partes.append(f"{_q(col)} is null")
        else:
            partes.append(f"{_q(col)} {op} ?")
            params.append(_valor(val))
    return (" where " + " and ".join(partes) if partes else ""), params


def _valor(v):
    if hasattr(v, "item"):  # numpy
        return v.item()
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    return v


def _select(con, tabla, columnas="*", filtros=(), orden=(), desde=None, hasta=None) -> pd.DataFrame:
    tipos = _tipos(con, tabla)
    cols = "*" if columnas.strip() == "*" else ", ".join(_q(c.strip()) for c in columnas.split(","))
    w, params = _where(list(filtros))
    sql = f"select {cols} from {_q(tabla)}{w}"
    if orden:
        sql += " order by " + ", ".join(f"{_q(c)} {'desc' if d else 'asc'}" for c, d in orden)
    if desde is not None:
        sql += f" limit {int(hasta) - int(desde) + 1} offset {int(desde)}"
    return _como_supabase(con.execute(sql, params).df(), tipos)


def leer(tabla: str, orden: str | None = None, columnas: str = "*", **filtros) -> pd.DataFrame:
    """Trae la tabla (filtros: columna=valor; columnas: "a,b,c"), con los tipos que daba Supabase."""
    with conexion() as con:
        return _select(con, tabla, columnas, [(c, "=", v) for c, v in filtros.items()],
                       [(orden, False)] if orden else [])


# ---------------------------------------------------------------- escritura

def _limpiar(df: pd.DataFrame, tipos: dict[str, str]) -> pd.DataFrame:
    """Solo columnas de la tabla; JSON como texto; texto vacío/NaN en columnas no texto como nulo."""
    desconocidas = [c for c in df.columns if c not in tipos]
    if desconocidas:
        raise RuntimeError(f"Could not find the {desconocidas[0]!r} column of the table (DuckDB)")
    df = df.copy()
    for c in df.columns:
        if tipos[c] == "JSON":
            df[c] = df[c].map(lambda v: None if v is None or (isinstance(v, float) and pd.isna(v))
                              else (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)))
        elif tipos[c] != "VARCHAR" and df[c].dtype == object:
            df[c] = df[c].map(lambda v: None if (isinstance(v, str) and v == "") else v)
    return df


def _clave(con, tabla: str) -> list[str]:
    filas = con.execute("select constraint_column_names from duckdb_constraints() "
                        "where table_name = ? and constraint_type in ('PRIMARY KEY', 'UNIQUE')",
                        [tabla]).fetchall()
    return list(filas[0][0]) if filas else []


def _insertar(con, tabla: str, df: pd.DataFrame, conflicto: str | None = None, devolver: bool = False):
    """Inserta df (upsert si hay conflicto). Devuelve el número de filas, o las filas guardadas si devolver."""
    if df is None or len(df) == 0:
        return pd.DataFrame() if devolver else 0
    tipos = _tipos(con, tabla)
    df = _limpiar(df, tipos)
    if "id" in df.columns and "id" in tipos:  # el id lo pone la secuencia (como "generated always")
        df = df.drop(columns=["id"])
    if tabla == ARCHIVO:
        df = _reglas_archivo(df)
    cols = ", ".join(_q(c) for c in df.columns)
    sql = f"insert into {_q(tabla)} ({cols}) select {cols} from _nuevos"
    if conflicto:
        clave = [c.strip() for c in conflicto.split(",")]
        df = df.drop_duplicates(subset=clave, keep="last")
        resto = [c for c in df.columns if c not in clave]
        accion = ("do update set " + ", ".join(f"{_q(c)} = excluded.{_q(c)}" for c in resto)) if resto else "do nothing"
        sql += f" on conflict ({', '.join(_q(c) for c in clave)}) {accion}"
    if devolver:
        sql += " returning *"
    con.register("_nuevos", df)
    try:
        res = con.execute(sql)
        if devolver:
            return _como_supabase(res.df(), tipos)
    finally:
        con.unregister("_nuevos")
    return len(df)


def _reglas_archivo(df: pd.DataFrame) -> pd.DataFrame:
    """Lo que en Supabase hace el trigger antes_insert: la hora la pone la base y no se archivan fechas pasadas."""
    hoy_chile = pd.Timestamp.now(tz=ZONA_CHILE).date()
    pasadas = pd.to_datetime(df["fecha"]).dt.date < hoy_chile
    if pasadas.any():
        raise RuntimeError(f"no se archivan pronósticos de partidos ya pasados "
                           f"(fecha {pd.to_datetime(df.loc[pasadas, 'fecha']).min().date()})")
    df = df.copy()
    df["generado"] = datetime.now(timezone.utc)
    return df


def _sin_archivo(tabla: str):
    if tabla == ARCHIVO:
        raise RuntimeError("el archivo de pronósticos no se modifica")


def _a_df(filas) -> pd.DataFrame:
    if isinstance(filas, pd.DataFrame):
        return filas
    if isinstance(filas, dict):
        filas = [filas]
    return pd.DataFrame(list(filas))


def subir(tabla: str, df: pd.DataFrame, conflicto: str | None = None, lote: int = 500) -> int:
    """Inserta filas; con conflicto ("col1,col2") actualiza las que ya existen (upsert).

    lote se acepta por compatibilidad y no se usa: DuckDB carga todo de una vez.
    """
    with conexion(escritura=True) as con:
        return _insertar(con, tabla, df, conflicto)


def reemplazar(tabla: str, df: pd.DataFrame, **filtros) -> int:
    """Borra las filas que cumplen los filtros (p. ej. liga="CHI", temporada=2026) y pone df, en una transacción."""
    _sin_archivo(tabla)
    with conexion(escritura=True) as con:
        con.execute("begin transaction")
        try:
            w, p = _where([(c, "=", v) for c, v in filtros.items()])
            con.execute(f"delete from {_q(tabla)}{w}", p)
            n = _insertar(con, tabla, df)
            con.execute("commit")
        except Exception:
            con.execute("rollback")
            raise
    return n


def actualizar(tabla: str, valores: dict, **filtros) -> int:
    """Actualiza las filas que cumplen los filtros (columna=valor) y devuelve cuántas cambiaron."""
    return len(cliente_escritura().table(tabla).update(valores)._con_filtros(filtros).execute().data)


def borrar(tabla: str, columna: str, valores: list, lote: int = 200, **filtros) -> None:
    """Borra las filas cuya ``columna`` está en ``valores`` (y que cumplen los filtros columna=valor)."""
    _sin_archivo(tabla)
    valores = list(valores)
    if not valores:
        return
    with conexion(escritura=True) as con:
        w, p = _where([(columna, "in", valores)] + [(c, "=", v) for c, v in filtros.items()])
        con.execute(f"delete from {_q(tabla)}{w}", p)


def insertar(tabla: str, fila: dict) -> dict:
    """Inserta una fila y devuelve la fila guardada (con su id)."""
    return cliente_escritura().table(tabla).insert(fila).execute().data[0]


# ---------------------------------------------------------------- funciones de la base (rpc)

def _reservar_actualizacion(con, p_origen: str, p_espera_min: int, p_en_curso_max: int) -> list[dict]:
    """Misma lógica que la función reservar_actualizacion de la migración 005."""
    def hora_chile(ts) -> str:
        return pd.Timestamp(ts).tz_convert(ZONA_CHILE).strftime("%d-%m-%Y %H:%M")

    ahora = pd.Timestamp.now(tz="UTC")
    con.execute("begin transaction")
    try:
        con.execute("update actualizaciones set estado = 'error', fin = now(), detalle = 'sin cerrar' "
                    "where estado = 'en_curso' and inicio <= now() - to_minutes(?::bigint)", [int(p_en_curso_max)])
        fila = con.execute("select inicio from actualizaciones where estado = 'en_curso' "
                           "order by inicio desc limit 1").fetchone()
        if fila:
            con.execute("commit")
            return [{"id": None, "motivo": f"Ya hay una actualización en curso. Empezó el "
                                           f"{hora_chile(fila[0])} (hora de Chile)."}]
        if (p_origen or "") != "rutina":
            fila = con.execute("select inicio from actualizaciones where estado = 'ok' "
                               "order by inicio desc limit 1").fetchone()
            if fila:
                inicio = pd.Timestamp(fila[0])
                if ahora - inicio < pd.Timedelta(minutes=int(p_espera_min)):
                    minutos = int((ahora - inicio).total_seconds() // 60)
                    con.execute("commit")
                    return [{"id": None, "motivo": f"La última actualización fue hace {minutos} min; espera "
                                                   f"{p_espera_min} min entre corridas. Empezó el "
                                                   f"{hora_chile(inicio)} (hora de Chile)."}]
        nuevo = con.execute("insert into actualizaciones (origen, estado) values (?, 'en_curso') returning id",
                            [p_origen or "manual"]).fetchone()[0]
        con.execute("commit")
        return [{"id": int(nuevo), "motivo": None}]
    except Exception:
        con.execute("rollback")
        raise


FUNCIONES = {"reservar_actualizacion": _reservar_actualizacion}


def rpc(nombre: str, params: dict | None = None):
    """Llama a una función de la base (solo las de FUNCIONES, escritas en Python) y devuelve sus filas."""
    if nombre not in FUNCIONES:
        raise RuntimeError(f"PGRST202: la función {nombre} no existe en la base DuckDB")
    with conexion(escritura=True) as con:
        return FUNCIONES[nombre](con, **(params or {}))


# ---------------------------------------------------------------- cliente al estilo supabase-py
# Algunas partes del código usan el cliente directo (cliente().schema(...).table(...).select(...)...).
# Esto imita lo que usan: select/insert/upsert/update/delete con eq, neq, gt, gte, lt, lte, in_, order,
# range, limit y execute(), que devuelve un objeto con .data (lista de dicts).

class _Respuesta:
    def __init__(self, data):
        self.data = data


class _Consulta:
    def __init__(self, tabla: str):
        self.tabla = tabla
        self.accion = "select"
        self.columnas = "*"
        self.filtros: list[tuple[str, str, object]] = []
        self.orden: list[tuple[str, bool]] = []
        self.desde = self.hasta = None
        self.filas = None
        self.valores = None
        self.conflicto = None

    # acciones
    def select(self, columnas: str = "*", **_):
        self.accion, self.columnas = "select", columnas
        return self

    def insert(self, filas, **_):
        self.accion, self.filas = "insert", filas
        return self

    def upsert(self, filas, on_conflict: str | None = None, **_):
        self.accion, self.filas, self.conflicto = "upsert", filas, on_conflict
        return self

    def update(self, valores: dict, **_):
        self.accion, self.valores = "update", valores
        return self

    def delete(self, **_):
        self.accion = "delete"
        return self

    # filtros
    def _f(self, col, op, val):
        self.filtros.append((col, op, val))
        return self

    def eq(self, c, v): return self._f(c, "=", v)
    def neq(self, c, v): return self._f(c, "<>", v)
    def gt(self, c, v): return self._f(c, ">", v)
    def gte(self, c, v): return self._f(c, ">=", v)
    def lt(self, c, v): return self._f(c, "<", v)
    def lte(self, c, v): return self._f(c, "<=", v)
    def in_(self, c, v): return self._f(c, "in", v)

    def _con_filtros(self, filtros: dict):
        for c, v in filtros.items():
            self.eq(c, v)
        return self

    def order(self, columna: str, desc: bool = False, **_):
        self.orden.append((columna, desc))
        return self

    def range(self, desde: int, hasta: int):
        self.desde, self.hasta = desde, hasta
        return self

    def limit(self, n: int, **_):
        self.desde, self.hasta = 0, n - 1
        return self

    def execute(self) -> _Respuesta:
        escritura = self.accion != "select"
        with conexion(escritura=escritura) as con:
            if self.accion == "select":
                d = _select(con, self.tabla, self.columnas, self.filtros, self.orden, self.desde, self.hasta)
                return _Respuesta(_registros(d))
            if self.accion in ("insert", "upsert"):
                df = _a_df(self.filas)
                if df.empty:
                    return _Respuesta([])
                clave = None
                if self.accion == "upsert":
                    clave = self.conflicto or ",".join(_clave(con, self.tabla))
                # devuelve lo guardado (con id), como PostgREST
                return _Respuesta(_registros(_insertar(con, self.tabla, df, clave, devolver=True)))
            _sin_archivo(self.tabla)
            w, p = _where(self.filtros)
            if self.accion == "delete":
                filas = _registros(_select(con, self.tabla, "*", self.filtros))
                con.execute(f"delete from {_q(self.tabla)}{w}", p)
                return _Respuesta(filas)
            if self.accion == "update":
                tipos = _tipos(con, self.tabla)
                vals = _limpiar(pd.DataFrame([self.valores]), tipos).iloc[0].to_dict()
                sets = ", ".join(f"{_q(c)} = ?" for c in vals)
                con.execute(f"update {_q(self.tabla)} set {sets}{w}", [_valor(v) for v in vals.values()] + p)
                filas = _registros(_select(con, self.tabla, "*", self.filtros))
                # las filas que ya no cumplen el filtro (p. ej. se cambió la columna filtrada) no se cuentan aquí
                return _Respuesta(filas)
        raise RuntimeError(f"acción no soportada: {self.accion}")


def _registros(df: pd.DataFrame) -> list[dict]:
    return [{k: (None if (isinstance(v, float) and pd.isna(v)) else v) for k, v in r.items()}
            for r in df.to_dict("records")]


class _Esquema:
    def table(self, nombre: str) -> _Consulta:
        return _Consulta(nombre)

    from_ = table

    def rpc(self, nombre: str, params: dict | None = None):
        class _R:
            def execute(_s):
                return _Respuesta(rpc(nombre, params))
        return _R()


class _Cliente(_Esquema):
    def schema(self, _nombre: str = "public") -> _Esquema:
        return _Esquema()


def cliente() -> _Cliente:
    return _Cliente()


def cliente_escritura() -> _Cliente:
    return _Cliente()


# ---------------------------------------------------------------- línea de comandos

def resumen() -> int:
    r = ruta_configurada()
    if not r:
        print("No hay base DuckDB configurada. Guarda la ruta con:\n"
              "  python3 supabase/db_duckdb.py --ruta /Volumes/<disco>/goles.duckdb")
        return 1
    origen = "GOLES_DB" if _secreto("GOLES_DB") else f"configuración ({CONFIG})"
    print(f"Base: {ruta()}  (definida por {origen})")
    print(f"Se usa DuckDB: {'sí' if usar_duckdb() else 'no (GOLES_BACKEND=supabase)'}")
    try:
        revisar_disco(ruta())
    except DiscoNoConectado as e:
        print(e)
        return 1
    if not _es_motherduck(ruta()):
        p = Path(ruta())
        print(f"Tamaño: {p.stat().st_size / 1e6:.1f} MB" if p.exists() else "El archivo se crea al primer uso.")
    with conexion() as con:
        tablas = [t for (t,) in con.execute("select table_name from information_schema.tables "
                                            "where table_schema = 'main' order by 1").fetchall()]
        for t in tablas:
            print(f"  {t:30s} {con.execute(f'select count(*) from {_q(t)}').fetchone()[0]:>12,} filas")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Configura y revisa la base DuckDB del modelo de goles")
    ap.add_argument("--ruta", help="guarda la ruta del archivo (p. ej. /Volumes/DatosFutbol/goles.duckdb)")
    ap.add_argument("--sql", help="ejecuta una consulta y muestra el resultado")
    a = ap.parse_args(argv)
    if a.ruta:
        nueva = a.ruta if _es_motherduck(a.ruta) else str(Path(os.path.expanduser(a.ruta)))
        if not _es_motherduck(nueva) and not nueva.endswith(".duckdb"):
            nueva = str(Path(nueva) / "goles.duckdb")
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(nueva + "\n")
        print(f"Ruta guardada en {CONFIG}: {nueva}")
        if os.environ.get("GOLES_DB"):
            print("Ojo: la variable GOLES_DB está definida y tiene prioridad sobre esta ruta.")
    if a.sql:
        with pd.option_context("display.max_rows", 200, "display.width", 200):
            print(consulta(a.sql).to_string())
        return 0
    return resumen()


if __name__ == "__main__":
    sys.exit(main())
