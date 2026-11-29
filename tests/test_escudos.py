"""E2c / S15 de odd/tasks/app-estadisticas.md: app/escudos.py.

RED: el módulo aún no existe. Sin red: los escudos se escriben en tmp_path.
El nombre de archivo debe coincidir con el que genera bajar_imagenes.py.
"""
import base64
import csv
import importlib.util
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
PNG_MINIMO = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + b"\x00" * 16


def _cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def escudos():
    return _cargar("escudos_e2c", RAIZ / "app" / "escudos.py")


@pytest.fixture(scope="module")
def bajar():
    return _cargar("bajar_imagenes_e2c", RAIZ / "bajar_imagenes.py")


def _equipos_canonicos():
    with open(RAIZ / "equivalencia_equipos.csv", encoding="utf-8") as f:
        return sorted({fila["nombre"] for fila in csv.DictReader(f) if fila["nombre"].strip()})


# ----------------------------------------------------------------- nombre_archivo

def test_nombre_archivo_ejemplo_u_de_chile(escudos):
    assert escudos.nombre_archivo("U. de Chile") == "u_de_chile.png"


@pytest.mark.parametrize("equipo, esperado", [
    ("Colo-Colo", "colo_colo.png"),
    ("O'Higgins", "ohiggins.png"),
    ("Ñublense", "nublense.png"),
    ("Unión Española", "union_espanola.png"),
    ("Deportes La Serena", "deportes_la_serena.png"),
])
def test_nombre_archivo_sin_tildes_ni_espacios(escudos, equipo, esperado):
    assert escudos.nombre_archivo(equipo) == esperado


def test_nombre_archivo_coincide_con_bajar_imagenes_para_todo_el_catalogo(escudos, bajar):
    equipos = _equipos_canonicos()
    assert len(equipos) > 0
    for equipo in equipos:
        assert escudos.nombre_archivo(equipo) == bajar.archivo(equipo) + ".png", equipo


# ----------------------------------------------------------------- ruta

def test_ruta_devuelve_path_si_el_escudo_existe(escudos, tmp_path):
    (tmp_path / "u_de_chile.png").write_bytes(PNG_MINIMO)
    r = escudos.ruta("U. de Chile", tmp_path)
    assert isinstance(r, Path)
    assert r == tmp_path / "u_de_chile.png"
    assert r.exists()


def test_ruta_none_si_falta_el_escudo(escudos, tmp_path):
    assert escudos.ruta("U. de Chile", tmp_path) is None


def test_ruta_no_confunde_equipos(escudos, tmp_path):
    (tmp_path / "colo_colo.png").write_bytes(PNG_MINIMO)
    assert escudos.ruta("U. de Chile", tmp_path) is None
    assert escudos.ruta("Colo-Colo", tmp_path) == tmp_path / "colo_colo.png"


def test_ruta_carpeta_por_defecto_es_escudos_del_repo(escudos):
    # Sin carpeta debe mirar en <repo>/escudos/. No escribimos en el repo:
    # si el archivo existe, la ruta debe ser esa; si no, None.
    r = escudos.ruta("U. de Chile")
    assert r is None or r == RAIZ / "escudos" / "u_de_chile.png"


# ----------------------------------------------------------------- data_uri

def test_data_uri_codifica_el_png_en_base64(escudos, tmp_path):
    (tmp_path / "u_de_chile.png").write_bytes(PNG_MINIMO)
    uri = escudos.data_uri("U. de Chile", tmp_path)
    esperado = "data:image/png;base64," + base64.b64encode(PNG_MINIMO).decode("ascii")
    assert uri == esperado


def test_data_uri_none_si_falta_el_escudo(escudos, tmp_path):
    assert escudos.data_uri("U. de Chile", tmp_path) is None


def test_data_uri_ida_y_vuelta_recupera_los_bytes(escudos, tmp_path):
    (tmp_path / "ohiggins.png").write_bytes(PNG_MINIMO)
    uri = escudos.data_uri("O'Higgins", tmp_path)
    prefijo, _, codigo = uri.partition(",")
    assert prefijo == "data:image/png;base64"
    assert base64.b64decode(codigo) == PNG_MINIMO
