"""E14: métricas de X (metricas_x.py), cálculos del panel (app/x_stats.py) y página «Rendimiento en X»."""
import sys
import types
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parent.parent
for ruta in (RAIZ / "app", RAIZ):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))

import metricas_x as mx  # noqa: E402
import x_stats as xs  # noqa: E402


@pytest.mark.parametrize("aria,esperado", [
    ("1 reply, 13 views", {"vistas": 13, "respuestas": 1, "reposts": 0, "likes": 0, "guardados": 0}),
    ("3 replies, 2 reposts, 14 likes, 1 bookmark, 1,234 views",
     {"vistas": 1234, "respuestas": 3, "reposts": 2, "likes": 14, "guardados": 1}),
    ("", {"vistas": 0, "respuestas": 0, "reposts": 0, "likes": 0, "guardados": 0}),
])
def test_leer_metricas(aria, esperado):
    assert mx.leer_metricas(aria) == esperado


SERIES = {"chile": {"Lunes": {"posts": ["La J29 dejó 29 goles en 8 partidos #CampeonatoNacional", "Resumen de la J29"]}},
          "ligas": {"Lunes": {"tema": "Fin de semana en Europa", "posts": ["Paderborn 8-1 Schalke 04. #Bundesliga"]}}}


def _lectura():
    return {"seguidores": 3, "siguiendo": 18, "posts_total": 22, "posts": [
        {"id": "1", "fecha": "2026-11-30T13:00:09Z", "texto": "La J29 dejó 29 goles en 8 partidos #CampeonatoNacional",
         "fotos": 1, "metr": "1 reply, 50 views"},
        {"id": "2", "fecha": "2026-11-30T13:00:10Z", "texto": "Resumen de la J29", "fotos": 0, "metr": "1 reply, 29 views"},
        {"id": "3", "fecha": "2026-11-30T18:08:14Z", "texto": "Final de infarto abajo", "fotos": 0, "metr": "20 views"},
        {"id": "4", "fecha": "2026-11-30T23:02:10Z", "texto": "Paderborn 8-1 Schalke 04. #Bundesliga", "fotos": 2,
         "metr": "2 likes, 13 views"},
        {"id": "5", "fecha": "2026-02-18T01:30:42Z", "texto": "Me pasa lo mismo", "fotos": 0, "metr": "50 views"},
    ]}


def test_tablas_clasifica_y_mide():
    com = mx.ids_comentarios("| [x](https://x.com/sense_char/status/3) |")
    posts, metr, cuenta = mx.tablas(_lectura(), mx.catalogo(SERIES), com, hoy=date(2026, 12, 1))
    p = posts.set_index("post_id")
    assert (p.loc["1", "tipo"], p.loc["1", "serie"], p.loc["1", "posicion"]) == ("post", "chile", 0)
    assert (p.loc["2", "tipo"], p.loc["2", "posicion"]) == ("hilo", 1)
    assert p.loc["3", "tipo"] == "comentario"
    assert (p.loc["4", "serie"], p.loc["4", "tema"], p.loc["4", "imagenes"], p.loc["4", "hashtags"]) == \
        ("ligas", "Fin de semana en Europa", 2, 1)
    assert p.loc["5", "tipo"] == "otro"
    # Sin Int64 la columna es float y Supabase rechaza «0.0» en un entero (E14).
    assert str(posts["posicion"].dtype) == "Int64" and p.loc["3", "posicion"] is pd.NA
    assert metr.set_index("post_id").loc["4", "likes"] == 2 and set(metr["medido"]) == {"2026-12-01"}
    assert cuenta.iloc[0]["seguidores"] == 3


def _df():
    posts, metr, cuenta = mx.tablas(_lectura(), mx.catalogo(SERIES), {"3"}, hoy=date(2026, 12, 1))
    metr2 = metr.copy()
    metr2["medido"] = "2026-12-02"
    metr2["vistas"] = metr2["vistas"] + 10
    return xs.preparar(posts, pd.concat([metr, metr2])), cuenta


def test_ultima_kpis_y_vistas_por_dia():
    df, cuenta = _df()
    u = xs.ultima(df)
    assert len(u) == 5 and set(u["medido"]) == {date(2026, 12, 2)}
    k = xs.kpis(df, cuenta)
    assert k["vistas"] == 50 + 29 + 20 + 13 + 50 + 50 and k["comentarios"] == 1 and k["seguidores"] == 3
    vd = xs.vistas_por_dia(df)
    assert list(vd["vistas_nuevas"]) == [162, 50]


def test_caida_en_hilo_y_comparar():
    df, _ = _df()
    ca = xs.caida_en_hilo(df)
    assert list(ca["posicion"]) == [0, 1]
    assert ca.loc[ca["posicion"] == 1, "pct_del_primero"].iloc[0] == pytest.approx(39 / ((60 + 23) / 2) * 100)
    c = xs.comparar(df, "tipo")
    assert c.set_index("tipo").loc["comentario", "n"] == 1 and c["muestra_chica"].all()
    assert len(xs.aprendizajes(df)) >= 3


def test_aprendizajes_avisa_muestra_chica_y_singular():
    df, _ = _df()
    frases = xs.aprendizajes(df)
    caida = next(f for f in frases if f.startswith("El primer post"))
    # 2 hilos propios en los datos de prueba: la frase lo dice y avisa la muestra chica.
    assert "2 hilos, 3 posts" in caida and caida.endswith("Muestra chica.")
    assert "veces más" in caida and "," in caida.split(" veces")[0]
    assert not any(" 1 interacciones" in f for f in frases)


def test_vacio():
    assert xs.aprendizajes(xs.preparar(pd.DataFrame(), pd.DataFrame())) == ["Todavía no hay mediciones."]


@pytest.fixture
def fake_db(monkeypatch):
    posts, metr, cuenta = mx.tablas(_lectura(), mx.catalogo(SERIES), {"3"}, hoy=date(2026, 12, 1))
    tablas = {"posts_x": posts, "metricas_x": metr, "cuenta_x": cuenta}
    m = types.ModuleType("db_supabase")
    m.leer = lambda tabla, orden=None, columnas="*", **f: tablas[tabla].copy()
    monkeypatch.setitem(sys.modules, "db_supabase", m)
    for n in ("datos", "x_stats", "graficos"):
        monkeypatch.delitem(sys.modules, n, raising=False)
    st.cache_data.clear()
    yield m
    st.cache_data.clear()


def test_pagina_x(fake_db):
    at = AppTest.from_file(str(RAIZ / "app" / "pagina_x.py"), default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    assert at.title[0].value == "Rendimiento en X"
    assert len(at.metric) == 5 and at.metric[0].value == "3"
    assert any("primer post" in m.value.lower() for m in at.markdown)
