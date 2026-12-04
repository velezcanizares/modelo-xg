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


# ---------------------------------------------------------------- archivo de cuotas (migración 008)
from sitio import paginas_nuevas as pn  # noqa: E402


@pytest.fixture(scope="module")
def sitio_archivo(tmp_path_factory):
    salida = tmp_path_factory.mktemp("sitio_archivo")
    datos = sd.datos_falsos(AHORA)
    paginas = gen.generar(salida, BASE, datos, goatcounter="")
    return salida, datos, paginas


def test_datos_falsos_traen_cuotas_archivadas(sitio_archivo):
    _, d, _ = sitio_archivo
    assert len(d.cuotas_archivo) > 0
    assert d.cuotas_archivo["prob_sin_margen"].isna().any()  # bet365 en tarjetas: sin margen no se puede quitar


def test_previa_jugada_muestra_la_ultima_cuota_archivada(sitio_archivo):
    salida, d, paginas = sitio_archivo
    archivadas = {(pd.Timestamp(f).normalize(), l, v) for f, l, v in
                  zip(d.cuotas_archivo["fecha"], d.cuotas_archivo["local"], d.cuotas_archivo["visita"])}
    p = next(p for p in paginas if p.tipo == "previa" and p.contexto["jugado"] and p.contexto["con_pronostico"]
             and p.contexto["hay_cuota_mercado"])
    assert any(l == p.contexto["local"] and v == p.contexto["visita"] for _, l, v in archivadas)
    assert p.contexto["filas"]["goles_mas_2.5"]["cuota_mercado_casa"] == "Pinnacle"
    html, _ = leer(salida, p.ruta)
    assert "la última que guardamos antes del partido" in html and "Se cumplió" in html


def test_historial_compara_modelo_y_casa_con_muestra_chica(sitio_archivo):
    salida, d, _ = sitio_archivo
    ca = pn.modelo_vs_casa(d)
    assert ca is not None and ca["muestra_chica"] and ca["n_partidos"] < pn.MUESTRA_MINIMA_CASA
    assert [f["nombre"] for f in ca["filas"]] == ["Córners", "Goles"]  # tarjetas sin prob. sin margen: no cuentan
    assert ca["total"]["n"] == sum(f["n"] for f in ca["filas"])
    html, _ = leer(salida, "historial/")
    assert "Modelo vs. casa de apuestas" in html and "Muestra chica" in html
    assert "no una recomendación de apuesta" in html
    assert "Pinnacle: " in html  # bajo «Dijimos», lo que decía la casa


def test_brier_y_veredicto_a_mano():
    pares = [{"partido": (i,), "obj": "goles", "p": 0.8, "q": 0.6, "y": 1.0, "casa": "Pinnacle"} for i in range(40)]
    r = pn._resumen_casa("Goles", pares)
    assert r["brier_modelo"] == pytest.approx(0.04) and r["brier_casa"] == pytest.approx(0.16)
    assert r["gana"] == "modelo" and r["mas_cerca"] == 40


def test_historial_sin_cuotas_archivadas_no_muestra_la_seccion(tmp_path):
    d = sd.datos_falsos(AHORA)
    d.cuotas_archivo = pd.DataFrame()
    assert pn.modelo_vs_casa(d) is None
    gen.generar(tmp_path, BASE, d, goatcounter="")
    html, _ = leer(tmp_path, "historial/")
    assert "Modelo vs. casa" not in html and "lo que decía la casa" not in html
