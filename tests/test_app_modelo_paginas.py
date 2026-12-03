"""RED de las páginas del modelo (M6, spec S17): ``app/pagina_pronosticos.py`` y
``app/pagina_confiabilidad.py``, con AppTest.

Sin red ni Supabase: ``db_supabase`` es un módulo falso en ``sys.modules`` que sirve
``pronosticos_ml``, ``validacion_ml`` y ``calibracion_ml`` con filas sintéticas del esquema de
``supabase/migraciones/004_modelo_ml.sql``. Las pruebas de la liga usan ``st.session_state["liga"]``
(el selector de ``app/app.py``; ``datos.liga_actual()`` lo lee).

Los textos son los de S17; el disclaimer es literal.
"""
import sys
import types
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parent.parent
PAG_PRON = str(RAIZ / "app" / "pagina_pronosticos.py")
PAG_CONF = str(RAIZ / "app" / "pagina_confiabilidad.py")
for ruta in (RAIZ / "app", RAIZ):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))

DISCLAIMER = ("Probabilidades estimadas por un modelo estadístico; no son una garantía. "
              "Solo los mercados marcados como «mejor que el promedio» superaron a las referencias en pruebas con partidos pasados.")
AVISO_LIGA = "El modelo por ahora solo cubre la Primera División de Chile"
SIN_PRON = "Todavía no hay pronósticos cargados"
ERROR_SUPABASE = "No se pudieron leer los datos de Supabase"
SLUGS = [
    "goles_mas_1.5", "goles_mas_2.5", "goles_mas_3.5", "ambos_marcan",
    "goles_local_mas_0.5", "goles_local_mas_1.5", "goles_visita_mas_0.5", "goles_visita_mas_1.5",
    "tarjetas_mas_3.5", "tarjetas_mas_4.5", "tarjetas_mas_5.5",
    "tarjetas_local_mas_1.5", "tarjetas_local_mas_2.5", "tarjetas_visita_mas_1.5", "tarjetas_visita_mas_2.5",
    "corners_mas_8.5", "corners_mas_9.5", "corners_mas_10.5",
    "corners_local_mas_3.5", "corners_local_mas_4.5", "corners_local_mas_5.5",
    "corners_visita_mas_3.5", "corners_visita_mas_4.5", "corners_visita_mas_5.5",
]
CONFIABLES = {"goles_mas_2.5", "ambos_marcan", "tarjetas_mas_4.5"}
ETIQ_2_5 = "Más de 2,5 goles"
LAMBDAS = {"goles": (1.8, 1.1), "tarjetas": (2.4, 2.9), "corners": (4.7, 4.2)}
# Fechas en 2030: futuras para cualquier día en que se corran las pruebas.
PARTIDOS = [
    ("2030-03-14", 2, "Universidad de Chile", "Colo-Colo"),
    ("2030-03-21", 3, "Audax Italiano", "Ñublense"),
]
ETIQ_PARTIDO_1 = "14-03 · Universidad de Chile vs Colo-Colo"


# ---------------------------------------------------------------- datos sintéticos

def _pronosticos():
    filas = []
    for fecha, jornada, local, visita in PARTIDOS:
        for slug in SLUGS:
            obj = "goles" if slug == "ambos_marcan" else slug.split("_")[0]
            ll, lv = LAMBDAS[obj]
            filas.append({"generado": "2030-03-10T12:00:00+00:00", "version_modelo": "v1",
                          "liga": "CHI", "temporada": 2030, "fecha": fecha, "jornada": jornada,
                          "local": local, "visita": visita, "mercado": slug,
                          "prob": 0.5 if slug != "goles_mas_3.5" else 0.2,
                          "lambda_local": ll, "lambda_visita": lv, "modelo": "poisson"})
    return pd.DataFrame(filas)


def _validacion():
    filas = []
    for slug in SLUGS:
        if slug in CONFIABLES:
            liga = condicion = "mejora significativa"
        elif slug == "goles_mas_1.5":
            liga, condicion = "mejora significativa", "sin diferencia significativa"
        elif slug == "goles_mas_3.5":
            liga, condicion = "peor", "peor"
        else:
            liga, condicion = "sin diferencia significativa", "sin diferencia significativa"
        filas.append({"generado": "2030-03-10T12:00:00+00:00", "mercado": slug,
                      "objetivo": slug.split("_")[0], "n": 812, "modelo_elegido": "liga",
                      "ll_liga": 0.66, "ll_liga_condicion": 0.65, "ll_poisson": 0.64, "ll_gbm": 0.645,
                      "delta_liga": 0.02, "ci_bajo_liga": 0.01, "ci_alto_liga": 0.03,
                      "veredicto_liga": liga, "delta_liga_condicion": 0.01,
                      "ci_bajo_liga_condicion": 0.002, "ci_alto_liga_condicion": 0.02,
                      "veredicto_liga_condicion": condicion, "periodo": "2025-2026"})
    return pd.DataFrame(filas)


def _calibracion():
    filas = []
    for slug in SLUGS:
        for modelo in ("poisson", "liga"):
            for b in range(1, 11):
                p = b / 11
                filas.append({"generado": "2030-03-10T12:00:00+00:00", "mercado": slug,
                              "modelo": modelo, "bin": b, "p_media": p,
                              "frecuencia": min(1.0, max(0.0, p + (0.03 if modelo == "poisson" else -0.05))),
                              "n": 80})
    return pd.DataFrame(filas)


@pytest.fixture
def fake_db(monkeypatch):
    tablas = {"pronosticos_ml": _pronosticos(), "validacion_ml": _validacion(),
              "calibracion_ml": _calibracion(), "cuotas_ml": pd.DataFrame()}
    modulo = types.ModuleType("db_supabase")
    modulo.errores = None
    modulo.tablas = tablas

    def leer(tabla, orden=None, **filtros):
        if modulo.errores is not None:
            raise modulo.errores
        return tablas[tabla].copy()

    modulo.leer = leer
    monkeypatch.setitem(sys.modules, "db_supabase", modulo)
    for nombre in ("datos", "estadisticas", "graficos", "escudos", "modelo_app"):
        monkeypatch.delitem(sys.modules, nombre, raising=False)
    st.cache_data.clear()
    yield modulo
    st.cache_data.clear()


def _app(pagina, liga=None):
    at = AppTest.from_file(pagina, default_timeout=120)
    if liga is not None:
        at.session_state["liga"] = liga
    at.run()
    return at


def _textos(at):
    out = []
    for tipo in ("title", "header", "subheader", "markdown", "caption", "info", "warning",
                 "error", "success", "text", "code"):
        out += [str(w.value) for w in at.get(tipo)]
    out += [m.label for m in at.metric]
    return out


def _contiene(at, fragmento):
    return any(fragmento in t for t in _textos(at))


def _dataframes(at):
    return [d.value for d in at.dataframe]


def _df_de(at, filas):
    dfs = [d for d in _dataframes(at) if len(d) == filas]
    assert dfs, f"no hay dataframe de {filas} filas; hay {[len(d) for d in _dataframes(at)]}"
    return dfs[0]


def _selectbox_con(at, opcion):
    for s in at.selectbox:
        if opcion in [str(o) for o in (s.options or [])]:
            return s
    pytest.fail(f"no hay selector con la opción {opcion!r}")


def _toggle(at, fragmento):
    for t in at.toggle:
        if fragmento in t.label:
            return t
    pytest.fail(f"no hay interruptor con {fragmento!r}: {[t.label for t in at.toggle]}")


# ================================================================ Pronósticos (S17)

def test_pronosticos_carga_sin_excepcion(fake_db):
    at = _app(PAG_PRON)
    assert not at.exception
    assert not at.error


def test_pronosticos_muestra_fecha_y_version(fake_db):
    at = _app(PAG_PRON)
    assert _contiene(at, "v1")
    assert any("2030" in t or "10-03" in t for t in _textos(at))


def test_pronosticos_selector_de_partido_con_etiqueta_dd_mm(fake_db):
    at = _app(PAG_PRON)
    sel = _selectbox_con(at, ETIQ_PARTIDO_1)
    assert "21-03 · Audax Italiano vs Ñublense" in [str(o) for o in sel.options]


def test_pronosticos_lambdas_de_goles_tarjetas_y_corners(fake_db):
    at = _app(PAG_PRON)
    assert not at.exception
    valores = [str(m.value) for m in at.metric]
    etiquetas = " ".join(m.label.lower() for m in at.metric)
    for palabra in ("goles", "tarjetas", "córner"):
        assert palabra in etiquetas, etiquetas
    assert len(at.metric) >= 6  # λ local y visita de cada uno de los 3 objetivos
    assert any("1,8" in v for v in valores), valores  # λ goles local con coma decimal


def test_pronosticos_tabla_de_24_mercados(fake_db):
    at = _app(PAG_PRON)
    df = _df_de(at, 24)
    assert len(df) == 24


def test_pronosticos_tabla_tiene_probabilidad_cuota_y_veredicto(fake_db):
    at = _app(PAG_PRON)
    df = _df_de(at, 24)
    texto = " ".join(str(c).lower() for c in df.columns)
    assert "prob" in texto
    assert "cuota" in texto
    assert "promedio" in texto or "veredicto" in texto
    assert ETIQ_2_5 in set(df.iloc[:, 0].astype(str))


def test_pronosticos_muestra_el_disclaimer_literal(fake_db):
    at = _app(PAG_PRON)
    assert any(DISCLAIMER in t for t in _textos(at))


def test_pronosticos_interruptor_solo_confiables(fake_db):
    at = _app(PAG_PRON)
    _toggle(at, "Solo mercados mejores que el promedio").set_value(True).run()
    assert not at.exception
    df = _df_de(at, len(CONFIABLES))
    assert len(df) == len(CONFIABLES)
    assert not any(len(d) == 24 for d in _dataframes(at))


def test_pronosticos_interruptor_apagado_vuelve_a_24(fake_db):
    at = _app(PAG_PRON)
    _toggle(at, "Solo mercados mejores que el promedio").set_value(True).run()
    _toggle(at, "Solo mercados mejores que el promedio").set_value(False).run()
    assert len(_df_de(at, 24)) == 24


def test_pronosticos_sin_datos_avisa(fake_db):
    fake_db.tablas["pronosticos_ml"] = _pronosticos().iloc[0:0]
    at = _app(PAG_PRON)
    assert not at.exception
    assert _contiene(at, SIN_PRON)


def test_pronosticos_error_de_supabase_se_explica(fake_db):
    fake_db.errores = RuntimeError("credenciales no configuradas")
    at = _app(PAG_PRON)
    assert not at.exception
    assert _contiene(at, ERROR_SUPABASE)


def test_pronosticos_fuera_de_chile_avisa(fake_db):
    at = _app(PAG_PRON, liga="ARG")
    assert not at.exception
    assert _contiene(at, AVISO_LIGA)


def test_pronosticos_en_chile_no_avisa_de_liga(fake_db):
    at = _app(PAG_PRON, liga="CHI")
    assert not _contiene(at, AVISO_LIGA)


# ================================================================ Confiabilidad (S17)

def test_confiabilidad_carga_sin_excepcion(fake_db):
    at = _app(PAG_CONF)
    assert not at.exception
    assert not at.error


def test_confiabilidad_periodo_n_y_fecha(fake_db):
    at = _app(PAG_CONF)
    assert _contiene(at, "2025")
    assert _contiene(at, "2026")
    assert _contiene(at, "812")


def test_confiabilidad_tabla_de_veredictos_24_filas(fake_db):
    at = _app(PAG_CONF)
    df = _df_de(at, 24)
    texto = " ".join(str(c).lower() for c in df.columns)
    for palabra in ("modelo", "log", "liga", "condic", "ic"):
        assert palabra in texto, texto


def test_confiabilidad_selector_de_mercado_con_etiquetas(fake_db):
    at = _app(PAG_CONF)
    sel = _selectbox_con(at, ETIQ_2_5)
    assert "Más de 3,5 goles" in [str(o) for o in sel.options]


def test_confiabilidad_grafico_de_calibracion_plotly(fake_db):
    at = _app(PAG_CONF)
    assert not at.exception
    assert len(at.get("plotly_chart")) >= 1


def test_confiabilidad_cambiar_mercado_no_rompe(fake_db):
    at = _app(PAG_CONF)
    _selectbox_con(at, ETIQ_2_5).set_value("Más de 3,5 goles").run()
    assert not at.exception
    assert len(at.get("plotly_chart")) >= 1


def test_confiabilidad_tabla_de_calibracion_del_mercado(fake_db):
    at = _app(PAG_CONF)
    # Diez bins por modelo (poisson y liga) para el mercado elegido.
    df = _df_de(at, 20) if any(len(d) == 20 for d in _dataframes(at)) else None
    assert df is not None, [len(d) for d in _dataframes(at)]
    assert {"bin", "p_media", "frecuencia", "n"} <= set(map(str.lower, map(str, df.columns))) or \
        {"p media", "frecuencia", "n"} <= set(map(str.lower, map(str, df.columns)))


def test_confiabilidad_texto_explica_y_enlaza_el_informe(fake_db):
    at = _app(PAG_CONF)
    enlaces = " ".join(_textos(at))
    assert "docs/modelo/validacion.md" in enlaces


def test_confiabilidad_sin_datos_avisa(fake_db):
    fake_db.tablas["validacion_ml"] = _validacion().iloc[0:0]
    at = _app(PAG_CONF)
    assert not at.exception
    assert _contiene(at, SIN_PRON)


def test_confiabilidad_error_de_supabase_se_explica(fake_db):
    fake_db.errores = RuntimeError("boom")
    at = _app(PAG_CONF)
    assert not at.exception
    assert _contiene(at, ERROR_SUPABASE)


def test_confiabilidad_fuera_de_chile_avisa(fake_db):
    at = _app(PAG_CONF, liga="ARG")
    assert not at.exception
    assert _contiene(at, AVISO_LIGA)


def test_pronosticos_muestra_el_aviso_de_juego_responsable_al_pie(fake_db):
    import juego_responsable  # noqa: PLC0415 - app/ está en sys.path desde arriba
    at = _app(PAG_PRON)
    assert [c.value for c in at.caption][-1] == juego_responsable.TEXTO
