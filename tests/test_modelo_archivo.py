"""Pruebas del archivo de pronósticos (A1, ``modelo/archivo.py`` y su uso en ``main``).

Sin red ni Supabase: la base es un módulo falso en ``sys.modules``.
"""
from __future__ import annotations

import datetime as dt
import json
import types

import numpy as np
import pandas as pd
import pytest

from modelo import archivo as ar
from modelo import pronosticar as pr
from test_modelo_pronosticar import _ejecutar, _fake_db, _tablas_cli

V = "v1-poisson"
MERCADOS = ["goles_mas_1.5", "goles_mas_2.5", "ambos_marcan"]


def _pron(partidos, jornadas=True):
    """pron sintético: partidos = [(fecha, local, visita, jornada)] × 3 mercados."""
    filas = []
    for i, (f, l, v, j) in enumerate(partidos):
        for k, m in enumerate(MERCADOS):
            filas.append({"temporada": 2026, "fecha": pd.Timestamp(f), "jornada": j if jornadas else np.nan,
                          "local": l, "visita": v, "mercado": m, "prob": 0.3 + 0.1 * k + 0.01 * i,
                          "lambda_local": 1.4 + i / 10, "lambda_visita": 1.1, "modelo": "poisson"})
    return pd.DataFrame(filas)


def _x_fut(partidos):
    filas = []
    for i, (f, l, v, _) in enumerate(partidos):
        for es_local, eq in ((1, l), (0, v)):
            filas.append({"temporada": 2026, "fecha": pd.Timestamp(f), "local": l, "visita": v,
                          "equipo": eq, "rival": v if es_local else l, "arbitro": None,
                          "es_local": es_local, "neutral": 0, "goles": np.nan, "tarjetas": np.nan,
                          "gf_ewm": 1.23456789 + es_local + i, "gc_ewm": np.nan,
                          "sin_historial": 0, "por_jugar": True, "jornada": 20})
    return pd.DataFrame(filas)


P = [("2026-12-05", "A", "B", 20), ("2026-12-06", "C", "D", 20), ("2026-12-06", "E", "F", 20),
     ("2026-12-12", "A", "C", 21)]


# ------------------------------------------------------------------ próxima fecha


def test_proxima_fecha_con_jornada():
    out = ar.proxima_fecha(_pron(P))
    assert set(out["local"]) == {"A", "C", "E"}
    assert set(out["jornada"]) == {20}


def test_proxima_fecha_sin_jornada_usa_ventana_de_6_dias():
    p = P + [("2026-12-11", "G", "H", 21)]  # 6 días después del primero: entra
    p += [("2026-12-12", "I", "J", 21)]     # 7 días: no entra
    out = ar.proxima_fecha(_pron(p, jornadas=False))
    assert set(out["local"]) == {"A", "C", "E", "G"}


def test_proxima_fecha_no_mezcla_temporadas_ni_modifica_la_entrada():
    pron = _pron(P)
    pron.loc[pron["local"] == "C", "temporada"] = 2025
    antes = pron.copy(deep=True)
    out = ar.proxima_fecha(pron)
    assert set(out["local"]) == {"A", "E"}
    pd.testing.assert_frame_equal(pron, antes)


def test_proxima_fecha_vacia():
    assert len(ar.proxima_fecha(_pron([]))) == 0


# ------------------------------------------------------------------ filas y huella


def test_una_fila_por_partido_con_variables_una_sola_vez():
    sel = ar.proxima_fecha(_pron(P))
    filas = ar.filas_archivo(sel, _x_fut(P), V)
    assert len(filas) == 3
    r = filas.iloc[0]
    assert set(r["mercados"]) == set(MERCADOS)
    assert set(r["mercados"]["goles_mas_1.5"]) == {"prob", "lambda_local", "lambda_visita", "modelo"}
    # variables: por equipo, una vez por partido, solo columnas del modelo y NaN -> None
    assert set(r["variables"]) == {"local", "visita"}
    assert set(r["variables"]["local"]) == {"gf_ewm", "gc_ewm", "neutral", "sin_historial"}
    assert r["variables"]["local"]["gc_ewm"] is None
    assert r["variables"]["local"]["gf_ewm"] == 2.2346
    for m in r["mercados"].values():
        assert "variables" not in m
    assert r["fecha"] == "2026-12-05" and r["jornada"] == 20 and len(r["huella"]) == 64
    json.dumps(filas.to_dict("records"), allow_nan=False)  # serializable sin NaN


def test_huella_estable_y_sin_orden():
    sel = ar.proxima_fecha(_pron(P))
    X = _x_fut(P)
    a = ar.filas_archivo(sel, X, V)
    barajado = sel.sample(frac=1, random_state=1).reset_index(drop=True)
    b = ar.filas_archivo(barajado, X.sample(frac=1, random_state=2)[list(reversed(X.columns))], V)
    assert dict(zip(a["local"], a["huella"])) == dict(zip(b["local"], b["huella"]))


def test_huella_ignora_ruido_menor_a_1e4_y_cambia_con_una_prob():
    sel = ar.proxima_fecha(_pron(P))
    X = _x_fut(P)
    base = ar.filas_archivo(sel, X, V).set_index("local")["huella"]
    ruido = sel.copy()
    ruido["prob"] = ruido["prob"] + 1e-9
    assert ar.filas_archivo(ruido, X, V).set_index("local")["huella"].equals(base)
    cambio = sel.copy()
    cambio.loc[(cambio["local"] == "A") & (cambio["mercado"] == "ambos_marcan"), "prob"] += 0.01
    nueva = ar.filas_archivo(cambio, X, V).set_index("local")["huella"]
    assert nueva["A"] != base["A"] and nueva["C"] == base["C"] and nueva["E"] == base["E"]
    # la versión del modelo también cuenta
    assert ar.filas_archivo(sel, X, "v2-poisson").iloc[0]["huella"] != base.iloc[0]


# ------------------------------------------------------------------ clasificación de errores


class _ErrAPI(Exception):
    def __init__(self, msg, code):
        super().__init__(msg)
        self.code = code


@pytest.mark.parametrize("exc,esperado", [
    (_ErrAPI("Could not find the table 'public.pronosticos_archivo' in the schema cache", "PGRST205"), True),
    (_ErrAPI("x", "42P01"), True),
    (Exception({"code": "PGRST205", "message": "tabla"}), True),
    (Exception('relation "pronosticos_archivo" does not exist'), True),
    (_ErrAPI("Could not find the 'huella' column of 'x' in the schema cache", "PGRST204"), False),
    (_ErrAPI('column "huella" of relation "x" does not exist', "42703"), False),
    (_ErrAPI("permission denied for table x", "42501"), False),
    (_ErrAPI("violates check constraint", "23514"), False),
    (Exception("boom"), False),
])
def test_es_tabla_inexistente(exc, esperado):
    assert ar.es_tabla_inexistente(exc) is esperado


# ------------------------------------------------------------------ archivar


class _Consulta:
    def __init__(self, cli, nombre):
        self.cli, self.nombre, self.op = cli, nombre, None

    def __getattr__(self, m):
        def f(*a, **k):
            self.cli.log.append((m, self.nombre, a, k))
            if m in ("select", "insert"):
                self.op = m
                self.filas = a[0] if m == "insert" else None
            return self
        return f

    def execute(self):
        if self.op in self.cli.errores:
            raise self.cli.errores[self.op]
        if self.op == "select":
            return types.SimpleNamespace(data=list(self.cli.existentes))
        return types.SimpleNamespace(data=list(self.filas or []))


class _Cli:
    def __init__(self, existentes=(), errores=None):
        self.log, self.existentes, self.errores = [], existentes, errores or {}

    def schema(self, *_):
        return self

    def table(self, nombre):
        return _Consulta(self, nombre)

    def upserts(self):
        return [e for e in self.log if e[0] == "insert"]


def _db(cli):
    return types.SimpleNamespace(cliente=lambda: cli, cliente_escritura=lambda: cli)


def _filas():
    return ar.filas_archivo(ar.proxima_fecha(_pron(P)), _x_fut(P), V)


def test_archivar_inserta_todo_con_insert_simple():
    cli = _Cli()
    n, aviso = ar.archivar(_db(cli), _filas())
    assert (n, aviso) == (3, None)
    (_, tabla, args, kw), = cli.upserts()
    assert tabla == "pronosticos_archivo" and len(args[0]) == 3
    assert kw == {}


def test_archivar_salta_los_sin_cambios():
    filas = _filas()
    existentes = [{"liga": "CHI", "fecha": r.fecha, "local": r.local, "visita": r.visita,
                   "huella": r.huella, "generado": "2026-12-01T11:00:00+00:00"}
                  for r in filas.iloc[:2].itertuples()]
    cli = _Cli(existentes=existentes)
    n, aviso = ar.archivar(_db(cli), filas)
    assert n == 1 and aviso is None
    assert [r["local"] for r in cli.upserts()[0][2][0]] == [filas.iloc[2]["local"]]
    # todo igual: no se escribe
    cli2 = _Cli(existentes=[{"liga": "CHI", "fecha": r.fecha, "local": r.local, "visita": r.visita,
                             "huella": r.huella, "generado": "x"} for r in filas.itertuples()])
    assert ar.archivar(_db(cli2), filas) == (0, None) and cli2.upserts() == []


def test_archivar_compara_con_la_ultima_foto_no_con_una_vieja():
    filas = _filas()
    r = filas.iloc[0]
    existentes = [{"liga": "CHI", "fecha": r.fecha, "local": r.local, "visita": r.visita,
                   "huella": r.huella, "generado": "2026-12-01"},
                  {"liga": "CHI", "fecha": r.fecha, "local": r.local, "visita": r.visita,
                   "huella": "f" * 64, "generado": "2026-12-02"}]  # la última es otra
    cli = _Cli(existentes=existentes)
    ar.archivar(_db(cli), filas.iloc[:1])
    assert len(cli.upserts()) == 1


def test_archivar_a_b_a_archiva_tres_fotos_y_la_ultima_es_a():
    sel = ar.proxima_fecha(_pron(P))
    X = _x_fut(P)
    b = sel.copy()
    b.loc[b["mercado"] == "ambos_marcan", "prob"] += 0.05
    fotos = [ar.filas_archivo(x, X, V).iloc[:1] for x in (sel, b, sel)]
    assert fotos[0].iloc[0]["huella"] == fotos[2].iloc[0]["huella"] != fotos[1].iloc[0]["huella"]
    guardadas = []
    for i, f in enumerate(fotos):
        cli = _Cli(existentes=[dict(r, generado=f"2026-12-0{j + 1}") for j, r in enumerate(guardadas)])
        n, _ = ar.archivar(_db(cli), f)
        assert n == 1
        guardadas += [dict(liga=r["liga"], fecha=r["fecha"], local=r["local"], visita=r["visita"],
                           huella=r["huella"]) for r in cli.upserts()[0][2][0]]
    assert len(guardadas) == 3 and guardadas[-1]["huella"] == fotos[0].iloc[0]["huella"]


def test_archivar_tabla_inexistente_es_aviso(capsys):
    for op in ("select", "insert"):
        cli = _Cli(errores={op: _ErrAPI("no existe", "PGRST205")})
        n, aviso = ar.archivar(_db(cli), _filas())
        assert n == 0 and "migración 006" in aviso and "no se archivó" in aviso


def test_archivar_otro_error_se_propaga():
    cli = _Cli(errores={"insert": _ErrAPI("column missing", "PGRST204")})
    with pytest.raises(_ErrAPI):
        ar.archivar(_db(cli), _filas())


# ------------------------------------------------------------------ main


class _ClienteArchivo:
    """Cliente falso: registra todo; la tabla del archivo puede fallar."""

    def __init__(self, reg, errores):
        self.reg, self.errores = reg, errores

    def schema(self, *_):
        return self

    def table(self, nombre):
        if nombre == "pronosticos_archivo":
            c = _Consulta(types.SimpleNamespace(log=self.reg.log, existentes=[], errores=self.errores), nombre)
            return c
        return pr_consulta(self.reg, nombre)


def pr_consulta(reg, nombre):
    from test_modelo_pronosticar import _Consulta as C
    return C(reg, nombre)


def _main_con(monkeypatch, errores=None):
    tablas, _ = _tablas_cli()
    reg = _fake_db(monkeypatch, tablas)
    import sys
    mod = sys.modules["db_supabase"]
    cli = _ClienteArchivo(reg, errores or {})
    mod.cliente = lambda: cli
    mod.cliente_escritura = lambda: cli
    return reg, mod


def _ops_archivo(reg):
    return [e for e in reg.log if e[1] == "pronosticos_archivo"]


def test_main_guardar_archiva_la_proxima_fecha_despues_de_pronosticos_ml(monkeypatch, capsys):
    reg, _ = _main_con(monkeypatch)
    assert _ejecutar(pr, ["--guardar"]) == 0
    ups = [e for e in reg.log if e[0] == "insert" and e[1] == "pronosticos_archivo"]
    assert len(ups) == 1 and len(ups[0][2][0]) == 1  # solo el partido de la próxima jornada (40)
    i_ml = max(i for i, e in enumerate(reg.log) if e[0] == "subir" and e[1] == "pronosticos_ml")
    assert reg.log.index(ups[0]) > i_ml
    assert "archivados" in capsys.readouterr().out


def test_main_sin_guardar_no_archiva_y_lo_dice(monkeypatch, capsys):
    reg, _ = _main_con(monkeypatch)
    assert _ejecutar(pr, []) == 0
    assert _ops_archivo(reg) == [] and reg.escrituras() == []
    assert "se archivarían 1 partidos" in capsys.readouterr().out


def test_main_tabla_inexistente_se_tolera_con_aviso(monkeypatch, capsys):
    reg, _ = _main_con(monkeypatch, {"select": _ErrAPI("no está", "PGRST205")})
    assert _ejecutar(pr, ["--guardar"]) == 0
    assert "falta aplicar la migración 006" in capsys.readouterr().out


def test_main_columna_faltante_devuelve_1(monkeypatch, capsys):
    reg, _ = _main_con(monkeypatch, {"insert": _ErrAPI("Could not find the 'huella' column", "PGRST204")})
    assert _ejecutar(pr, ["--guardar"]) == 1
    out = capsys.readouterr().out
    assert "PGRST204" in out or "huella" in out
    assert any(e[0] == "subir" and e[1] == "pronosticos_ml" for e in reg.log)  # lo vigente sí quedó


def test_main_no_archiva_si_falla_pronosticos_ml(monkeypatch):
    reg, mod = _main_con(monkeypatch)

    def subir_roto(tabla, *a, **k):
        raise RuntimeError("falló la escritura")
    mod.subir = subir_roto
    with pytest.raises(RuntimeError):
        pr.main(["--guardar"])
    assert _ops_archivo(reg) == []


def test_main_validacion_ml_con_error_distinto_a_tabla_inexistente_devuelve_1(monkeypatch, capsys):
    reg, mod = _main_con(monkeypatch)
    leer_ok = mod.leer

    def leer(tabla, *a, **k):
        if tabla == "validacion_ml":
            raise _ErrAPI("permission denied", "42501")
        return leer_ok(tabla, *a, **k)
    mod.leer = leer
    assert _ejecutar(pr, ["--guardar"]) == 1
    assert reg.escrituras() == []


def test_main_validacion_ml_inexistente_se_tolera(monkeypatch):
    reg, mod = _main_con(monkeypatch)
    leer_ok = mod.leer

    def leer(tabla, *a, **k):
        if tabla == "validacion_ml":
            raise _ErrAPI("no existe", "PGRST205")
        return leer_ok(tabla, *a, **k)
    mod.leer = leer
    assert _ejecutar(pr, []) == 0
