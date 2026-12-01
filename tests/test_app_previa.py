"""E7 / S28 de odd/tasks/app-estadisticas.md: página «Previa del partido» (``app/pagina_previa.py``) con AppTest.

Sin red ni Supabase: ``db_supabase`` es un módulo falso con la liga de juguete de ``test_previa_stats``;
la jornada 6 se juega el 14-03-2030 (siempre en el futuro para la página, que usa la fecha de hoy).
"""
import re
import sys
import types
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parent.parent
PAGINA = str(RAIZ / "app" / "pagina_previa.py")
for ruta in (RAIZ / "app", RAIZ, Path(__file__).resolve().parent):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))

from test_previa_stats import tablas  # noqa: E402

ERROR_SUPABASE = "No se pudieron leer los datos de Supabase"
OPCION_1 = "Alfa – Beta · jue 14-03 · 18:00"
OPCION_2 = "Gama – Delta · jue 14-03 · 20:30"
Q1_MODELO = ("Modelo: 52,0 % para «Más de 2,5 goles» (está parejo). Se dio en 40,0 % de los partidos 2026 de "
             "Alfa y en 40,0 % de los de Beta (liga: 50,0 %). Solo orientativo: este mercado no superó a las "
             "referencias en la validación.")
Q1_SIN_MODELO = ("Sin pronóstico del modelo. «Más de 2,5 goles» se dio en 40,0 % de los partidos 2026 de Alfa "
                 "y en 40,0 % de los de Beta (liga: 50,0 %).")


@pytest.fixture
def fake_db(monkeypatch):
    t = tablas("2030-03-14")
    t["ligas"] = pd.DataFrame([{"codigo": "CHI", "nombre": "Primera División de Chile", "pais": "Chile",
                                "orden": 1, "temporada_cruzada": False}])
    t["actualizaciones"] = pd.DataFrame([{"id": 1, "inicio": "2030-03-01T03:00:00+00:00", "estado": "ok",
                                          "origen": "rutina"}])
    modulo = types.ModuleType("db_supabase")
    modulo.errores = None
    modulo.tablas = t
    modulo.leidas = []

    def leer(tabla, orden=None, columnas="*", **filtros):
        modulo.leidas.append(tabla)
        if modulo.errores is not None:
            raise modulo.errores
        df = t[tabla].copy()
        for c, v in filtros.items():
            if c in df:
                df = df[df[c] == v]
        return df

    modulo.leer = leer
    modulo.puede_escribir = lambda: False
    monkeypatch.setitem(sys.modules, "db_supabase", modulo)
    for nombre in ("datos", "estadisticas", "equipos_stats", "graficos", "escudos", "modelo_app",
                   "previa_stats", "posiciones", "actualizar"):
        monkeypatch.delitem(sys.modules, nombre, raising=False)
    st.cache_data.clear()
    yield modulo
    st.cache_data.clear()


def _app():
    at = AppTest.from_file(PAGINA, default_timeout=120)
    at.run()
    assert not at.exception, at.exception
    return at


def _textos(at):
    out = []
    for tipo in ("title", "header", "subheader", "markdown", "caption", "info", "warning", "error", "success"):
        out += [str(w.value) for w in at.get(tipo)]
    out += [str(w.value) for w in at.sidebar.markdown]
    out += [e.label for e in at.expander]
    return out


def _plano(texto):
    return re.sub(r"<[^>]+>", "", texto).replace("&amp;", "&")


def _contiene(at, fragmento):
    return any(fragmento in _plano(t) for t in _textos(at))


def _partido(at):
    return at.selectbox(key="previa_partido")


# ================================================================ selector y encabezado
def test_selector_con_los_partidos_de_la_proxima_jornada_y_el_primero_por_defecto(fake_db):
    at = _app()
    sel = _partido(at)
    assert list(sel.options) == [OPCION_1, OPCION_2]
    assert sel.value == OPCION_1
    assert sel.label == "Partido de la jornada 6"
    assert at.title[0].value == "Previa del partido"


def test_sin_partidos_por_jugar_avisa(fake_db):
    cal = fake_db.tablas["fbref_calendario"]
    fake_db.tablas["fbref_calendario"] = cal[cal["marcador"].notna() & (cal["marcador"] != "")]
    at = _app()
    assert any("No hay partidos por jugar en esta liga" in i.value for i in at.info)
    assert not at.selectbox


def test_encabezado_con_arbitro_por_confirmar(fake_db):
    at = _app()
    for txt in ("jueves 14 de marzo de 2030", "18:00", "Estadio Alfa", "6 · Temporada 2026", "Por confirmar"):
        assert _contiene(at, txt), txt


def test_encabezado_con_arbitro_asignado_y_muestra_baja(fake_db):
    at = _app()
    _partido(at).set_value(OPCION_2).run()
    assert not at.exception
    assert _contiene(at, "Pérez")
    assert not _contiene(at, "Árbitro por confirmar")
    assert _contiene(at, "muestra baja")


# ================================================================ las 8 preguntas
def test_indice_resumen_y_las_8_preguntas(fake_db):
    at = _app()
    subtitulos = [s.value for s in at.subheader]
    assert "En 30 segundos" in subtitulos
    for i, q in enumerate(["¿Habrá más de 2,5 goles?", "¿Ambos marcan?", "¿En qué minutos suelen caer los goles?",
                           "¿Cuántos córners habrá?", "¿Cuántas tarjetas habrá?", "¿Cómo llegan los dos equipos?",
                           "¿Qué dice el cara a cara?", "¿Qué dice el modelo en todos los mercados?"], start=1):
        assert f"{i}. {q}" in subtitulos, q
    indice = " ".join(m.value for m in at.sidebar.markdown)
    assert "Preguntas del informe" in indice and "(#q-goles)" in indice and "(#q-mercados)" in indice
    assert sum(e.label == "Ver los datos como tabla" for e in at.expander) >= 6
    assert len(at.get("plotly_chart")) >= 6


def test_conclusion_q1_con_modelo_y_marca_orientativo_y_confiable(fake_db):
    at = _app()
    assert _contiene(at, Q1_MODELO)
    assert _contiene(at, "≈ Orientativo") and _contiene(at, "✓ Confiable")
    assert _contiene(at, "Señal confiable: estos mercados superaron a las referencias en la validación.")


def test_todos_los_mercados_con_menos_de_como_1_menos_prob(fake_db):
    at = _app()
    tablas_24 = [d.value for d in at.dataframe if len(d.value) == 24]
    assert tablas_24, [len(d.value) for d in at.dataframe]
    m = tablas_24[0].set_index("Mercado")
    assert m.loc["Más de 2,5 goles", "Modelo: más / sí"] == "52,0 %"
    assert m.loc["Más de 2,5 goles", "Menos / no"] == "48,0 %"
    assert m.loc["Beta: más de 4,5 córners", "Validación"] == "✓ Confiable"
    assert m.loc["Más de 2,5 goles", "Validación"] == "≈ Orientativo"


def test_solo_confiables_filtra_la_tabla(fake_db):
    at = _app()
    at.toggle(key="previa_solo_confiables").set_value(True).run()
    assert not at.exception
    assert any(len(d.value) == 2 for d in at.dataframe)
    assert not any(len(d.value) == 24 for d in at.dataframe)


# ================================================================ estados
def test_sin_pronostico_conclusiones_solo_de_frecuencias_con_aviso(fake_db):
    fake_db.tablas["pronosticos_ml"] = fake_db.tablas["pronosticos_ml"].iloc[0:0]
    at = _app()
    assert any("Sin pronóstico del modelo para este partido" in i.value for i in at.info)
    assert _contiene(at, Q1_SIN_MODELO)
    assert not _contiene(at, "Modelo: 52,0 %")
    assert _contiene(at, "Todavía no hay pronóstico del modelo para este partido")


def test_error_de_supabase_se_explica_sin_traceback(fake_db):
    fake_db.errores = RuntimeError("credenciales no configuradas")
    at = _app()
    assert any(ERROR_SUPABASE in e.value and "credenciales no configuradas" in e.value for e in at.error)


def test_equipo_con_pocos_datos_avisa(fake_db):
    at = _app()
    assert not any("pocos datos" in w.value for w in at.warning)
    _partido(at).set_value(OPCION_2).run()
    assert any(w.value == "Delta tiene pocos datos: no jugó la temporada 2025. Sus conclusiones son menos firmes."
               for w in at.warning)


# ================================================================ navegación: las demás páginas no cambian
def test_navegacion_previa_segunda_y_las_demas_paginas_siguen(fake_db):
    fuente = (RAIZ / "app" / "app.py").read_text(encoding="utf-8")
    paginas = re.findall(r'st\.Page\("([^"]+)", title="([^"]+)", url_path="([^"]+)"', fuente)
    assert paginas[:2] == [("pagina_tendencias.py", "Tendencias", "tendencias"),
                           ("pagina_previa.py", "Previa del partido", "previa")]
    assert [p[0] for p in paginas[2:]] == ["pagina_equipos.py", "pagina_jugadores.py", "pagina_posiciones.py",
                                           "pagina_pronosticos.py", "pagina_confiabilidad.py"]
    at = AppTest.from_file(str(RAIZ / "app" / "app.py"), default_timeout=120)
    at.run()
    assert not at.exception, at.exception
    assert any(t.value == "Tendencias de la liga" for t in at.title), "Tendencias sigue siendo la de inicio"
    at.switch_page("pagina_previa.py").run()
    assert not at.exception, at.exception
    assert any(t.value == "Previa del partido" for t in at.title)
