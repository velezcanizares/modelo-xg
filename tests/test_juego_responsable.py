"""Aviso de juego responsable (``app/juego_responsable.py``): texto, render y barra lateral en cada página.

Las pruebas de cada página (Pronósticos y Previa) están en sus archivos de prueba; aquí, la función y la app.
"""
from pathlib import Path

from streamlit.testing.v1 import AppTest
from test_app_actualizar import _app, fake_db  # noqa: F401 - fixture reutilizada

import juego_responsable  # noqa: E402  (app/ está en sys.path por test_app_actualizar)

RAIZ = Path(__file__).resolve().parent.parent


def test_el_texto_es_sobrio_y_cubre_mayoria_de_edad_y_ayuda():
    t = juego_responsable.TEXTO
    assert t.startswith("**Juego responsable.**")
    assert "No son garantías ni recomendaciones de apuesta" in t
    assert "solo un modelo estadístico" in t and "ni predice el futuro" in t
    assert juego_responsable.TEXTO_CORTO == "Solo un modelo estadístico: no predice el futuro. Juega responsablemente · +18"
    assert "mayor de 18 años" in t and "dinero que puedas perder" in t and "pide ayuda" in t


def test_la_funcion_muestra_el_texto_como_caption_en_la_pagina():
    script = (
        "import sys\n"
        f"sys.path.insert(0, {str(RAIZ / 'app')!r})\n"
        "import juego_responsable\n"
        "juego_responsable.aviso()\n"
    )
    at = AppTest.from_string(script, default_timeout=30).run()
    assert not at.exception, at.exception
    assert [c.value for c in at.caption] == [juego_responsable.TEXTO]


def test_la_funcion_acepta_otro_destino_como_la_barra_lateral():
    script = (
        "import sys\n"
        f"sys.path.insert(0, {str(RAIZ / 'app')!r})\n"
        "import streamlit as st\n"
        "import juego_responsable\n"
        "juego_responsable.aviso(st.sidebar)\n"
    )
    at = AppTest.from_string(script, default_timeout=30).run()
    assert not at.exception, at.exception
    assert [c.value for c in at.sidebar.caption] == [juego_responsable.TEXTO]
    assert len(at.main.caption) == 0, "no debe quedar en el área principal"


def test_el_aviso_esta_en_la_barra_lateral_de_todas_las_paginas(fake_db):
    at = _app()
    assert juego_responsable.TEXTO in [c.value for c in at.sidebar.caption]
    for pagina in ("pagina_equipos.py", "pagina_pronosticos.py", "pagina_previa.py"):
        at.switch_page(pagina).run()
        assert juego_responsable.TEXTO in [c.value for c in at.sidebar.caption], pagina
