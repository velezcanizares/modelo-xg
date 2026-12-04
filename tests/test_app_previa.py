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
    t["cuotas_ml"] = pd.DataFrame()  # sin cuotas por defecto; las pruebas de cuotas la llenan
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


def _ver(at, i):
    """Clic en «Ver previa» de la tarjeta ``i`` de la vista de la fecha (S29, reemplaza al selector)."""
    at.button(key=f"previa_ver_{i}").click().run()
    assert not at.exception, at.exception
    return at


def _tarjetas(at):
    """Texto plano de cada tarjeta de partido de la vista de la fecha."""
    return [_plano(str(m.value)) for m in at.markdown if "Modelo · más de 2,5 goles" in str(m.value)]


# ================================================================ S29: vista panorámica de la fecha
def test_s29_vista_de_la_fecha_reemplaza_al_selector(fake_db):
    at = _app()
    assert at.title[0].value == "Previa del partido"
    assert not at.selectbox, "las tarjetas reemplazan al selector de S28"
    assert "Partidos de la jornada 6" in [s.value for s in at.subheader]
    assert _contiene(at, "2 partidos · jueves 14 de marzo · horas en hora de Chile · elige uno para ver su "
                         "previa abajo")
    assert _contiene(at, "Jueves 14 de marzo · 2 partidos")
    t = _tarjetas(at)
    assert len(t) == 2
    for txt in ("18:00 h", "Hora de Chile", "Alfa", "Beta", "Local", "Visita", "Estadio Alfa", "Por confirmar",
                "Modelo · más de 2,5 goles", "52,0 %"):
        assert txt in t[0], txt
    for txt in ("20:30 h", "Gama", "Delta", "Estadio Gama", "Pérez", "Sin pronóstico"):
        assert txt in t[1], txt
    assert "Por confirmar" not in t[1] and "Sin pronóstico" not in t[0]


def test_s29_por_defecto_el_primero_marcado_sin_depender_del_color(fake_db):
    at = _app()
    assert at.button(key="previa_ver_0").label == "✓ Viendo"
    assert at.button(key="previa_ver_1").label == "Ver previa"
    assert "✓ Viendo" in _tarjetas(at)[0] and "✓ Viendo" not in _tarjetas(at)[1]
    assert _contiene(at, Q1_MODELO)  # la previa de abajo es la de Alfa – Beta


def test_s29_elegir_otra_tarjeta_muestra_su_previa(fake_db):
    at = _ver(_app(), 1)
    assert at.button(key="previa_ver_0").label == "Ver previa"
    assert at.button(key="previa_ver_1").label == "✓ Viendo"
    assert "✓ Viendo" in _tarjetas(at)[1] and "✓ Viendo" not in _tarjetas(at)[0]
    assert not _contiene(at, Q1_MODELO)
    assert _contiene(at, "Árbitro: Pérez")
    assert any("Sin pronóstico del modelo para este partido" in i.value for i in at.info)
    # se mantiene al volver a ejecutar la página (p. ej. al tocar otro control)
    at.run()
    assert not at.exception, at.exception
    assert at.button(key="previa_ver_1").label == "✓ Viendo"


def test_s29_liga_extranjera_muestra_la_hora_de_chile(fake_db):
    fake_db.tablas["ligas"] = pd.concat([fake_db.tablas["ligas"], pd.DataFrame([{
        "codigo": "ESP", "nombre": "LaLiga", "pais": "España", "orden": 5, "temporada_cruzada": True}])],
        ignore_index=True)
    at = AppTest.from_file(PAGINA, default_timeout=120)
    at.session_state["liga"] = "ESP"
    at.run()
    assert not at.exception, at.exception
    t = _tarjetas(at)
    # 18:00 y 20:30 de Madrid (UTC+1) el 14-03-2030 son las 14:00 y 16:30 en Chile (UTC-3)
    assert "14:00 h" in t[0] and "16:30 h" in t[1]
    assert "18:00 h" not in " ".join(t)
    assert _contiene(at, "Hora de Chile 14:00"), "el encabezado de la previa también va en hora de Chile"


def test_sin_partidos_por_jugar_avisa(fake_db):
    cal = fake_db.tablas["fbref_calendario"]
    fake_db.tablas["fbref_calendario"] = cal[cal["marcador"].notna() & (cal["marcador"] != "")]
    at = _app()
    assert any("No hay partidos por jugar en esta liga" in i.value for i in at.info)
    assert not at.selectbox and not at.button


def test_encabezado_con_arbitro_por_confirmar(fake_db):
    at = _app()
    for txt in ("jueves 14 de marzo de 2030", "18:00", "Estadio Alfa", "6 · Temporada 2026", "Por confirmar"):
        assert _contiene(at, txt), txt


def test_encabezado_con_arbitro_asignado_y_muestra_baja(fake_db):
    at = _ver(_app(), 1)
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
    assert _contiene(at, "≈ Orientativo") and _contiene(at, "↑ Mejor que el promedio")
    assert _contiene(at, "Mejor que el promedio: estos mercados superaron a las referencias en la validación.")


def test_todos_los_mercados_con_menos_de_como_1_menos_prob(fake_db):
    at = _app()
    tablas_24 = [d.value for d in at.dataframe if len(d.value) == 24]
    assert tablas_24, [len(d.value) for d in at.dataframe]
    m = tablas_24[0].set_index("Mercado")
    assert m.loc["Más de 2,5 goles", "Modelo: más / sí"] == "52,0 %"
    assert m.loc["Más de 2,5 goles", "Menos / no"] == "48,0 %"
    assert m.loc["Beta: más de 4,5 córners", "Validación"] == "↑ Mejor que el promedio"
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
    _ver(at, 1)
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


def test_previa_muestra_el_aviso_de_juego_responsable_al_pie(fake_db):
    import juego_responsable  # noqa: PLC0415 - app/ está en sys.path desde arriba
    at = _app()
    assert [c.value for c in at.caption][-1] == juego_responsable.TEXTO


# ================================================================ cuotas de referencia (OddsPapi)
def _con_cuotas(fake_db):
    base = {"liga": "CHI", "temporada": 2026, "fecha": "2030-03-14", "local": "Alfa", "visita": "Beta",
            "obtenido": "2030-03-12T10:00:00+00:00", "actualizado": "2030-03-12T12:00:00+00:00"}
    fake_db.tablas["cuotas_ml"] = pd.DataFrame([
        {**base, "mercado": "goles_mas_2.5", "casa": "pinnacle", "cuota": 1.85, "linea": 2.5,
         "prob_implicita": 1 / 1.85, "prob_sin_margen": 0.50},
        {**base, "mercado": "corners_mas_9.5", "casa": "bet365", "cuota": 1.70, "linea": 9.5,
         "prob_implicita": 1 / 1.70, "prob_sin_margen": None},
    ])


def test_previa_sin_cuotas_no_agrega_columnas_de_mercado(fake_db):
    at = _app()
    m = next(d.value for d in at.dataframe if len(d.value) == 24)
    assert "Cuota de mercado" not in m.columns and "Casa sin margen" not in m.columns
    assert not _contiene(at, "vía OddsPapi")


def test_previa_con_cuotas_muestra_cuota_casa_y_diferencia(fake_db):
    _con_cuotas(fake_db)
    at = _app()
    m = next(d.value for d in at.dataframe if len(d.value) == 24).set_index("Mercado")
    g = m.loc["Más de 2,5 goles"]
    assert g["Cuota justa"] == "1,92" and g["Cuota de mercado"] == "1,85" and g["Casa"] == "Pinnacle"
    assert g["Casa sin margen"] == "50,0 %" and g["Modelo − casa"] == "+2,0 pp"
    c = m.loc["Más de 9,5 córners"]
    assert c["Casa"] == "Bet365" and c["Casa sin margen"] == "—" and c["Modelo − casa"] == "—"
    assert m.loc["Ambos marcan", "Cuota de mercado"] == "—"
    assert _contiene(at, "Cuotas de referencia de Bet365, Pinnacle, vía OddsPapi")


def test_previa_con_cuotas_agrega_la_serie_de_la_casa_al_grafico(fake_db):
    _con_cuotas(fake_db)
    at = _app()
    nombres = {tr["name"] for g in at.get("plotly_chart") for tr in __import__("json").loads(g.proto.spec)["data"]
               if "name" in tr}
    assert "Casa de apuestas: prob. sin margen" in nombres


def test_error_al_leer_cuotas_solo_avisa(fake_db):
    def leer(tabla, orden=None, columnas="*", **filtros):
        if tabla == "cuotas_ml":
            raise RuntimeError("caída")
        df = fake_db.tablas[tabla].copy()
        for c, v in filtros.items():
            if c in df:
                df = df[df[c] == v]
        return df
    fake_db.leer = leer
    at = _app()
    assert _contiene(at, "No se pudieron leer las cuotas de referencia")
    assert any(len(d.value) == 24 for d in at.dataframe)
