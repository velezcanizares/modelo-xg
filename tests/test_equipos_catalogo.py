"""S3 y S4 de odd/tasks/homologacion-equipos.md (T1)."""
import csv

import pandas as pd
import pytest

# Pares tomados de armar_base_chile.EQUIVALENCIA (estado actual de los archivos)
PARES_ARMAR = {
    "Antofagasta": "Antofagasta",
    "Audax Italiano": "Audax Italiano",
    "CD Huachipato": "Huachipato",
    "CD Magallanes": "Magallanes",
    "CD Palestino": "Palestino",
    "CD Universidad De Concepcion": "U. de Concepción",
    "Cd Cobreloa": "Cobreloa",
    "Club De Deportes Nublense": "Ñublense",
    "Cobresal": "Cobresal",
    "Colo Colo": "Colo-Colo",
    "Coquimbo Unido": "Coquimbo Unido",
    "Deportes Copiapo Sa": "Deportes Copiapó",
    "Deportes Iquique": "Deportes Iquique",
    "Deportes Limache": "Deportes Limache",
    "Deportes Melipilla": "Deportes Melipilla",
    "Everton": "Everton",
    "La Serena": "Deportes La Serena",
    "Ohiggins": "O'Higgins",
    "Provincial Curico Unido": "Curicó Unido",
    "Santiago Wanderers": "Santiago Wanderers",
    "Union Espanola": "Unión Española",
    "Union La Calera": "Unión La Calera",
    "Universidad Católica": "U. Católica",
    "Universidad de Chile": "U. de Chile",
}

# Pares tomados de completar_base_chile.EQUIVALENCIA_EXTRA (estado actual)
PARES_EXTRA = {
    "Colo Colo": "Colo-Colo",
    "Universidad Catolica": "U. Católica",
    "Universidad de Chile": "U. de Chile",
    "Universidad de Concepcion": "U. de Concepción",
    "Nublense": "Ñublense",
    "O'Higgins": "O'Higgins",
    "Huachipato": "Huachipato",
    "Palestino": "Palestino",
    "Cobreloa": "Cobreloa",
    "Magallanes": "Magallanes",
    "Deportes Copiapo": "Deportes Copiapó",
    "Copiapo": "Deportes Copiapó",
    "Deportes La Serena": "Deportes La Serena",
    "Curico Unido": "Curicó Unido",
    "Union Espanola": "Unión Española",
    "Union La Calera": "Unión La Calera",
    "Limache": "Deportes Limache",
    "Iquique": "Deportes Iquique",
    "Univ. de Chile": "U. de Chile",
    "U Concepción": "U. de Concepción",
    "CD Limache": "Deportes Limache",
    "D. Concepción": "Deportes Concepción",
    "Deportes Concepción": "Deportes Concepción",
    "Dep. Copiapó": "Deportes Copiapó",
}

# Nombres canónicos: valores de ambos diccionarios más Deportes Concepción
CANONICOS = {
    "Antofagasta", "Audax Italiano", "Huachipato", "Magallanes", "Palestino",
    "U. de Concepción", "Cobreloa", "Ñublense", "Cobresal", "Colo-Colo",
    "Coquimbo Unido", "Deportes Copiapó", "Deportes Iquique", "Deportes Limache",
    "Deportes Melipilla", "Everton", "Deportes La Serena", "O'Higgins",
    "Curicó Unido", "Santiago Wanderers", "Unión Española", "Unión La Calera",
    "U. Católica", "U. de Chile", "Deportes Concepción",
}

# S7: los 11 nombres crudos y su canónico
CRUDOS = {
    "CD Limache": "Deportes Limache",
    "D. Concepción": "Deportes Concepción",
    "Dep. Copiapó": "Deportes Copiapó",
    "Deportes Concepción": "Deportes Concepción",
    "Iquique": "Deportes Iquique",
    "La Serena": "Deportes La Serena",
    "U Concepción": "U. de Concepción",
    "Univ. de Chile": "U. de Chile",
    "Universidad Católica": "U. Católica",
    "Universidad de Chile": "U. de Chile",
    "Universidad de Concepción": "U. de Concepción",
}


def leer_semilla(ruta):
    with open(ruta, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# ---------- S3: cargar_equivalencias ----------

def test_csv_tiene_cabecera_exacta(ruta_semilla):
    with open(ruta_semilla, encoding="utf-8", newline="") as f:
        assert next(csv.reader(f)) == ["nombre_fuente", "nombre"]


def test_cargar_csv_devuelve_dict_de_la_semilla(eq, ruta_semilla, fake_db):
    resultado = eq.cargar_equivalencias(origen="csv")
    esperado = {f["nombre_fuente"]: f["nombre"] for f in leer_semilla(ruta_semilla)}
    assert isinstance(resultado, dict)
    assert resultado == esperado


def test_cargar_csv_no_consulta_la_base(eq, fake_db):
    eq.cargar_equivalencias(origen="csv")
    assert fake_db.llamadas == []


def test_cargar_base_lee_tabla_equivalencia_equipos(eq, fake_db):
    fake_db.filas = pd.DataFrame({
        "nombre_fuente": ["Iquique", "U Concepción"],
        "nombre": ["Deportes Iquique", "U. de Concepción"],
    })
    resultado = eq.cargar_equivalencias(origen="base")
    assert fake_db.llamadas == ["equivalencia_equipos"]
    assert resultado == {"Iquique": "Deportes Iquique", "U Concepción": "U. de Concepción"}


# ---------- S3: la semilla contiene todo lo anterior ----------

def test_semilla_contiene_todas_las_claves_de_armar(ruta_semilla):
    semilla = {f["nombre_fuente"]: f["nombre"] for f in leer_semilla(ruta_semilla)}
    for fuente, nombre in PARES_ARMAR.items():
        assert semilla.get(fuente) == nombre, fuente


def test_semilla_contiene_todas_las_claves_de_completar(ruta_semilla):
    semilla = {f["nombre_fuente"]: f["nombre"] for f in leer_semilla(ruta_semilla)}
    for fuente, nombre in PARES_EXTRA.items():
        assert semilla.get(fuente) == nombre, fuente


def test_semilla_tiene_autoreferencia_para_cada_canonico(ruta_semilla):
    semilla = {f["nombre_fuente"]: f["nombre"] for f in leer_semilla(ruta_semilla)}
    for canonico in CANONICOS:
        assert semilla.get(canonico) == canonico, canonico


def test_semilla_incluye_deportes_concepcion(ruta_semilla):
    semilla = {f["nombre_fuente"]: f["nombre"] for f in leer_semilla(ruta_semilla)}
    assert semilla.get("Deportes Concepción") == "Deportes Concepción"


def test_semilla_solo_mapea_a_canonicos(ruta_semilla):
    for fila in leer_semilla(ruta_semilla):
        assert fila["nombre"] in CANONICOS, fila


# ---------- S3: normalizar ----------

@pytest.mark.parametrize("crudo, canonico", sorted(CRUDOS.items()))
def test_normalizar_los_11_nombres_crudos(eq, ruta_semilla, crudo, canonico):
    equivalencias = eq.cargar_equivalencias(origen="csv")
    assert eq.normalizar(crudo, equivalencias) == canonico


def test_normalizar_ignora_tildes_mayusculas_y_espacios(eq, ruta_semilla):
    equivalencias = eq.cargar_equivalencias(origen="csv")
    assert eq.normalizar("  UNIVERSIDAD CATOLICA ", equivalencias) == "U. Católica"
    assert eq.normalizar("universidad de concepcion", equivalencias) == "U. de Concepción"
    assert eq.normalizar("\tdep. copiapo ", equivalencias) == "Deportes Copiapó"


def test_normalizar_desconocido_devuelve_none(eq):
    assert eq.normalizar("Equipo Inventado", {"Iquique": "Deportes Iquique"}) is None


def test_normalizar_usa_el_dict_recibido(eq):
    assert eq.normalizar("Alias X", {"Alias X": "Canónico X"}) == "Canónico X"


# ---------- S3/S4: homologar ----------

def test_homologar_reemplaza_columnas(eq, ruta_semilla):
    equivalencias = eq.cargar_equivalencias(origen="csv")
    df = pd.DataFrame({"local": ["CD Limache", "Iquique"], "visita": ["U Concepción", "Univ. de Chile"],
                       "goles": [1, 2]})
    salida = eq.homologar(df, ["local", "visita"], equivalencias)
    assert list(salida["local"]) == ["Deportes Limache", "Deportes Iquique"]
    assert list(salida["visita"]) == ["U. de Concepción", "U. de Chile"]
    assert list(salida["goles"]) == [1, 2]


def test_homologar_no_modifica_el_df_de_entrada(eq, ruta_semilla):
    equivalencias = eq.cargar_equivalencias(origen="csv")
    df = pd.DataFrame({"local": ["CD Limache"], "visita": ["Iquique"]})
    copia = df.copy()
    eq.homologar(df, ["local", "visita"], equivalencias)
    pd.testing.assert_frame_equal(df, copia)


def test_homologar_nombre_desconocido_lanza_excepcion_con_mensaje_exacto(eq, ruta_semilla):
    equivalencias = eq.cargar_equivalencias(origen="csv")
    df = pd.DataFrame({"local": ["Equipo Y", "Iquique"], "visita": ["Equipo X", "Equipo Y"]})
    with pytest.raises(eq.EquipoSinEquivalencia) as info:
        eq.homologar(df, ["local", "visita"], equivalencias)
    assert str(info.value) == "Equipos sin equivalencia: ['Equipo X', 'Equipo Y']"


def test_homologar_con_desconocido_deja_df_intacto(eq, ruta_semilla):
    equivalencias = eq.cargar_equivalencias(origen="csv")
    df = pd.DataFrame({"local": ["CD Limache", "Equipo X"], "visita": ["Iquique", "Iquique"]})
    copia = df.copy()
    with pytest.raises(eq.EquipoSinEquivalencia):
        eq.homologar(df, ["local", "visita"], equivalencias)
    pd.testing.assert_frame_equal(df, copia)


def test_excepcion_es_subclase_de_exception_no_systemexit(eq):
    assert issubclass(eq.EquipoSinEquivalencia, Exception)
    assert not issubclass(eq.EquipoSinEquivalencia, SystemExit)


# ---------- S3: sin diccionarios duplicados ni sobrescritura de la semilla ----------

def test_armar_no_define_diccionario_equivalencia():
    import armar_base_chile
    assert not hasattr(armar_base_chile, "EQUIVALENCIA")


def test_completar_no_define_diccionario_extra():
    import completar_base_chile
    assert not hasattr(completar_base_chile, "EQUIVALENCIA_EXTRA")


def test_armar_no_escribe_la_semilla():
    from pathlib import Path
    fuente = (Path(__file__).resolve().parent.parent / "armar_base_chile.py").read_text(encoding="utf-8")
    assert "equivalencia_equipos.csv" not in fuente


# ---------- S4: completar_base_chile.normalizar_partidos ----------

def test_normalizar_partidos_desconocido_lanza_equipo_sin_equivalencia(eq, ruta_semilla, fake_db):
    import completar_base_chile
    nuevos = pd.DataFrame({
        "fecha": pd.to_datetime(["2024-03-01"]),
        "local": ["Equipo Inventado"],
        "visita": ["Iquique"],
        "goles_local": [1],
        "goles_visita": [0],
    })
    with pytest.raises(eq.EquipoSinEquivalencia) as info:
        completar_base_chile.normalizar_partidos(nuevos)
    assert str(info.value) == "Equipos sin equivalencia: ['Equipo Inventado']"
