"""Links a X y LinkedIn arriba de cada página, al centro, con ícono y texto (app/app.py)."""
from test_app_actualizar import _app, fake_db  # noqa: F401 - fixture reutilizada

X = "https://x.com/sense_char"
LINKEDIN = "https://www.linkedin.com/in/mariovelez1995/"


def _redes(at):
    return [m.value for m in at.main.markdown if X in m.value or LINKEDIN in m.value]


def test_links_de_x_y_linkedin_arriba_al_centro_con_icono_y_texto(fake_db):
    at = _app()
    redes = _redes(at)
    assert len(redes) == 1
    html = redes[0]
    assert f'href="{X}"' in html and f'href="{LINKEDIN}"' in html
    assert html.count('target="_blank"') == 2 and html.count('rel="noopener noreferrer"') == 2
    assert html.count("<svg") == 2
    assert ">X</span>" in html and ">LinkedIn</span>" in html
    assert "justify-content:center" in html
    assert at.main.markdown[0].value == html, "va arriba de todo el contenido de la página"


def test_los_links_estan_en_todas_las_paginas(fake_db):
    at = _app()
    for pagina in ("pagina_equipos.py", "pagina_jugadores.py", "pagina_pronosticos.py"):
        at.switch_page(pagina).run()
        assert len(_redes(at)) == 1, pagina
