"""Pruebas RED de ``modelo/pronosticar.py`` (M5, spec S16; también S3, S5, S13, S14).

El módulo todavía no existe: estas pruebas fallan hasta que el implementador lo escriba.
Las convenciones que asumen (S16 no fija todos los nombres; si el implementador cambia
alguna, debe avisar al orquestador):

- ``partidos_por_jugar(calendario, partidos, liga="CHI", desde=None)`` -> DataFrame con
  ``fecha``, ``local``, ``visita`` y la jornada en ``jornada`` o ``wk`` (se acepta cualquiera).
  ``calendario`` trae ``temporada, wk, fecha, local, visita, marcador, arbitro, liga``;
  ``partidos`` trae ``temporada, fecha, local, visita, goles_local, goles_visita, fin_partido,
  neutral, liga``.
- ``variables_para_pronostico(filas_hist, por_jugar)``: ``filas_hist`` es la salida de
  ``filas_equipo_partido`` y ``por_jugar`` la de ``partidos_por_jugar``. Devuelve las filas
  históricas más dos filas por partido por jugar (objetivos NaN), con ``construir_variables``.
- ``pronosticar(X_hist, X_futuro, modelos=None)`` -> DataFrame largo con ``fecha, jornada``
  (o ``wk``), ``local, visita, mercado, prob, lambda_local, lambda_visita, modelo``. Usa
  ``ModeloPoisson`` importado por nombre en ``modelo.pronosticar`` (``from modelo.modelos
  import ModeloPoisson``), que las pruebas sustituyen por un espía.
- ``pronostico_con_confianza(pron, validacion)``: ``validacion`` trae una fila por mercado con
  ``mercado``, ``veredicto_liga`` y ``veredicto_liga_condicion`` (texto de
  ``modelo.validacion.veredicto``). Devuelve ``pron`` con ``confiable`` (bool),
  ``veredicto_liga`` y ``veredicto_liga_condicion``.
- CLI ``main(argv) -> int | None`` (``python -m modelo.pronosticar``). Lee con
  ``db_supabase.leer``; escribe solo con ``--guardar`` y usa la API de ``db_supabase``
  (``subir``, ``reemplazar``, ``borrar``) o ``cliente_escritura().table(t)...``. Las pruebas
  registran cada operación de escritura (``insert``, ``upsert``, ``update``, ``delete``,
  ``subir``, ``reemplazar``, ``borrar``, ``actualizar``, ``insertar``) y los filtros.

Sin red ni Supabase: ``db_supabase`` es un módulo falso en ``sys.modules``.
"""
from __future__ import annotations

import datetime as dt
import importlib
import sys
import types

import numpy as np
import pandas as pd
import pytest

from modelo.modelos import (
    ModeloPoisson,
    estimar_dispersion,
    filas_entrenables,
    prob_ambos_marcan,
    prob_mas_de,
    prob_total_mas_de,
)
from modelo.variables import BASE, construir_variables, filas_equipo_partido

MERCADOS = [
    "goles_mas_1.5", "goles_mas_2.5", "goles_mas_3.5", "ambos_marcan",
    "goles_local_mas_0.5", "goles_local_mas_1.5", "goles_visita_mas_0.5", "goles_visita_mas_1.5",
    "tarjetas_mas_3.5", "tarjetas_mas_4.5", "tarjetas_mas_5.5",
    "tarjetas_local_mas_1.5", "tarjetas_local_mas_2.5", "tarjetas_visita_mas_1.5", "tarjetas_visita_mas_2.5",
    "corners_mas_8.5", "corners_mas_9.5", "corners_mas_10.5",
    "corners_local_mas_3.5", "corners_local_mas_4.5", "corners_local_mas_5.5",
    "corners_visita_mas_3.5", "corners_visita_mas_4.5", "corners_visita_mas_5.5",
]
CONTEXTO = ["dias_descanso", "n_previos_temporada", "liga_goles_pp", "liga_tarjetas_pp",
            "liga_corners_pp", "arbitro_tarjetas", "sin_historial"]
CLAVE = ["fecha", "local", "visita", "equipo"]
FUTURO_1 = pd.Timestamp("2025-10-04")
FUTURO_2 = pd.Timestamp("2025-10-11")


@pytest.fixture
def pr():
    """El módulo bajo prueba; si no existe, cada prueba falla con ImportError (RED)."""
    return importlib.import_module("modelo.pronosticar")


# ------------------------------------------------------------------ datos sintéticos


def _datos_historicos(semanas: int = 40, seed: int = 0):
    """Partidos de la liga CHI (un partido por semana), con estadísticas y eventos."""
    rng = np.random.default_rng(seed)
    pares = [("A", "B"), ("C", "D"), ("A", "C"), ("B", "D"), ("A", "D"), ("B", "C")]
    partidos, est, ev = [], [], []
    for s in range(semanas):
        x, y = pares[s % 6]
        if (s // 6) % 2:
            x, y = y, x
        fecha = pd.Timestamp("2025-01-04") + pd.Timedelta(weeks=s)
        gl, gv = int(rng.poisson(1.4)), int(rng.poisson(1.1))
        partidos.append({"temporada": 2025, "fecha": fecha, "local": x, "visita": y,
                         "goles_local": gl, "goles_visita": gv, "fin_partido": "FT",
                         "neutral": 0, "liga": "CHI"})
        for eq, n_tarj, corn in ((x, int(rng.poisson(2)), rng.poisson(5)),
                                 (y, int(rng.poisson(2)), rng.poisson(4))):
            est.append({"temporada": 2025, "local": x, "visita": y, "equipo": eq,
                        "corners": float(corn), "tiros_al_arco": float(rng.poisson(4)),
                        "faltas": float(rng.poisson(12)), "liga": "CHI"})
            for _ in range(n_tarj):
                ev.append({"temporada": 2025, "local": x, "visita": y, "equipo": eq,
                           "tipo": "amarilla", "minuto": 30, "liga": "CHI"})
    return (pd.DataFrame(partidos), pd.DataFrame(est),
            pd.DataFrame(ev, columns=["temporada", "local", "visita", "equipo", "tipo", "minuto", "liga"]))


def _por_jugar(fechas_equipos, liga="CHI", temporada=2025):
    """Filas de calendario sin marcador: [(fecha, local, visita, wk), ...]."""
    filas = []
    for fecha, local, visita, wk in fechas_equipos:
        filas.append({"temporada": temporada, "wk": wk, "fecha": pd.Timestamp(fecha),
                      "local": local, "visita": visita, "marcador": None, "arbitro": None,
                      "liga": liga})
    return pd.DataFrame(filas)


FUTUROS = [(FUTURO_1, "A", "B", "40"), (FUTURO_2, "C", "A", "41")]


def _escenario():
    """Historia, filas históricas, variables y dos partidos por jugar."""
    partidos, est, ev = _datos_historicos()
    filas = filas_equipo_partido(partidos, est, ev, liga="CHI")
    hist = construir_variables(filas)
    por_jugar = _por_jugar(FUTUROS)
    return partidos, est, ev, filas, hist, por_jugar


def _filas_de(X: pd.DataFrame, fechas_equipos) -> pd.DataFrame:
    """Subconjunto de X con los partidos (fecha, local, visita) dados."""
    claves = {(pd.Timestamp(f), l, v) for f, l, v, _ in fechas_equipos}
    k = list(zip(pd.to_datetime(X["fecha"]), X["local"], X["visita"]))
    return X[[c in claves for c in k]].copy()


def _sin_filas_de(X: pd.DataFrame, fechas_equipos) -> pd.DataFrame:
    claves = {(pd.Timestamp(f), l, v) for f, l, v, _ in fechas_equipos}
    k = list(zip(pd.to_datetime(X["fecha"]), X["local"], X["visita"]))
    return X[[c not in claves for c in k]].copy()


def _iguales_por_clave(a: pd.DataFrame, b: pd.DataFrame, cols: list[str]) -> None:
    """Las filas de a y b (por CLAVE) tienen las mismas columnas numéricas (NaN = NaN)."""
    a = a.assign(fecha=pd.to_datetime(a["fecha"])).set_index(CLAVE).sort_index()
    b = b.assign(fecha=pd.to_datetime(b["fecha"])).set_index(CLAVE).sort_index()
    assert list(a.index) == list(b.index), "distintas filas (fecha, local, visita, equipo)"
    for c in cols:
        np.testing.assert_allclose(a[c].to_numpy(dtype=float), b[c].to_numpy(dtype=float),
                                   rtol=1e-12, atol=1e-12, equal_nan=True, err_msg=c)


# ------------------------------------------------------------------ partidos_por_jugar


def _cal(rows):
    return pd.DataFrame(rows)


def _fila_cal(fecha, local, visita, marcador=None, liga="CHI", wk="20", temporada=2025):
    return {"temporada": temporada, "wk": wk, "fecha": pd.Timestamp(fecha), "local": local,
            "visita": visita, "marcador": marcador, "arbitro": "R1", "liga": liga}


def test_partidos_por_jugar_filtra_liga_marcador_jugados_y_fecha(pr):
    cal = _cal([
        _fila_cal("2025-10-04", "A", "B"),                       # por jugar: entra
        _fila_cal("2025-10-05", "C", "D", marcador="2-1"),        # con marcador: sale
        _fila_cal("2025-10-06", "A", "C", liga="ARG"),           # otra liga: sale
        _fila_cal("2025-09-01", "B", "C"),                       # antes de desde: sale
        _fila_cal("2025-10-07", "B", "D"),                       # en partidos: sale
        _fila_cal("2025-10-08", "A", "D"),                       # igual a desde: entra
    ])
    par = pd.DataFrame([{"temporada": 2025, "fecha": pd.Timestamp("2025-10-07"), "local": "B",
                         "visita": "D", "goles_local": 1, "goles_visita": 0, "fin_partido": "FT",
                         "neutral": 0, "liga": "CHI"}])
    out = pr.partidos_por_jugar(cal, par, liga="CHI", desde=dt.date(2025, 10, 4))
    pares = set(zip(pd.to_datetime(out["fecha"]).dt.strftime("%Y-%m-%d"), out["local"], out["visita"]))
    assert pares == {("2025-10-04", "A", "B"), ("2025-10-08", "A", "D")}
    assert len(out) == 2


def test_partidos_por_jugar_sin_desde_usa_hoy_y_no_muestra_el_pasado(pr):
    cal = _cal([_fila_cal("2020-01-01", "A", "B"), _fila_cal("2099-01-01", "C", "D")])
    par = pd.DataFrame(columns=["temporada", "fecha", "local", "visita", "goles_local",
                                "goles_visita", "fin_partido", "neutral", "liga"])
    out = pr.partidos_por_jugar(cal, par)
    assert list(zip(out["local"], out["visita"])) == [("C", "D")]


def test_partidos_por_jugar_conserva_la_jornada(pr):
    cal = _cal([_fila_cal("2025-10-04", "A", "B", wk="27")])
    par = pd.DataFrame(columns=["temporada", "fecha", "local", "visita", "goles_local",
                                "goles_visita", "fin_partido", "neutral", "liga"])
    out = pr.partidos_por_jugar(cal, par, liga="CHI", desde=dt.date(2025, 1, 1))
    col = "jornada" if "jornada" in out.columns else "wk"
    assert col in out.columns, "falta la jornada (wk) en la salida"
    assert list(out[col].astype(str)) == ["27"]


# ------------------------------------------------------------------ variables_para_pronostico


def test_futuros_reciben_variables_y_objetivos_nan(pr):
    _, _, _, filas, hist, por_jugar = _escenario()
    X = pr.variables_para_pronostico(filas, por_jugar)
    fut = _filas_de(X, FUTUROS)
    assert len(fut) == 4, "dos partidos por jugar = cuatro filas equipo-partido"
    for c in BASE:
        assert c in X.columns
    for obj in ("goles", "tarjetas", "corners"):
        assert fut[obj].isna().all(), f"{obj} debe ser NaN en los partidos por jugar"
    # Algún partido futuro tiene variables calculadas (no todas vacías).
    assert fut["gf_ewm"].notna().any()


def test_filas_futuras_no_afectan_al_historial(pr):
    _, _, _, filas, hist, por_jugar = _escenario()
    X = pr.variables_para_pronostico(filas, por_jugar)
    sin_futuros = _sin_filas_de(X, FUTUROS)
    _iguales_por_clave(sin_futuros, hist, BASE + CONTEXTO)


def test_un_futuro_no_cambia_a_otro_futuro(pr):
    """Agregar o quitar un segundo partido por jugar no cambia las variables del primero."""
    _, _, _, filas, _, _ = _escenario()
    solo_uno = _por_jugar([FUTUROS[0]])
    # El segundo futuro comparte equipo con el primero y cae antes en la temporada que el
    # primero: si los futuros se vieran entre sí, cambiaría el primero.
    previo = [(pd.Timestamp("2025-10-01"), "A", "C", "39"), FUTUROS[0]]
    dos = _por_jugar(previo)
    uno = pr.variables_para_pronostico(filas, solo_uno)
    par = pr.variables_para_pronostico(filas, dos)
    _iguales_por_clave(_filas_de(uno, [FUTUROS[0]]), _filas_de(par, [FUTUROS[0]]), BASE + CONTEXTO)


def test_futuros_del_mismo_dia_no_se_ven_entre_si(pr):
    _, _, _, filas, _, _ = _escenario()
    mismo_dia = [(FUTURO_1, "A", "B", "40"), (FUTURO_1, "A", "C", "40")]
    solo = pr.variables_para_pronostico(filas, _por_jugar([mismo_dia[0]]))
    ambos = pr.variables_para_pronostico(filas, _por_jugar(mismo_dia))
    _iguales_por_clave(_filas_de(solo, [mismo_dia[0]]), _filas_de(ambos, [mismo_dia[0]]),
                       BASE + CONTEXTO)


def test_features_de_un_futuro_igual_a_las_de_un_partido_jugado_ese_dia(pr):
    """Un partido por jugar recibe lo que recibiría si ya se hubiera jugado ese día."""
    partidos, est, ev, filas, _, _ = _escenario()
    fecha, local, visita, _ = FUTUROS[0]
    jugado = pd.DataFrame([{"temporada": 2025, "fecha": fecha, "local": local, "visita": visita,
                            "goles_local": 3, "goles_visita": 0, "fin_partido": "FT",
                            "neutral": 0, "liga": "CHI"}])
    # mismas estadísticas y eventos que la historia, para que las variables de tarjetas/córners sean comparables
    con_jugado = filas_equipo_partido(pd.concat([partidos, jugado], ignore_index=True), est, ev, liga="CHI")
    X_jugado = construir_variables(con_jugado)
    X_fut = pr.variables_para_pronostico(filas, _por_jugar([FUTUROS[0]]))
    fut = _filas_de(X_fut, [FUTUROS[0]])
    played = _filas_de(X_jugado, [FUTUROS[0]])
    _iguales_por_clave(fut, played, BASE + CONTEXTO)


# ------------------------------------------------------------------ pronosticar


def _X_y_futuro(pr):
    partidos, est, ev, filas, hist, por_jugar = _escenario()
    X = pr.variables_para_pronostico(filas, por_jugar)
    return hist, _filas_de(X, FUTUROS)


def _dispersion_esperada(hist, obj):
    tr = filas_entrenables(hist, obj)
    m = ModeloPoisson(obj, alpha=1.0).ajustar(tr, tr[obj])
    return estimar_dispersion(tr[obj].to_numpy(dtype=float), m.predecir(tr))


def _col(df, *nombres):
    for n in nombres:
        if n in df.columns:
            return n
    raise AssertionError(f"falta columna {nombres}")


def test_una_fila_por_partido_y_mercado_con_24_mercados(pr):
    hist, fut = _X_y_futuro(pr)
    out = pr.pronosticar(hist, fut)
    assert len(out) == 2 * 24
    for c in ["fecha", "local", "visita", "mercado", "prob", "lambda_local", "lambda_visita", "modelo"]:
        assert c in out.columns, c
    col_j = _col(out, "jornada", "wk")
    assert set(out[col_j].astype(str)) == {"40", "41"}
    assert out.groupby(["fecha", "local", "visita"])["mercado"].nunique().eq(24).all()
    assert set(out["mercado"]) == set(MERCADOS)
    assert not out.duplicated(["fecha", "local", "visita", "mercado"]).any()


def test_solo_objetivos_con_datos_de_entrenamiento(pr):
    hist, fut = _X_y_futuro(pr)
    hist = hist.copy()
    hist["tarjetas"] = np.nan                       # sin tarjetas en la historia
    fut = fut.copy()
    out = pr.pronosticar(hist, fut)
    assert not any(m.startswith("tarjetas") for m in out["mercado"])
    assert any(m.startswith("goles") for m in out["mercado"])
    assert any(m.startswith("corners") for m in out["mercado"])


def test_probabilidades_son_las_funciones_de_m2_sobre_los_lambdas(pr):
    hist, fut = _X_y_futuro(pr)
    out = pr.pronosticar(hist, fut)
    disp = {o: _dispersion_esperada(hist, o) for o in ("goles", "tarjetas", "corners")}
    for _, r in out.iterrows():
        obj = "goles" if r["mercado"] == "ambos_marcan" else r["mercado"].split("_")[0]
        d = disp[obj]
        ll, lv = float(r["lambda_local"]), float(r["lambda_visita"])
        m = r["mercado"]
        if m == "ambos_marcan":
            esperado = prob_ambos_marcan(ll, lv, d)
        elif "_local_mas_" in m:
            esperado = prob_mas_de(ll, float(m.split("_mas_")[1]), d)
        elif "_visita_mas_" in m:
            esperado = prob_mas_de(lv, float(m.split("_mas_")[1]), d)
        else:
            esperado = prob_total_mas_de(ll, lv, float(m.split("_mas_")[1]), d)
        assert r["prob"] == pytest.approx(float(esperado), abs=1e-9), m
        assert 0.0 <= r["prob"] <= 1.0


def test_lambdas_no_negativos_y_finitos(pr):
    hist, fut = _X_y_futuro(pr)
    out = pr.pronosticar(hist, fut)
    for c in ("lambda_local", "lambda_visita"):
        v = out[c].to_numpy(dtype=float)
        assert np.isfinite(v).all()
        assert (v >= 0).all()


def test_pronosticar_es_determinista(pr):
    hist, fut = _X_y_futuro(pr)
    a = pr.pronosticar(hist, fut)
    b = pr.pronosticar(hist, fut)
    pd.testing.assert_frame_equal(a.reset_index(drop=True), b.reset_index(drop=True))


class _Espia:
    """Sustituye a ModeloPoisson y registra lo que recibe en ``ajustar``."""
    llamadas: list = []
    creados: list = []

    def __init__(self, *args, **kwargs):
        self.args, self.kwargs = args, kwargs
        _Espia.creados.append((args, kwargs))

    def ajustar(self, X, y=None):
        _Espia.llamadas.append((X.copy(), np.asarray(pd.Series(y), dtype=float).copy()))
        return self

    def predecir(self, X):
        return np.ones(len(X))


def test_entrena_solo_con_objetivo_no_nan_y_nunca_con_futuros(pr, monkeypatch):
    hist, fut = _X_y_futuro(pr)
    _Espia.llamadas = []
    monkeypatch.setattr(pr, "ModeloPoisson", _Espia)
    pr.pronosticar(hist, fut)
    assert _Espia.llamadas, "no se entrenó ningún modelo"
    primer_futuro = min(pd.to_datetime(fut["fecha"]))
    for X, y in _Espia.llamadas:
        assert len(y) > 0
        assert not np.isnan(y).any(), "se entrenó con objetivo NaN"
        fechas = pd.to_datetime(X["fecha"])
        assert (fechas < primer_futuro).all(), "entrenó con partidos por jugar"


def test_modelo_de_produccion_es_poisson_alpha_uno(pr, monkeypatch):
    """S16: por cada objetivo, ModeloPoisson(alpha=1.0)."""
    hist, fut = _X_y_futuro(pr)
    _Espia.llamadas, _Espia.creados = [], []
    monkeypatch.setattr(pr, "ModeloPoisson", _Espia)
    pr.pronosticar(hist, fut)
    objetivos = set()
    for args, kwargs in _Espia.creados:
        todo = {**kwargs}
        if args:
            objetivos.add(args[0])
        assert todo.get("alpha", args[1] if len(args) > 1 else None) == 1.0
    assert objetivos == {"goles", "tarjetas", "corners"}


def test_pronosticar_no_modifica_sus_entradas(pr):
    hist, fut = _X_y_futuro(pr)
    h0, f0 = hist.copy(deep=True), fut.copy(deep=True)
    pr.pronosticar(hist, fut)
    pd.testing.assert_frame_equal(hist, h0)
    pd.testing.assert_frame_equal(fut, f0)


# ------------------------------------------------------------------ pronostico_con_confianza


def _pron(mercados):
    filas = []
    for m in mercados:
        filas.append({"fecha": pd.Timestamp("2025-10-04"), "jornada": "40", "local": "A",
                      "visita": "B", "mercado": m, "prob": 0.5, "lambda_local": 1.2,
                      "lambda_visita": 1.0, "modelo": "poisson"})
    return pd.DataFrame(filas)


def test_confiable_solo_si_mejora_a_liga_y_a_liga_condicion(pr):
    pron = _pron(["goles_mas_2.5", "corners_mas_9.5", "tarjetas_mas_4.5", "ambos_marcan"])
    val = pd.DataFrame([
        {"mercado": "goles_mas_2.5", "veredicto_liga": "mejora significativa",
         "veredicto_liga_condicion": "mejora significativa"},
        {"mercado": "corners_mas_9.5", "veredicto_liga": "mejora significativa",
         "veredicto_liga_condicion": "sin diferencia significativa"},
        {"mercado": "tarjetas_mas_4.5", "veredicto_liga": "sin diferencia significativa",
         "veredicto_liga_condicion": "sin diferencia significativa"},
        {"mercado": "ambos_marcan", "veredicto_liga": "sin mejora (gana la referencia)",
         "veredicto_liga_condicion": "mejora significativa"},
    ])
    out = pr.pronostico_con_confianza(pron, val).set_index("mercado")
    assert out.loc["goles_mas_2.5", "confiable"] == True  # noqa: E712
    assert out.loc["corners_mas_9.5", "confiable"] == False  # noqa: E712
    assert out.loc["tarjetas_mas_4.5", "confiable"] == False  # noqa: E712
    assert out.loc["ambos_marcan", "confiable"] == False  # noqa: E712
    assert out.loc["corners_mas_9.5", "veredicto_liga_condicion"] == "sin diferencia significativa"
    assert out.loc["ambos_marcan", "veredicto_liga"] == "sin mejora (gana la referencia)"


def test_mercado_sin_validacion_queda_no_confiable_con_veredicto_nan(pr):
    pron = _pron(["goles_mas_2.5", "corners_mas_9.5"])
    val = pd.DataFrame([{"mercado": "goles_mas_2.5", "veredicto_liga": "mejora significativa",
                         "veredicto_liga_condicion": "mejora significativa"}])
    out = pr.pronostico_con_confianza(pron, val).set_index("mercado")
    assert len(out) == 2, "el cruce no debe duplicar ni perder filas"
    assert out.loc["corners_mas_9.5", "confiable"] == False  # noqa: E712
    assert pd.isna(out.loc["corners_mas_9.5", "veredicto_liga"])
    assert pd.isna(out.loc["corners_mas_9.5", "veredicto_liga_condicion"])


def test_pronostico_con_confianza_no_modifica_pron(pr):
    pron = _pron(["goles_mas_2.5"])
    p0 = pron.copy(deep=True)
    val = pd.DataFrame([{"mercado": "goles_mas_2.5", "veredicto_liga": "mejora significativa",
                         "veredicto_liga_condicion": "mejora significativa"}])
    pr.pronostico_con_confianza(pron, val)
    pd.testing.assert_frame_equal(pron, p0)


# ------------------------------------------------------------------ CLI (--guardar)


class _Registro:
    """Registra cada llamada a la base falsa; las escrituras quedan marcadas."""

    ESCRITURAS = {"insert", "upsert", "update", "delete", "subir", "reemplazar", "borrar",
                  "actualizar", "insertar"}

    def __init__(self):
        self.log: list[tuple] = []

    def escrituras(self):
        return [e for e in self.log if e[0] in self.ESCRITURAS]


class _Consulta:
    """Imita el encadenado de supabase-py: table(...).delete().gte(...).execute()."""

    def __init__(self, reg, tabla):
        self._reg, self._tabla = reg, tabla

    def __getattr__(self, nombre):
        def metodo(*args, **kwargs):
            self._reg.log.append((nombre, self._tabla, args, kwargs))
            if nombre == "execute":
                return types.SimpleNamespace(data=[])
            return self
        return metodo


class _Cliente:
    def __init__(self, reg):
        self._reg = reg

    def schema(self, *_a, **_k):
        return self

    def table(self, nombre):
        return _Consulta(self._reg, nombre)


def _fake_db(monkeypatch, tablas: dict[str, pd.DataFrame]):
    reg = _Registro()
    mod = types.ModuleType("db_supabase")

    def leer(tabla, orden=None, columnas="*", **filtros):
        reg.log.append(("leer", tabla, (), filtros))
        return tablas.get(tabla, pd.DataFrame()).copy()

    def registrar(nombre):
        def f(*args, **kwargs):
            reg.log.append((nombre, args[0] if args else None, args[1:], kwargs))
        return f

    mod.leer = leer
    mod.subir = registrar("subir")
    mod.reemplazar = registrar("reemplazar")
    mod.borrar = registrar("borrar")
    mod.actualizar = registrar("actualizar")
    mod.insertar = registrar("insertar")
    mod.cliente = lambda: _Cliente(reg)
    mod.cliente_escritura = lambda: _Cliente(reg)
    mod.puede_escribir = lambda: True
    monkeypatch.setitem(sys.modules, "db_supabase", mod)
    return reg


def _tablas_cli():
    """Historia de 2025 más dos partidos por jugar en el calendario (fechas futuras)."""
    partidos, est, ev = _datos_historicos()
    hoy = dt.date.today()
    futuros = [(pd.Timestamp(hoy + dt.timedelta(days=3)), "A", "B", "40"),
               (pd.Timestamp(hoy + dt.timedelta(days=4)), "C", "A", "41")]
    cal = pd.concat([
        pd.DataFrame([{"temporada": 2025, "wk": str(i), "fecha": f, "local": l, "visita": v,
                       "marcador": "1-0", "arbitro": None, "liga": "CHI"}
                      for i, (f, l, v) in enumerate(zip(partidos["fecha"], partidos["local"],
                                                        partidos["visita"]), start=1)]),
        _por_jugar([(f, l, v, w) for f, l, v, w in futuros]),
    ], ignore_index=True)
    return {"partidos": partidos, "estadisticas_equipo_partido": est, "eventos_partido": ev,
            "fbref_calendario": cal, "pronosticos_backtest": pd.DataFrame(),
            "pronosticos_ml": pd.DataFrame(), "validacion_ml": pd.DataFrame()}, len(futuros)


def _ejecutar(pr, argv):
    try:
        rc = pr.main(argv)
    except SystemExit as e:
        rc = e.code
    return 0 if rc is None else rc


def test_sin_guardar_no_escribe_nada(pr, monkeypatch):
    tablas, _ = _tablas_cli()
    reg = _fake_db(monkeypatch, tablas)
    rc = _ejecutar(pr, [])
    assert rc == 0
    assert reg.escrituras() == []


def test_cli_lee_las_tablas_del_modelo(pr, monkeypatch):
    tablas, _ = _tablas_cli()
    reg = _fake_db(monkeypatch, tablas)
    _ejecutar(pr, [])
    leidas = {e[1] for e in reg.log if e[0] == "leer"}
    assert {"partidos", "fbref_calendario"} <= leidas


def test_guardar_valida_borra_futuros_y_luego_inserta(pr, monkeypatch):
    tablas, n_futuros = _tablas_cli()
    reg = _fake_db(monkeypatch, tablas)
    rc = _ejecutar(pr, ["--guardar"])
    assert rc == 0
    escr = reg.escrituras()
    assert escr, "con --guardar debe haber escrituras"

    hoy = dt.date.today()
    # Borrado de pronosticos_ml con fecha >= hoy (en Chile; se admite un día de diferencia).
    idx_borrado = [i for i, e in enumerate(reg.log)
                   if e[0] in ("delete", "borrar") and e[1] == "pronosticos_ml"]
    assert idx_borrado, "no se borró pronosticos_ml antes de insertar"
    filtros_fecha = [e for e in reg.log[idx_borrado[0]:]
                     if e[0] in ("gte", "eq", "in_", "filter") and e[1] == "pronosticos_ml"
                     and e[2] and e[2][0] == "fecha"]
    assert any(e[0] == "gte" and str(e[2][1])[:10] in
               {(hoy + dt.timedelta(days=d)).isoformat() for d in (-1, 0, 1)}
               for e in filtros_fecha), f"el borrado no filtra fecha >= hoy: {filtros_fecha}"

    # Inserción después del borrado, con 24 mercados por partido futuro.
    idx_insert = [i for i, e in enumerate(reg.log)
                  if e[0] in ("insert", "upsert", "subir", "insertar") and e[1] == "pronosticos_ml"]
    assert idx_insert and min(idx_insert) > idx_borrado[0]
    # insert/upsert/insertar: args[0] son las filas; subir: args[0] (tras la tabla) es el DataFrame.
    datos = reg.log[idx_insert[0]][2][0]
    assert len(datos) == 24 * n_futuros


def test_guardar_con_validacion_fallida_sale_con_1_y_no_escribe(pr, monkeypatch):
    class _Roto(ModeloPoisson):
        """Modelo defectuoso: λ no finito, que la validación debe rechazar."""

        def predecir(self, X):
            return np.full(len(X), np.nan)

    tablas, _ = _tablas_cli()
    reg = _fake_db(monkeypatch, tablas)
    monkeypatch.setattr(pr, "ModeloPoisson", _Roto)
    rc = _ejecutar(pr, ["--guardar"])
    assert rc == 1
    assert reg.escrituras() == [], "con la validación fallida no debe escribir nada"
