"""E10 / S20-S21 de odd/tasks/app-estadisticas.md: smoke AppTest de la página Equipos.

Prueba ``app/pagina_equipos.py`` directamente (la app pasa a ``st.navigation``). Sin red ni Supabase:
``db_supabase`` se reemplaza por un módulo falso en ``sys.modules`` con 16 equipos y 120 partidos de 2026.
"""
import re
import sys
import types
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parent.parent
PAGINA = str(RAIZ / "app" / "pagina_equipos.py")
for ruta in (RAIZ / "app", RAIZ):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))

EQUIPOS = [f"Equipo {i:02d}" for i in range(1, 17)]
ARBITROS = ["Pérez", "Silva", "Rojas", "Muñoz"]


def _datos():
    """Todos contra todos (120 partidos, 2026), local alternado, jornadas de 8 partidos."""
    partidos, calendario, stats, eventos = [], [], [], []
    idx = 0
    for i in range(16):
        for j in range(i + 1, 16):
            local, visita = (EQUIPOS[i], EQUIPOS[j]) if (i + j) % 2 == 0 else (EQUIPOS[j], EQUIPOS[i])
            fecha = (date(2026, 2, 1) + timedelta(days=idx)).isoformat()
            gl, gv = (idx * 3) % 4, (idx * 5) % 3
            partidos.append({"temporada": 2026, "fecha": fecha, "local": local, "visita": visita,
                             "goles_local": gl, "goles_visita": gv, "neutral": 0, "fin_partido": "F"})
            calendario.append({"temporada": 2026, "wk": str(idx // 8 + 1), "local": local,
                               "visita": visita, "arbitro": ARBITROS[idx % 4]})
            for equipo, cond, corners, tiros in ((local, "local", 3 + idx % 6, 8 + idx % 5),
                                                 (visita, "visita", 2 + (idx + 1) % 6, 7 + idx % 4)):
                stats.append({"temporada": 2026, "fecha": fecha, "match_id": f"{idx}",
                              "local": local, "visita": visita, "equipo": equipo,
                              "condicion": cond, "posesion": 45 + idx % 11,
                              "faltas": 9 + idx % 7, "corners": corners, "tiros": tiros,
                              "tiros_al_arco": 2 + idx % 4})
            for k in range(gl):
                eventos.append({"temporada": 2026, "fecha": fecha, "match_id": f"{idx}",
                                "local": local, "visita": visita, "equipo": local, "jugador": "J",
                                "tipo": "gol", "minuto": (idx * 7 + k * 11) % 90 + 1, "minuto_extra": 0})
            for k in range(gv):
                eventos.append({"temporada": 2026, "fecha": fecha, "match_id": f"{idx}",
                                "local": local, "visita": visita, "equipo": visita, "jugador": "J",
                                "tipo": "gol", "minuto": (idx * 13 + k * 17) % 90 + 1, "minuto_extra": 0})
            if idx % 3 == 0:
                eventos.append({"temporada": 2026, "fecha": fecha, "match_id": f"{idx}",
                                "local": local, "visita": visita, "equipo": local, "jugador": "J",
                                "tipo": "amarilla", "minuto": 20, "minuto_extra": 0})
            if idx % 5 == 0:
                eventos.append({"temporada": 2026, "fecha": fecha, "match_id": f"{idx}",
                                "local": local, "visita": visita, "equipo": visita, "jugador": "J",
                                "tipo": "roja", "minuto": 70, "minuto_extra": 0})
            idx += 1
    return {
        "partidos": pd.DataFrame(partidos),
        "fbref_calendario": pd.DataFrame(calendario),
        "eventos_partido": pd.DataFrame(eventos),
        "estadisticas_equipo_partido": pd.DataFrame(stats),
    }


@pytest.fixture
def fake_db(monkeypatch):
    tablas = _datos()
    modulo = types.ModuleType("db_supabase")
    modulo.errores = None
    modulo.tablas = tablas

    def leer(tabla, orden=None, **filtros):
        if modulo.errores is not None:
            raise modulo.errores
        return tablas[tabla].copy()

    modulo.leer = leer
    monkeypatch.setitem(sys.modules, "db_supabase", modulo)
    for nombre in ("datos", "estadisticas", "equipos_stats", "graficos", "escudos"):
        monkeypatch.delitem(sys.modules, nombre, raising=False)
    st.cache_data.clear()
    yield modulo
    st.cache_data.clear()


def _app():
    at = AppTest.from_file(PAGINA, default_timeout=120)
    at.run()
    return at


def _textos(at):
    fuentes = [at.title, at.header, at.subheader, at.markdown, at.caption, at.info, at.warning, at.error]
    out = [w.value for grupo in fuentes for w in grupo]
    out += [m.label for m in at.metric]
    return [str(t) for t in out]


def _contiene(at, fragmento):
    return any(fragmento in t for t in _textos(at))


def _tabla_de_equipos(at):
    """El dataframe más grande de la página (el tablero)."""
    dfs = [d.value for d in at.dataframe]
    assert dfs, "no hay ningún dataframe en la página"
    return max(dfs, key=len)


def _sin_promedio(df):
    """Filas de equipos: quita la fila «Promedio de los 16 equipos» si existe."""
    es_promedio = df.astype(str).apply(lambda f: f.str.contains("Promedio")).any(axis=1)
    return df[~es_promedio]


def _tablero_html(at):
    """HTML del tablero agrupado (S22): el único st.html con la tabla de la página."""
    cands = [h.value for h in at.get("html") if 'class="eqt"' in h.value or "<table" in h.value]
    assert len(cands) == 1, f"se esperaba un tablero HTML, hay {len(cands)}"
    return cands[0]


def _filas_html(at):
    """(nombre, clase, texto_completo) de cada fila del tbody; el nombre es el de la celda <th scope=row>."""
    cuerpo = _tablero_html(at).split("<tbody>")[1].split("</tbody>")[0]
    out = []
    for attrs, contenido in re.findall(r"<tr([^>]*)>(.*?)</tr>", cuerpo, re.S):
        clase = re.search(r'class="([^"]*)"', attrs)
        cab = re.search(r'<th scope="row"[^>]*>(.*?)</th>', contenido, re.S)
        nombre = re.sub(r"<[^>]+>", "", cab.group(1)).replace("◆", "").strip() if cab else ""
        texto = re.sub(r"<[^>]+>", "", contenido).strip()
        out.append((nombre, clase.group(1) if clase else "", texto))
    return out


def _selectbox(at, etiqueta):
    return next(s for s in at.selectbox if s.label == etiqueta)


def _segmentado(at, etiqueta):
    return next(s for s in at.get("segmented_control") if s.label == etiqueta)


def _columna_pj(df):
    for c in df.columns:
        if str(c).strip().lower() == "pj":
            return c
    pytest.fail(f"no hay columna PJ en el tablero: {list(df.columns)}")


def _control_condicion(at):
    for grupo in (at.radio, at.segmented_control, at.selectbox):
        for w in grupo:
            opciones = [str(o).strip().lower() for o in (getattr(w, "options", None) or [])]
            if "local" in opciones and "visita" in opciones:
                return w
    pytest.fail("no hay control de condición con opciones Todos / Local / Visita")


# ---------- carga y estructura (S20, S21, S12) ----------
def test_carga_sin_excepcion_y_titulo(fake_db):
    at = _app()
    assert not at.exception
    assert not at.error
    assert any(t.value == "Equipos" for t in at.title)


def test_cinco_indicadores_de_liga(fake_db):
    at = _app()
    assert not at.exception
    # Los 5 indicadores de liga son las primeras métricas; la pestaña «Por mercado» agrega las suyas después.
    etiquetas = [m.label.lower() for m in at.metric][:5]
    assert len(at.metric) >= 5, etiquetas
    assert any("córners por partido" in e for e in etiquetas)
    assert sum("línea" in e for e in etiquetas) == 2  # % sobre la línea de córners y de tarjetas
    assert any("tarjetas por partido" in e for e in etiquetas)
    assert any("goles por tiro al arco" in e for e in etiquetas)


def test_tablero_html_16_equipos_y_promedio_al_final(fake_db):
    at = _app()
    assert not at.exception
    filas = _filas_html(at)
    equipos = [n for n, c, _ in filas if c != "prom"]
    assert len(equipos) == 16, equipos
    assert len(set(equipos)) == 16
    nombre_ultima, clase_ultima, _ = filas[-1]
    assert clase_ultima == "prom"
    assert nombre_ultima == "Promedio de los 16 equipos"
    html = _tablero_html(at)
    assert html.count('<th scope="row"') == 17  # 16 equipos + promedio


def test_tablero_html_cuatro_grupos_de_columnas(fake_db):
    at = _app()
    grupos = re.findall(r'<th scope="colgroup"[^>]*>([^<]+)</th>', _tablero_html(at))
    assert grupos == ["Córners", "Tarjetas", "Tiros", "Faltas"]


def test_tablero_html_mantiene_el_promedio_en_tabla_de_datos(fake_db):
    at = _app()
    df = _tabla_de_equipos(at)
    assert df.iloc[-1]["Equipo"] == "Promedio de los 16 equipos"
    assert len(_sin_promedio(df)) == 16


def test_orden_corners_en_contra_menor_a_mayor_pone_primero_al_menor(fake_db):
    at = _app()
    # Valores esperados desde la tabla de datos (misma fuente de números que el tablero).
    df = _sin_promedio(_tabla_de_equipos(at))
    col = "C. en contra"
    esperado = sorted(zip(df[col].astype(float), df["Equipo"]))[0][1]
    _selectbox(at, "Ordenar por").set_value("corners_contra_pp").run()
    _segmentado(at, "Sentido").set_value("Menor a mayor").run()
    assert not at.exception
    filas = _filas_html(at)
    assert filas[0][0] == esperado
    assert filas[-1][1] == "prom" and filas[-1][0] == "Promedio de los 16 equipos"
    assert len([1 for _, c, _ in filas if c != "prom"]) == 16


def test_equipo_resaltado_lleva_marca_y_clase(fake_db):
    at = _app()
    _selectbox(at, "Equipo a resaltar").set_value("Equipo 05").run()
    assert not at.exception
    marcadas = [n for n, _, t in _filas_html(at) if "◆" in t]
    assert marcadas == ["Equipo 05"]
    assert 'class="sel"' in _tablero_html(at)


def test_seccion_arbitros_y_minutos_de_tarjetas(fake_db):
    at = _app()
    assert not at.exception
    assert _contiene(at, "Árbitros")
    assert _contiene(at, "¿En qué minuto salen las tarjetas?")


# ---------- filtro de condición (S21) ----------
def test_condicion_local_cambia_los_pj(fake_db):
    at = _app()
    df_antes = _sin_promedio(_tabla_de_equipos(at))
    pj_antes = df_antes[_columna_pj(df_antes)].tolist()
    _control_condicion(at).set_value("Local").run()
    assert not at.exception
    df = _sin_promedio(_tabla_de_equipos(at))
    pj_local = df[_columna_pj(df)].tolist()
    assert len(pj_local) == 16
    # Cada partido aporta una sola fila de local: 120 en total; sin filtro son 15 por equipo (240).
    assert sum(pj_antes) == 240
    assert sum(pj_local) == 120


# ---------- error de Supabase (S12) ----------
def test_error_de_supabase_se_explica_sin_traceback(fake_db):
    fake_db.errores = RuntimeError("credenciales no configuradas")
    at = _app()
    assert not at.exception
    assert _contiene(at, "No se pudieron leer los datos de Supabase")


# ---------- ficha de equipo (S23) ----------
def _subtitulos(at):
    return [s.value for s in at.subheader]


def _metric_valor(at, fragmentos):
    """Valor de la primera métrica cuya etiqueta contiene todos los fragmentos (minúsculas)."""
    for m in at.metric:
        etiqueta = m.label.lower()
        if all(f in etiqueta for f in fragmentos):
            return m.value
    pytest.fail(f"no hay métrica con {fragmentos}: {[m.label for m in at.metric]}")


def test_sin_equipo_elegido_invita_a_elegir(fake_db):
    at = _app()
    assert not at.exception
    assert _contiene(at, "Elige un equipo")
    assert not any(s.startswith("Ficha de") for s in _subtitulos(at))


def test_con_equipo_muestra_la_ficha(fake_db):
    at = _app()
    _selectbox(at, "Equipo a resaltar").set_value("Equipo 05").run()
    assert not at.exception
    assert "Ficha de Equipo 05" in _subtitulos(at)
    # 5 indicadores de liga y luego los 4 de la ficha (después vienen los de «Por mercado»)
    ficha = list(at.metric)[5:9]
    assert len(ficha) == 4, [m.label for m in at.metric]
    for fragmentos in (("córners",), ("tarjetas",), ("tiros al arco",), ("faltas",)):
        assert any(all(f in m.label.lower() for f in fragmentos) for m in ficha), fragmentos
    assert _contiene(at, "de 16")  # posición «N.º de 16»
    for encabezado in ("Córners", "Tarjetas", "Tiros y eficacia", "Faltas"):
        assert _contiene(at, encabezado), encabezado


def test_la_ficha_no_quita_el_tablero(fake_db):
    at = _app()
    _selectbox(at, "Equipo a resaltar").set_value("Equipo 05").run()
    filas = _filas_html(at)
    equipos = [n for n, c, _ in filas if c != "prom"]
    assert len(equipos) == 16
    assert filas[-1][1] == "prom"


def test_ficha_con_condicion_local_cambia_los_corners(fake_db):
    at = _app()
    _selectbox(at, "Equipo a resaltar").set_value("Equipo 05").run()
    antes = _metric_valor(at, ("córners", "favor"))
    _control_condicion(at).set_value("Local").run()
    assert not at.exception
    despues = _metric_valor(at, ("córners", "favor"))
    assert antes != despues


# ---------- pestañas «Tablero comparativo» y «Por mercado» (S24) ----------
def _pestanas(at):
    return [t.label for t in at.tabs]


def _control_con_opciones(at, *opciones):
    for grupo in (at.radio, at.segmented_control, at.selectbox):
        for w in grupo:
            ops = [str(o).strip() for o in (getattr(w, "options", None) or [])]
            if all(o in ops for o in opciones):
                return w
    pytest.fail(f"no hay control con opciones {opciones}")


def test_hay_pestanas_tablero_y_por_mercado(fake_db):
    at = _app()
    assert not at.exception
    assert "Tablero comparativo" in _pestanas(at)
    assert "Por mercado" in _pestanas(at)


def test_por_mercado_tiene_cuatro_subpestanas(fake_db):
    at = _app()
    pestanas = _pestanas(at)
    for nombre in ("Córners", "Tarjetas", "Tiros y eficacia", "Faltas"):
        assert nombre in pestanas, (nombre, pestanas)


def test_corners_por_defecto_linea_9_5(fake_db):
    at = _app()
    etiquetas = [m.label for m in at.metric]
    assert any("más de 9,5" in e for e in etiquetas), etiquetas


def test_control_mercado_por_equipo_cambia_la_linea_a_4_5(fake_db):
    at = _app()
    _control_con_opciones(at, "Partido", "Por equipo").set_value("Por equipo").run()
    assert not at.exception
    etiquetas = [m.label for m in at.metric]
    assert any("más de 4,5" in e for e in etiquetas), etiquetas
    assert not any("más de 9,5" in e for e in etiquetas)


def test_tablero_html_sigue_dentro_de_tablero_comparativo(fake_db):
    at = _app()
    filas = _filas_html(at)
    assert len([n for n, c, _ in filas if c != "prom"]) == 16
    assert filas[-1][1] == "prom"


def test_con_equipo_la_ficha_sigue_sobre_las_pestanas(fake_db):
    at = _app()
    _selectbox(at, "Equipo a resaltar").set_value("Equipo 05").run()
    assert not at.exception
    assert "Ficha de Equipo 05" in _subtitulos(at)
    assert "Por mercado" in _pestanas(at)


# ---------- ficha: goles y forma reciente (S26) ----------
FORMA_COLS = ["Fecha", "Rival", "L/V", "Marcador", "Resultado", "Goles", "Más de 2,5", "Ambos marcan",
              "Córners", "Tarjetas"]


def _partidos_de(fake_db, equipo, condicion=None):
    """Partidos de ``equipo`` en los datos falsos, del más reciente al más antiguo: (fecha, gf, gc, cond)."""
    p = fake_db.tablas["partidos"]
    out = []
    for _, r in p.iterrows():
        if r["local"] == equipo:
            out.append((r["fecha"], int(r["goles_local"]), int(r["goles_visita"]), "L"))
        elif r["visita"] == equipo:
            out.append((r["fecha"], int(r["goles_visita"]), int(r["goles_local"]), "V"))
    if condicion:
        out = [x for x in out if x[3] == condicion]
    return sorted(out, reverse=True)


def _forma_df(at):
    dfs = [d.value for d in at.dataframe if "Resultado" in list(d.value.columns)]
    assert len(dfs) == 1, f"se esperaba una tabla de forma, hay {len(dfs)}"
    return dfs[0]


def _goles_df(at):
    dfs = [d.value for d in at.dataframe
           if "Indicador" in list(d.value.columns) and "Ambos marcan" in list(d.value["Indicador"])]
    assert len(dfs) == 1, f"se esperaba una tabla de goles, hay {len(dfs)}"
    return dfs[0]


def _markdowns(at):
    return [m.value for m in at.markdown]


def _con_equipo(fake_db, equipo="Equipo 05"):
    at = _app()
    _selectbox(at, "Equipo a resaltar").set_value(equipo).run()
    assert not at.exception
    return at


def test_ficha_sin_equipo_no_muestra_goles_ni_forma(fake_db):
    at = _app()
    assert not at.exception
    assert "##### Goles" not in _markdowns(at)
    assert "##### Forma reciente" not in _markdowns(at)
    assert not [d for d in at.dataframe if "Resultado" in list(d.value.columns)]


def test_ficha_conserva_s23_y_agrega_goles_y_forma_al_final(fake_db):
    at = _con_equipo(fake_db)
    secciones = [m for m in _markdowns(at) if m.startswith("##### ")][:6]
    assert secciones == ["##### Córners", "##### Tarjetas", "##### Tiros y eficacia", "##### Faltas",
                         "##### Goles", "##### Forma reciente"]
    # Las 4 métricas de la ficha siguen en su lugar y con los valores de ficha_kpis (S23 no cambia).
    import equipos_stats as eqs
    import datos
    sel = eqs.filtrar_equipos(datos.cargar_equipos(), 2026)
    esperado = [f"{v:.2f}".replace(".", ",") for v in (k["valor"] for k in eqs.ficha_kpis(sel, "Equipo 05"))]
    assert [m.value for m in list(at.metric)[5:9]] == esperado


def test_seccion_goles_tabla_con_los_9_indicadores(fake_db):
    at = _con_equipo(fake_db)
    g = _goles_df(at)
    assert list(g["Indicador"]) == ["Partido >1,5", "Partido >2,5", "Partido >3,5", "Ambos marcan",
                                    "Valla invicta", "Marca (>0,5 propios)", "Propios >1,5",
                                    "Goles a favor", "Goles en contra"]
    assert list(g.columns) == ["Indicador", "Equipo 05", "Liga", "Diferencia", "Histórico"]
    partidos = _partidos_de(fake_db, "Equipo 05")
    sobre = sum(gf + gc > 2.5 for _, gf, gc, _ in partidos) / len(partidos) * 100
    gf_pp = sum(gf for _, gf, _, _ in partidos) / len(partidos)
    fila = g.set_index("Indicador")
    assert fila.loc["Partido >2,5", "Equipo 05"] == f"{sobre:.1f}".replace(".", ",") + " %"
    assert fila.loc["Goles a favor", "Equipo 05"] == f"{gf_pp:.2f}".replace(".", ",")
    assert fila.loc["Partido >2,5", "Histórico"] == "—"  # 2026 es la única temporada de los datos falsos
    assert any("goles" in c and "liga" in c for c in (t.value for t in at.caption))


def test_forma_reciente_por_defecto_ultimos_5(fake_db):
    at = _con_equipo(fake_db)
    control = _control_con_opciones(at, "Últimos 5", "Últimos 10")
    assert control.value == "Últimos 5"
    f = _forma_df(at)
    assert list(f.columns) == FORMA_COLS
    assert len(f) == 5
    partidos = _partidos_de(fake_db, "Equipo 05")[:5]
    assert list(f["Fecha"]) == [pd.Timestamp(d).strftime("%d-%m") for d, _, _, _ in partidos]
    assert list(f["Marcador"]) == [f"{gf}-{gc}" for _, gf, gc, _ in partidos]
    assert list(f["L/V"]) == [c for _, _, _, c in partidos]
    assert list(f["Resultado"]) == ["G" if gf > gc else ("P" if gf < gc else "E") for _, gf, gc, _ in partidos]
    assert list(f["Goles"]) == [gf + gc for _, gf, gc, _ in partidos]
    assert list(f["Más de 2,5"]) == ["✓" if gf + gc > 2.5 else "✗" for _, gf, gc, _ in partidos]
    assert list(f["Ambos marcan"]) == ["✓" if gf and gc else "✗" for _, gf, gc, _ in partidos]
    g = sum(gf > gc for _, gf, gc, _ in partidos)
    e = sum(gf == gc for _, gf, gc, _ in partidos)
    p = sum(gf < gc for _, gf, gc, _ in partidos)
    x = sum(gf + gc > 2.5 for _, gf, gc, _ in partidos)
    y = sum(bool(gf and gc) for _, gf, gc, _ in partidos)
    frase = f"En los últimos 5: {g}G {e}E {p}P · más de 2,5 en {x} · ambos marcan en {y}"
    assert frase in [c.value for c in at.caption]


def test_forma_reciente_ultimos_10(fake_db):
    at = _con_equipo(fake_db)
    _control_con_opciones(at, "Últimos 5", "Últimos 10").set_value("Últimos 10").run()
    assert not at.exception
    f = _forma_df(at)
    assert len(f) == 10
    partidos = _partidos_de(fake_db, "Equipo 05")[:10]
    assert list(f["Marcador"]) == [f"{gf}-{gc}" for _, gf, gc, _ in partidos]
    assert any(c.value.startswith("En los últimos 10: ") for c in at.caption)


def test_forma_y_goles_respetan_la_condicion_local(fake_db):
    at = _con_equipo(fake_db)
    antes = _goles_df(at).set_index("Indicador").loc["Goles a favor", "Equipo 05"]
    _control_condicion(at).set_value("Local").run()
    assert not at.exception
    f = _forma_df(at)
    assert set(f["L/V"]) == {"L"}
    locales = _partidos_de(fake_db, "Equipo 05", "L")
    assert list(f["Marcador"]) == [f"{gf}-{gc}" for _, gf, gc, _ in locales[:5]]
    gf_pp = sum(gf for _, gf, _, _ in locales) / len(locales)
    despues = _goles_df(at).set_index("Indicador").loc["Goles a favor", "Equipo 05"]
    assert despues == f"{gf_pp:.2f}".replace(".", ",")
    assert despues != antes


def test_forma_menos_partidos_que_la_ventana(fake_db):
    at = _con_equipo(fake_db)
    # Jornadas 1 a 3 (24 partidos): Equipo 05 juega pocos, menos que la ventana de 10.
    at.number_input(key="eq_hasta_2026").set_value(3).run()
    _control_con_opciones(at, "Últimos 5", "Últimos 10").set_value("Últimos 10").run()
    assert not at.exception
    f = _forma_df(at)
    p = fake_db.tablas["partidos"].iloc[:24]
    n = int(((p["local"] == "Equipo 05") | (p["visita"] == "Equipo 05")).sum())
    assert 0 < n < 10
    assert len(f) == n
    assert any(c.value.startswith(f"En los últimos {n}: ") for c in at.caption)


def test_forma_corners_sin_dato_se_muestran_vacios(fake_db):
    ultimo = _partidos_de(fake_db, "Equipo 05")[0][0]
    stats = fake_db.tablas["estadisticas_equipo_partido"]
    stats["corners"] = stats["corners"].astype(object)
    stats.loc[stats["fecha"] == ultimo, "corners"] = None
    at = _con_equipo(fake_db)
    f = _forma_df(at)
    assert f["Córners"].iloc[0] == ""
    assert f["Córners"].iloc[1] != ""
    assert f["Tarjetas"].iloc[0] != ""
