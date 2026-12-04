"""Sitio estático: una cuota de mercado por mercado en la previa, con la casa que la da (Pinnacle o bet365).

Datos falsos (``sitio.datos.datos_falsos``); la tabla ``cuotas_ml`` se inyecta a mano. Sin red ni Supabase.
"""
import sys
from pathlib import Path

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from sitio import datos as sd  # noqa: E402
from sitio import generar as gen  # noqa: E402

from test_sitio import AHORA, BASE, leer  # noqa: E402


def _cuotas_para(local, visita, fecha):
    """Pinnacle y bet365 para goles (2.5); bet365 solo para córners (9.5), como en la realidad."""
    base = {"liga": "CHI", "temporada": 2026, "fecha": fecha, "local": local, "visita": visita,
            "obtenido": "2026-12-02T10:00:00+00:00", "actualizado": "2026-12-02T12:00:00+00:00", "linea": None}
    filas = [
        {**base, "mercado": "goles_mas_2.5", "casa": "bet365", "cuota": 1.95, "linea": 2.5,
         "prob_implicita": 1 / 1.95, "prob_sin_margen": 0.50},
        {**base, "mercado": "goles_mas_2.5", "casa": "pinnacle", "cuota": 1.85, "linea": 2.5,
         "prob_implicita": 1 / 1.85, "prob_sin_margen": 0.52},
        # una foto anterior de Pinnacle del mismo mercado: no debe ganar
        {**base, "mercado": "goles_mas_2.5", "casa": "pinnacle", "cuota": 1.40, "linea": 2.5,
         "prob_implicita": 1 / 1.40, "prob_sin_margen": 0.70,
         "actualizado": "2026-12-01T09:00:00+00:00", "obtenido": "2026-12-01T09:00:00+00:00"},
        {**base, "mercado": "corners_mas_9.5", "casa": "bet365", "cuota": 1.70, "linea": 9.5,
         "prob_implicita": 1 / 1.70, "prob_sin_margen": 0.56},
    ]
    return pd.DataFrame(filas)


@pytest.fixture(scope="module")
def sitio_dos_casas(tmp_path_factory):
    datos = sd.datos_falsos(AHORA)
    futura = next(p for p in gen.generar(tmp_path_factory.mktemp("base"), BASE, datos, goatcounter="")
                  if p.tipo == "previa" and not p.contexto["jugado"] and p.contexto.get("titular"))
    fecha = pd.Timestamp(futura.contexto["dia"]).tz_localize(None).normalize() \
        if pd.Timestamp(futura.contexto["dia"]).tzinfo is None \
        else pd.Timestamp(futura.contexto["dia"]).tz_convert("America/Santiago").tz_localize(None).normalize()
    datos.cuotas = sd._cuotas(_cuotas_para(futura.contexto["local"], futura.contexto["visita"],
                                           fecha.strftime("%Y-%m-%d")))
    salida = tmp_path_factory.mktemp("sitio_cuotas")
    paginas = gen.generar(salida, BASE, datos, goatcounter="")
    pagina = next(p for p in paginas if p.ruta == futura.ruta)
    return salida, pagina


def test_previa_muestra_una_cuota_por_mercado_con_su_casa(sitio_dos_casas):
    _, p = sitio_dos_casas
    filas = p.contexto["filas"]
    goles = filas["goles_mas_2.5"]
    assert goles["cuota_mercado"] == pytest.approx(1.85) and goles["cuota_mercado_casa"] == "Pinnacle"
    corners = filas["corners_mas_9.5"]
    assert corners["cuota_mercado"] == pytest.approx(1.70) and corners["cuota_mercado_casa"] == "Bet365"
    assert filas["ambos_marcan"]["cuota_mercado"] is None and filas["ambos_marcan"]["cuota_mercado_casa"] is None
    assert p.contexto["hay_cuota_mercado"] is True


def test_previa_html_nombra_la_casa_y_la_leyenda_no_asume_una_sola(sitio_dos_casas):
    salida, p = sitio_dos_casas
    html, _ = leer(salida, p.ruta)
    assert "1,85 <small>(Pinnacle)</small>" in html and "1,70 <small>(Bet365)</small>" in html
    assert "1,40 <small>" not in html              # la foto vieja de Pinnacle no se muestra
    assert "la más alta" not in html
    assert "de Pinnacle o, si Pinnacle no tiene ese mercado, de bet365" in html


def test_previa_sin_cuotas_no_muestra_columna_ni_casa(tmp_path):
    paginas = gen.generar(tmp_path, BASE, sd.datos_falsos(AHORA), goatcounter="")
    p = next(p for p in paginas if p.tipo == "previa" and not p.contexto["jugado"] and p.contexto.get("titular"))
    html, _ = leer(tmp_path, p.ruta)
    assert p.contexto["hay_cuota_mercado"] is False
    assert "Cuota mercado" not in html and "(Pinnacle)" not in html and "(Bet365)" not in html


def test_previa_muestra_prob_sin_margen_y_diferencia(sitio_dos_casas):
    _, p = sitio_dos_casas
    goles = p.contexto["filas"]["goles_mas_2.5"]
    assert goles["prob_mercado"] == pytest.approx(0.52) and goles["prob_mercado_txt"] == "52\u00a0%"
    assert goles["diferencia_pp"] == pytest.approx(goles["prob"] * 100 - 52)
    assert p.contexto["filas"]["ambos_marcan"]["prob_mercado"] is None


def test_previa_html_muestra_la_casa_en_30_segundos_y_la_hora(sitio_dos_casas):
    salida, p = sitio_dos_casas
    html, _ = leer(salida, p.ruta)
    assert "52\u00a0% sin margen" in html
    assert 'class="k-casa">Pinnacle: cuota 1,85 (52\u00a0% sin margen).' in html  # tarjeta de goles
    assert "vía OddsPapi, actualizadas 02-12-2026 09:00" in html
    assert "no es una recomendación de apuesta" in html


def test_previa_sin_cuotas_no_muestra_la_casa_en_30_segundos(tmp_path):
    paginas = gen.generar(tmp_path, BASE, sd.datos_falsos(AHORA), goatcounter="")
    p = next(p for p in paginas if p.tipo == "previa" and not p.contexto["jugado"] and p.contexto.get("titular"))
    html, _ = leer(tmp_path, p.ruta)
    assert "k-casa" not in html and "% sin margen" not in html and "OddsPapi" not in html
