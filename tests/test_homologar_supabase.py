"""S6 y S7 de odd/tasks/homologacion-equipos.md (T3): migración homologar_supabase.py, sin red.

La base se inyecta como módulo falso en sys.modules (tablas en memoria, dict tabla -> DataFrame).
Cada llamada queda registrada; las pruebas miran el registro y el contenido de las tablas falsas.
"""
import importlib
import re
import sys
import types
from pathlib import Path

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parent.parent
SEMILLA = RAIZ / "equivalencia_equipos.csv"
DB_REAL = RAIZ / "supabase" / "db_supabase.py"

# Los 11 nombres crudos de S7 y su canónico esperado (escrito a mano)
ESPERADO = {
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

PLAN_COLS = ["tabla", "columna", "crudo", "canonico", "filas"]
RE_BACKUP = re.compile(r"^\d{8}-\d{6}$")


def _semilla():
    return pd.read_csv(SEMILLA, encoding="utf-8")


def _equivalencias():
    s = _semilla()
    return dict(zip(s["nombre_fuente"], s["nombre"]))


def _datos_iniciales():
    """Tablas con nombres crudos repartidos en fbref_calendario y jugadores_partido (S7)."""
    return {
        "partidos": pd.DataFrame({
            "local": ["Universidad de Chile", "Deportes Limache"],
            "visita": ["Iquique", "U. de Concepción"],
        }),
        "fbref_calendario": pd.DataFrame({
            "local": ["CD Limache", "Dep. Copiapó", "Univ. de Chile", "U. de Chile"],
            "visita": ["Universidad Católica", "Iquique", "Deportes Concepción", "Deportes Limache"],
        }),
        "jugadores_partido": pd.DataFrame({
            "local": ["D. Concepción", "La Serena", "Universidad de Concepción", "Universidad de Chile"],
            "visita": ["Deportes Concepción", "U Concepción", "Deportes Iquique", "U. de Chile"],
            "equipo": ["D. Concepción", "Universidad de Chile", "La Serena", "U Concepción"],
        }),
        "clima_partidos": pd.DataFrame({"local": ["Iquique"], "visita": ["U. de Chile"]}),
        "pronosticos_backtest": pd.DataFrame({"local": ["CD Limache"],
                                              "visita": ["Universidad de Chile"]}),
        "estadio_habitual": pd.DataFrame({"equipo": ["Dep. Copiapó", "Universidad Católica"]}),
    }


class Ent:
    """Entorno de una prueba: base falsa instalada, script importado, respaldos en tmp_path."""

    def __init__(self, db, script, tmp):
        self.db, self.script, self.tmp = db, script, tmp

    def main(self, argv):
        return self.script.main(argv)

    def ops(self):
        return [c for c in self.db.llamadas if c[0] in ("subir", "actualizar")]


def _montar(monkeypatch, tmp_path, tablas=None, configurado=True, noop=False, lanzar=None):
    tablas = _datos_iniciales() if tablas is None else tablas
    for nombre in ("partidos", "fbref_calendario", "jugadores_partido", "eventos_partido",
                   "estadisticas_equipo_partido"):  # migración 002: las filas existentes son de Chile
        if nombre in tablas and "liga" not in tablas[nombre]:
            tablas[nombre] = tablas[nombre].assign(liga="CHI")
    db = types.ModuleType("db_supabase")
    db.tablas = tablas
    db.llamadas = []
    db.respaldos = tmp_path / "respaldos"

    def configurado_():
        db.llamadas.append(("configurado",))
        return configurado

    def leer(tabla, orden=None, **filtros):
        db.llamadas.append(("leer", tabla))
        if tabla not in db.tablas:
            raise Exception(f'relation "public.{tabla}" does not exist')
        df = db.tablas[tabla].copy()
        for col, val in filtros.items():
            df = df[df[col] == val]
        return df

    def subir(tabla, df, conflicto=None, lote=500):
        hay_respaldo = db.respaldos.exists() and any(db.respaldos.glob("*/*.csv"))
        db.llamadas.append(("subir", tabla, conflicto, hay_respaldo, df.copy()))
        if lanzar:
            lanzar("subir", tabla)
        if tabla == "equivalencia_equipos" and tabla in db.tablas:
            previa = db.tablas[tabla]
            previa = previa[~previa["nombre_fuente"].isin(df["nombre_fuente"])]
            db.tablas[tabla] = pd.concat([previa, df], ignore_index=True)
        else:
            db.tablas[tabla] = df.copy()
        return len(df)

    def actualizar(tabla, valores, **filtros):
        db.llamadas.append(("actualizar", tabla, dict(valores), dict(filtros)))
        if lanzar:
            lanzar("actualizar", tabla)
        if tabla not in db.tablas:
            raise Exception(f'relation "public.{tabla}" does not exist')
        if noop:
            return 0
        df = db.tablas[tabla]
        mascara = pd.Series(True, index=df.index)
        for col, val in filtros.items():
            mascara &= df[col] == val
        for col, val in valores.items():
            df.loc[mascara, col] = val
        return int(mascara.sum())

    def no_usar(*a, **k):
        raise AssertionError("la prueba no debe usar esta función de db_supabase")

    db.configurado = configurado_
    db.leer = leer
    db.subir = subir
    db.actualizar = actualizar
    db.reemplazar = no_usar
    db.cliente = no_usar
    monkeypatch.setitem(sys.modules, "db_supabase", db)
    monkeypatch.delitem(sys.modules, "homologar_supabase", raising=False)
    script = importlib.import_module("homologar_supabase")
    return Ent(db, script, tmp_path)


@pytest.fixture
def ent(monkeypatch, tmp_path):
    return _montar(monkeypatch, tmp_path)


def _lineas_cambio(salida):
    return [l for l in salida.splitlines() if re.match(r"^\w+\.\w+: .+ -> .+ \(\d+ filas\)$", l)]


def _esperadas_lineas(datos):
    out = set()
    for tabla, df in datos.items():
        for col in df.columns:
            for crudo in df[col].dropna().unique():
                canon = ESPERADO.get(crudo)
                if canon is None or canon == crudo:
                    continue
                n = int((df[col] == crudo).sum())
                out.add(f"{tabla}.{col}: {crudo} -> {canon} ({n} filas)")
    return out


# ---------------------------------------------------------------- S6(a): tablas y planificar

def test_tablas_declara_columnas_de_equipo(ent):
    assert ent.script.TABLAS == {
        "partidos": ["local", "visita"],
        "fbref_calendario": ["local", "visita"],
        "clima_partidos": ["local", "visita"],
        "pronosticos_backtest": ["local", "visita"],
        "jugadores_partido": ["local", "visita", "equipo"],
        "estadio_habitual": ["equipo"],
    }


def test_planificar_cuenta_filas_por_tabla_columna_y_nombre(ent, eq):
    datos = {"fbref_calendario": pd.DataFrame({
        "local": ["CD Limache", "Deportes Limache", "CD Limache"],
        "visita": ["Iquique", "Univ. de Chile", "Deportes Concepción"],
    })}
    plan = ent.script.planificar(datos, _equivalencias())
    assert list(plan.columns) == PLAN_COLS
    filas = set(map(tuple, plan[PLAN_COLS].values.tolist()))
    assert filas == {
        ("fbref_calendario", "local", "CD Limache", "Deportes Limache", 2),
        ("fbref_calendario", "visita", "Iquique", "Deportes Iquique", 1),
        ("fbref_calendario", "visita", "Univ. de Chile", "U. de Chile", 1),
    }


def test_planificar_nombres_canonicos_no_producen_filas(ent):
    datos = {"partidos": pd.DataFrame({"local": ["Deportes Limache", "U. de Chile"],
                                       "visita": ["Deportes Concepción", "U. Católica"]})}
    plan = ent.script.planificar(datos, _equivalencias())
    assert len(plan) == 0
    assert list(plan.columns) == PLAN_COLS


def test_planificar_una_fila_por_columna_aunque_el_nombre_se_repita(ent):
    datos = {"jugadores_partido": pd.DataFrame({
        "local": ["Iquique"], "visita": ["Iquique"], "equipo": ["Iquique"]})}
    plan = ent.script.planificar(datos, _equivalencias())
    assert sorted(plan["columna"]) == ["equipo", "local", "visita"]
    assert set(plan["filas"]) == {1}


def test_planificar_incluye_equipo_en_jugadores_y_estadio(ent):
    datos = {
        "jugadores_partido": pd.DataFrame({"local": ["La Serena"], "visita": ["Deportes Limache"],
                                           "equipo": ["La Serena"]}),
        "estadio_habitual": pd.DataFrame({"equipo": ["CD Limache", "CD Limache"]}),
    }
    plan = ent.script.planificar(datos, _equivalencias())
    filas = set(map(tuple, plan[PLAN_COLS].values.tolist()))
    assert filas == {
        ("jugadores_partido", "local", "La Serena", "Deportes La Serena", 1),
        ("jugadores_partido", "equipo", "La Serena", "Deportes La Serena", 1),
        ("estadio_habitual", "equipo", "CD Limache", "Deportes Limache", 2),
    }


def test_planificar_sin_datos_devuelve_frame_vacio_con_columnas(ent):
    plan = ent.script.planificar({}, _equivalencias())
    assert len(plan) == 0
    assert list(plan.columns) == PLAN_COLS


def test_planificar_nombre_desconocido_lanza_y_no_cambia_datos(ent, eq):
    df = pd.DataFrame({"local": ["Equipo Inventado", "Iquique"], "visita": ["U. de Chile", "U. de Chile"]})
    copia = df.copy()
    with pytest.raises(eq.EquipoSinEquivalencia) as exc:
        ent.script.planificar({"fbref_calendario": df}, _equivalencias())
    assert str(exc.value) == "Equipos sin equivalencia: ['Equipo Inventado']"
    pd.testing.assert_frame_equal(df, copia)


# ---------------------------------------------------------------- S6(c): simulación (por defecto)

@pytest.mark.parametrize("argv", [
    pytest.param(["--simular", "--respaldos"], id="explicito"),
    pytest.param([], id="por-defecto"),
])
def test_simular_no_escribe_y_devuelve_cero(ent, monkeypatch, capsys, argv):
    monkeypatch.chdir(ent.tmp)  # por si el respaldo por defecto es relativo al directorio de trabajo
    if argv:
        argv = argv + [str(ent.tmp / "respaldos")]
    antes = {t: df.copy() for t, df in ent.db.tablas.items()}
    assert ent.main(argv) == 0
    assert ent.ops() == []
    assert set(ent.db.tablas) == set(antes)
    for t in antes:
        pd.testing.assert_frame_equal(ent.db.tablas[t], antes[t])


def test_simular_respaldo_con_carpeta_con_marca_de_tiempo(ent, capsys):
    assert ent.main(["--simular", "--respaldos", str(ent.tmp / "respaldos")]) == 0
    carpetas = [p for p in (ent.tmp / "respaldos").iterdir() if p.is_dir()]
    assert len(carpetas) == 1
    assert RE_BACKUP.match(carpetas[0].name)
    archivos = sorted(p.name for p in carpetas[0].iterdir())
    existentes = sorted(f"{t}.csv" for t in ent.db.tablas)
    assert archivos == existentes
    for t, df in ent.db.tablas.items():
        leido = pd.read_csv(carpetas[0] / f"{t}.csv", encoding="utf-8")
        assert len(leido) == len(df)
        assert list(leido.columns) == list(df.columns)


def test_simular_imprime_cada_cambio_planificado(ent, capsys):
    assert ent.main(["--simular", "--respaldos", str(ent.tmp / "respaldos")]) == 0
    salida = capsys.readouterr().out
    assert set(_lineas_cambio(salida)) == _esperadas_lineas(_datos_iniciales())
    assert "fbref_calendario.local: CD Limache -> Deportes Limache (1 filas)" in salida


def test_simular_sin_base_configurada_no_lee_ni_escribe(monkeypatch, tmp_path, capsys):
    ent = _montar(monkeypatch, tmp_path, configurado=False)
    assert ent.main(["--simular", "--respaldos", str(tmp_path / "respaldos")]) == 1
    assert "Faltan SUPABASE_URL y SUPABASE_KEY" in capsys.readouterr().out
    assert [c for c in ent.db.llamadas if c[0] in ("leer", "subir", "actualizar")] == []


# ---------------------------------------------------------------- S6(d): aplicar

def test_aplicar_respaldo_antes_de_escribir_y_semilla_antes_de_actualizar(ent, capsys):
    assert ent.main(["--aplicar", "--respaldos", str(ent.tmp / "respaldos")]) == 0
    tipos = [c[0] for c in ent.db.llamadas if c[0] in ("subir", "actualizar")]
    assert tipos[0] == "subir" and "actualizar" in tipos
    primera_subida = next(c for c in ent.db.llamadas if c[0] == "subir")
    assert primera_subida[1] == "equivalencia_equipos"
    assert primera_subida[2] == "nombre_fuente"
    assert primera_subida[3] is True  # el respaldo ya existía en disco
    primera_act = next(i for i, c in enumerate(ent.db.llamadas) if c[0] == "actualizar")
    primera_sub = ent.db.llamadas.index(primera_subida)
    assert primera_sub < primera_act


def test_aplicar_sube_la_semilla_completa(ent, capsys):
    assert ent.main(["--aplicar", "--respaldos", str(ent.tmp / "respaldos")]) == 0
    subida = next(c for c in ent.db.llamadas if c[0] == "subir" and c[1] == "equivalencia_equipos")
    df = subida[4]
    semilla = _semilla()
    assert len(df) == len(semilla)
    assert set(map(tuple, df[["nombre_fuente", "nombre"]].values.tolist())) == \
        set(map(tuple, semilla[["nombre_fuente", "nombre"]].values.tolist()))


def test_aplicar_deja_solo_nombres_canonicos_en_las_tablas(ent, capsys):
    originales = _datos_iniciales()
    assert ent.main(["--aplicar", "--respaldos", str(ent.tmp / "respaldos")]) == 0
    canonicos = set(_semilla()["nombre"])
    for tabla, df in originales.items():
        for col in df.columns:
            esperado = [ESPERADO.get(v, v) for v in df[col]]
            assert list(ent.db.tablas[tabla][col]) == esperado, f"{tabla}.{col}"
            assert set(ent.db.tablas[tabla][col]) <= canonicos


def test_aplicar_cubre_los_11_nombres_crudos_de_s7(ent, capsys):
    assert ent.main(["--aplicar", "--respaldos", str(ent.tmp / "respaldos")]) == 0
    crudos_vistos = set()
    for tabla, df in _datos_iniciales().items():
        for col in df.columns:
            crudos_vistos |= set(df[col])
    assert set(ESPERADO) <= crudos_vistos
    assert ent.db.tablas["jugadores_partido"]["equipo"].tolist() == \
        ["Deportes Concepción", "U. de Chile", "Deportes La Serena", "U. de Concepción"]
    assert ent.db.tablas["fbref_calendario"]["visita"].tolist() == \
        ["U. Católica", "Deportes Iquique", "Deportes Concepción", "Deportes Limache"]


def test_aplicar_verificacion_ok_imprime_mensaje(ent, capsys):
    assert ent.main(["--aplicar", "--respaldos", str(ent.tmp / "respaldos")]) == 0
    assert "Verificación: sin nombres fuera del catálogo" in capsys.readouterr().out


def test_aplicar_verificacion_falla_si_queda_un_nombre(monkeypatch, tmp_path, capsys):
    ent = _montar(monkeypatch, tmp_path, noop=True)
    assert ent.main(["--aplicar", "--respaldos", str(tmp_path / "respaldos")]) == 1
    salida = capsys.readouterr().out
    assert re.search(r"^fbref_calendario\.local: CD Limache$", salida, re.M)
    assert "Verificación: sin nombres fuera del catálogo" not in salida


# ---------------------------------------------------------------- S6(f): equivalencias faltantes

def test_nombre_sin_equivalencia_aborta_sin_escribir(ent, capsys):
    ent.db.tablas["fbref_calendario"].loc[0, "local"] = "Equipo Inventado"
    assert ent.main(["--aplicar", "--respaldos", str(ent.tmp / "respaldos")]) == 1
    assert "Equipos sin equivalencia: ['Equipo Inventado']" in capsys.readouterr().out
    assert ent.ops() == []
    assert "equivalencia_equipos" not in ent.db.tablas


def test_nombre_sin_equivalencia_en_simulacion_no_escribe(ent, capsys):
    ent.db.tablas["jugadores_partido"].loc[0, "equipo"] = "Equipo Inventado"
    assert ent.main(["--simular", "--respaldos", str(ent.tmp / "respaldos")]) == 1
    assert "Equipos sin equivalencia: ['Equipo Inventado']" in capsys.readouterr().out
    assert ent.ops() == []


# ---------------------------------------------------------------- S6: tabla inexistente

def test_tabla_inexistente_se_omite_y_se_sigue(monkeypatch, tmp_path, capsys):
    tablas = _datos_iniciales()
    del tablas["pronosticos_backtest"]
    ent = _montar(monkeypatch, tmp_path, tablas=tablas)
    assert ent.main(["--aplicar", "--respaldos", str(tmp_path / "respaldos")]) == 0
    salida = capsys.readouterr().out
    assert "pronosticos_backtest: no existe, se omite" in salida
    assert ent.db.tablas["fbref_calendario"]["local"].tolist() == \
        ["Deportes Limache", "Deportes Copiapó", "U. de Chile", "U. de Chile"]
    assert "pronosticos_backtest" not in ent.db.tablas


def test_tabla_inexistente_no_tiene_respaldo(monkeypatch, tmp_path, capsys):
    tablas = _datos_iniciales()
    del tablas["pronosticos_backtest"]
    ent = _montar(monkeypatch, tmp_path, tablas=tablas)
    assert ent.main(["--simular", "--respaldos", str(tmp_path / "respaldos")]) == 0
    carpeta = next((tmp_path / "respaldos").iterdir())
    assert not (carpeta / "pronosticos_backtest.csv").exists()
    assert (carpeta / "fbref_calendario.csv").exists()


# ---------------------------------------------------------------- S6: base no configurada en aplicar

def test_aplicar_sin_base_configurada_no_lee_ni_escribe(monkeypatch, tmp_path, capsys):
    ent = _montar(monkeypatch, tmp_path, configurado=False)
    assert ent.main(["--aplicar", "--respaldos", str(tmp_path / "respaldos")]) == 1
    assert "Faltan SUPABASE_URL y SUPABASE_KEY" in capsys.readouterr().out
    assert [c for c in ent.db.llamadas if c[0] in ("leer", "subir", "actualizar")] == []


# ---------------------------------------------------------------- db_supabase.actualizar

@pytest.fixture
def db_real(monkeypatch):
    """Carga supabase/db_supabase.py real por ruta, sin tocar sys.modules ni la red."""
    spec = importlib.util.spec_from_file_location("db_supabase_real_t3", DB_REAL)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class _Respuesta:
    def __init__(self, data):
        self.data = data


class _Consulta:
    def __init__(self, registro, respuesta):
        self.registro = registro
        self.respuesta = respuesta
        registro.append(("tabla_destino",))

    def update(self, valores):
        self.registro.append(("update", dict(valores)))
        return self

    def eq(self, col, val):
        self.registro.append(("eq", col, val))
        return self

    def execute(self):
        self.registro.append(("execute",))
        return self.respuesta


class _Cliente:
    def __init__(self, respuesta):
        self.registro = []
        self.respuesta = respuesta
        self.tablas_pedidas = []

    def table(self, nombre):
        self.tablas_pedidas.append(nombre)
        return _Consulta(self.registro, self.respuesta)


def test_db_actualizar_encadena_update_eq_y_execute(db_real, monkeypatch):
    cliente = _Cliente(_Respuesta([{"local": "Deportes Limache"}, {"local": "Deportes Limache"}]))
    monkeypatch.setattr(db_real, "_tabla", lambda nombre, escritura=False: cliente.table(nombre))
    n = db_real.actualizar("fbref_calendario", {"local": "Deportes Limache"},
                           local="CD Limache", temporada=2026)
    assert n == 2
    assert cliente.tablas_pedidas == ["fbref_calendario"]
    assert cliente.registro == [
        ("tabla_destino",),
        ("update", {"local": "Deportes Limache"}),
        ("eq", "local", "CD Limache"),
        ("eq", "temporada", 2026),
        ("execute",),
    ]


def test_db_actualizar_sin_filtros_actualiza_todo(db_real, monkeypatch):
    cliente = _Cliente(_Respuesta([{"equipo": "U. de Chile"}]))
    monkeypatch.setattr(db_real, "_tabla", lambda nombre, escritura=False: cliente.table(nombre))
    assert db_real.actualizar("estadio_habitual", {"equipo": "U. de Chile"}) == 1
    assert ("eq", ) not in [r[:1] for r in cliente.registro]
    assert cliente.registro[-1] == ("execute",)


def test_db_actualizar_devuelve_cero_si_no_hay_filas(db_real, monkeypatch):
    cliente = _Cliente(_Respuesta([]))
    monkeypatch.setattr(db_real, "_tabla", lambda nombre, escritura=False: cliente.table(nombre))
    assert db_real.actualizar("partidos", {"local": "U. de Chile"}, local="Nada") == 0


# ---------------------------------------------------------------- S6(g): colisiones de clave

LINEA_COLISION = "Colisión de clave en partidos: ('2024-03-01', 'U. de Chile', 'Colo-Colo')"


def _partidos_colision():
    return pd.DataFrame({
        "fecha": ["2024-03-01", "2024-03-01"],
        "local": ["Univ. de Chile", "U. de Chile"],
        "visita": ["Colo-Colo", "Colo-Colo"],
    })


def test_colisiones_detecta_partidos_que_quedan_iguales(ent):
    datos = {"partidos": _partidos_colision()}
    assert ent.script.colisiones(datos, _equivalencias()) == [LINEA_COLISION]


def test_colisiones_sin_colision_devuelve_lista_vacia(ent):
    datos = {"partidos": pd.DataFrame({
        "fecha": ["2024-03-01", "2024-03-01"],
        "local": ["Univ. de Chile", "U. de Chile"],
        "visita": ["Colo-Colo", "Iquique"],
    })}
    assert ent.script.colisiones(datos, _equivalencias()) == []


def test_colisiones_fecha_distinta_no_es_colision(ent):
    datos = {"partidos": pd.DataFrame({
        "fecha": ["2024-03-01", "2024-03-02"],
        "local": ["Univ. de Chile", "U. de Chile"],
        "visita": ["Colo-Colo", "Colo-Colo"],
    })}
    assert ent.script.colisiones(datos, _equivalencias()) == []


def test_colisiones_local_distinto_tras_homologar_no_es_colision(ent):
    datos = {"partidos": pd.DataFrame({
        "fecha": ["2024-03-01", "2024-03-01"],
        "local": ["Univ. de Chile", "Universidad Católica"],
        "visita": ["Colo-Colo", "Colo-Colo"],
    })}
    assert ent.script.colisiones(datos, _equivalencias()) == []


def test_colisiones_clima_partidos_usa_la_misma_clave(ent):
    datos = {"clima_partidos": pd.DataFrame({
        "fecha": ["2024-03-01", "2024-03-01"],
        "local": ["Universidad de Chile", "U. de Chile"],
        "visita": ["Iquique", "Iquique"],
    })}
    assert ent.script.colisiones(datos, _equivalencias()) == [
        "Colisión de clave en clima_partidos: ('2024-03-01', 'U. de Chile', 'Deportes Iquique')"]


def test_colisiones_estadio_habitual_usa_equipo_y_desde(ent):
    datos = {"estadio_habitual": pd.DataFrame({
        "equipo": ["CD Limache", "Deportes Limache", "CD Limache"],
        "desde": ["2020-01-01", "2020-01-01", "2021-01-01"],
    })}
    assert ent.script.colisiones(datos, _equivalencias()) == [
        "Colisión de clave en estadio_habitual: ('Deportes Limache', '2020-01-01')"]


def test_colisiones_estadio_habitual_desde_distinto_no_colisiona(ent):
    datos = {"estadio_habitual": pd.DataFrame({
        "equipo": ["CD Limache", "Deportes Limache"],
        "desde": ["2020-01-01", "2020-01-02"],
    })}
    assert ent.script.colisiones(datos, _equivalencias()) == []


def test_colisiones_tabla_ausente_de_datos_se_ignora(ent):
    datos = {"fbref_calendario": pd.DataFrame({"local": ["CD Limache"], "visita": ["Iquique"]})}
    assert ent.script.colisiones(datos, _equivalencias()) == []


def test_colisiones_tabla_sin_columna_clave_se_ignora(ent):
    datos = {
        "partidos": pd.DataFrame({"local": ["Univ. de Chile", "U. de Chile"],
                                  "visita": ["Colo-Colo", "Colo-Colo"]}),
        "estadio_habitual": pd.DataFrame({"equipo": ["CD Limache", "Deportes Limache"]}),
    }
    assert ent.script.colisiones(datos, _equivalencias()) == []


def test_colisiones_devuelve_una_linea_por_colision(ent):
    datos = {
        "partidos": pd.concat([_partidos_colision(), pd.DataFrame({
            "fecha": ["2024-04-01", "2024-04-01"],
            "local": ["Iquique", "Deportes Iquique"],
            "visita": ["Colo-Colo", "Colo-Colo"],
        })], ignore_index=True),
    }
    assert ent.script.colisiones(datos, _equivalencias()) == [
        LINEA_COLISION,
        "Colisión de clave en partidos: ('2024-04-01', 'Deportes Iquique', 'Colo-Colo')",
    ]


def test_colisiones_no_modifica_los_datos(ent):
    datos = {"partidos": _partidos_colision()}
    copia = datos["partidos"].copy()
    ent.script.colisiones(datos, _equivalencias())
    pd.testing.assert_frame_equal(datos["partidos"], copia)


def _montar_con_colision(monkeypatch, tmp_path):
    tablas = _datos_iniciales()
    tablas["partidos"] = _partidos_colision()
    return _montar(monkeypatch, tmp_path, tablas=tablas)


@pytest.mark.parametrize("modo", ["--simular", "--aplicar"])
def test_main_con_colision_imprime_linea_sale_1_y_no_escribe(monkeypatch, tmp_path, capsys, modo):
    ent = _montar_con_colision(monkeypatch, tmp_path)
    antes = {t: df.copy() for t, df in ent.db.tablas.items()}
    assert ent.main([modo, "--respaldos", str(tmp_path / "respaldos")]) == 1
    assert LINEA_COLISION in capsys.readouterr().out.splitlines()
    assert ent.ops() == []
    assert set(ent.db.tablas) == set(antes)
    for t in antes:
        pd.testing.assert_frame_equal(ent.db.tablas[t], antes[t])


def test_main_aplicar_con_colision_no_sube_semilla(monkeypatch, tmp_path, capsys):
    ent = _montar_con_colision(monkeypatch, tmp_path)
    assert ent.main(["--aplicar", "--respaldos", str(tmp_path / "respaldos")]) == 1
    assert not any(c[0] == "subir" for c in ent.db.llamadas)
    assert "equivalencia_equipos" not in ent.db.tablas


def test_main_sin_colision_sigue_igual(monkeypatch, tmp_path, capsys):
    ent = _montar(monkeypatch, tmp_path)
    assert ent.main(["--simular", "--respaldos", str(tmp_path / "respaldos")]) == 0
    assert "Colisión de clave" not in capsys.readouterr().out


# ---------------------------------------------------------------- S6(g)-(i): pronosticos, fallo a mitad, carpetas

LINEA_PRONOSTICO = "Colisión de clave en pronosticos_backtest: (2025, '2025-02-15', 'Deportes Iquique', 'Coquimbo Unido')"


def _pronosticos_colision():
    return pd.DataFrame({
        "temporada": [2025, 2025],
        "fecha": ["2025-02-15", "2025-02-15"],
        "local": ["Deportes Iquique", "DEPORTES IQUIQUE"],
        "visita": ["Coquimbo Unido", "Coquimbo Unido"],
    })


def test_colisiones_pronosticos_backtest_usa_temporada_fecha_local_visita(ent):
    datos = {"pronosticos_backtest": _pronosticos_colision()}
    assert ent.script.colisiones(datos, _equivalencias()) == [LINEA_PRONOSTICO]


def test_colisiones_pronosticos_backtest_otra_temporada_no_colisiona(ent):
    df = _pronosticos_colision()
    df.loc[1, "temporada"] = 2026
    assert ent.script.colisiones({"pronosticos_backtest": df}, _equivalencias()) == []


@pytest.mark.parametrize("modo", ["--simular", "--aplicar"])
def test_main_pronosticos_con_colision_sale_1_sin_escribir(monkeypatch, tmp_path, capsys, modo):
    tablas = _datos_iniciales()
    tablas["pronosticos_backtest"] = _pronosticos_colision()
    ent = _montar(monkeypatch, tmp_path, tablas=tablas)
    antes = {t: df.copy() for t, df in ent.db.tablas.items()}
    assert ent.main([modo, "--respaldos", str(tmp_path / "respaldos")]) == 1
    assert LINEA_PRONOSTICO in capsys.readouterr().out.splitlines()
    assert ent.ops() == []
    for t in antes:
        pd.testing.assert_frame_equal(ent.db.tablas[t], antes[t])


def _montar_fallo_en_segunda_actualizacion(monkeypatch, tmp_path):
    contador = {"n": 0}

    def lanzar(op, tabla):
        if op == "actualizar":
            contador["n"] += 1
            if contador["n"] == 2:
                raise RuntimeError("boom")

    return _montar(monkeypatch, tmp_path, lanzar=lanzar)


def test_aplicar_fallo_a_mitad_no_lanza_y_sale_1(monkeypatch, tmp_path, capsys):
    ent = _montar_fallo_en_segunda_actualizacion(monkeypatch, tmp_path)
    assert ent.main(["--aplicar", "--respaldos", str(tmp_path / "respaldos")]) == 1
    salida = capsys.readouterr().out
    assert "Error al aplicar: boom" in salida.splitlines()


def test_aplicar_fallo_a_mitad_indica_carpeta_de_respaldo_creada(monkeypatch, tmp_path, capsys):
    ent = _montar_fallo_en_segunda_actualizacion(monkeypatch, tmp_path)
    assert ent.main(["--aplicar", "--respaldos", str(tmp_path / "respaldos")]) == 1
    carpetas = [p for p in (tmp_path / "respaldos").iterdir() if p.is_dir()]
    assert len(carpetas) == 1
    linea = f"Restaurar desde el respaldo: {carpetas[0]}"
    assert linea in capsys.readouterr().out.splitlines()
    assert (carpetas[0] / "fbref_calendario.csv").exists()


class _FechaFija:
    """Reemplazo de datetime en el script: now() siempre devuelve la misma marca de tiempo."""
    instante = None

    @classmethod
    def now(cls, tz=None):
        return cls.instante


def test_dos_ejecuciones_con_la_misma_marca_usan_carpetas_distintas(monkeypatch, tmp_path, capsys):
    from datetime import datetime as _dt
    ent = _montar(monkeypatch, tmp_path)
    _FechaFija.instante = _dt(2026, 1, 2, 3, 4, 5)
    monkeypatch.setattr(ent.script, "datetime", _FechaFija)
    respaldos = tmp_path / "respaldos"
    assert ent.main(["--simular", "--respaldos", str(respaldos)]) == 0
    assert ent.main(["--simular", "--respaldos", str(respaldos)]) == 0
    carpetas = sorted(p.name for p in respaldos.iterdir() if p.is_dir())
    assert carpetas == ["20260102-030405", "20260102-030405-2"]
    for nombre in carpetas:
        archivos = sorted(p.name for p in (respaldos / nombre).iterdir())
        assert archivos == sorted(f"{t}.csv" for t in ent.db.tablas)


def test_tres_ejecuciones_con_la_misma_marca_usan_sufijo_3(monkeypatch, tmp_path, capsys):
    from datetime import datetime as _dt
    ent = _montar(monkeypatch, tmp_path)
    _FechaFija.instante = _dt(2026, 1, 2, 3, 4, 5)
    monkeypatch.setattr(ent.script, "datetime", _FechaFija)
    respaldos = tmp_path / "respaldos"
    for _ in range(3):
        assert ent.main(["--simular", "--respaldos", str(respaldos)]) == 0
    carpetas = sorted(p.name for p in respaldos.iterdir() if p.is_dir())
    assert carpetas == ["20260102-030405", "20260102-030405-2", "20260102-030405-3"]


# ---------------------------------------------------------------- S6(h): falla en la relectura de verificación

def test_aplicar_falla_en_relectura_no_lanza_y_sale_1(monkeypatch, tmp_path, capsys):
    ent = _montar(monkeypatch, tmp_path)
    lectura_original = ent.db.leer
    n_lecturas_primera_pasada = len(ent.script.TABLAS)
    contador = {"n": 0}

    def leer_con_timeout(tabla, orden=None, **filtros):
        contador["n"] += 1
        if contador["n"] > n_lecturas_primera_pasada:
            raise RuntimeError("timeout")
        return lectura_original(tabla, orden, **filtros)

    monkeypatch.setattr(ent.db, "leer", leer_con_timeout)
    assert ent.main(["--aplicar", "--respaldos", str(tmp_path / "respaldos")]) == 1
    assert contador["n"] > n_lecturas_primera_pasada


def test_aplicar_falla_en_relectura_deja_las_actualizaciones_aplicadas(monkeypatch, tmp_path, capsys):
    ent = _montar(monkeypatch, tmp_path)
    lectura_original = ent.db.leer
    n_lecturas_primera_pasada = len(ent.script.TABLAS)
    contador = {"n": 0}

    def leer_con_timeout(tabla, orden=None, **filtros):
        contador["n"] += 1
        if contador["n"] > n_lecturas_primera_pasada:
            raise RuntimeError("timeout")
        return lectura_original(tabla, orden, **filtros)

    monkeypatch.setattr(ent.db, "leer", leer_con_timeout)
    ent.main(["--aplicar", "--respaldos", str(tmp_path / "respaldos")])
    assert any(c[0] == "actualizar" for c in ent.db.llamadas)
    assert ent.db.tablas["fbref_calendario"]["local"].tolist() == \
        ["Deportes Limache", "Deportes Copiapó", "U. de Chile", "U. de Chile"]


def test_aplicar_falla_en_relectura_imprime_error_y_carpeta(monkeypatch, tmp_path, capsys):
    ent = _montar(monkeypatch, tmp_path)
    lectura_original = ent.db.leer
    n_lecturas_primera_pasada = len(ent.script.TABLAS)
    contador = {"n": 0}

    def leer_con_timeout(tabla, orden=None, **filtros):
        contador["n"] += 1
        if contador["n"] > n_lecturas_primera_pasada:
            raise RuntimeError("timeout")
        return lectura_original(tabla, orden, **filtros)

    monkeypatch.setattr(ent.db, "leer", leer_con_timeout)
    assert ent.main(["--aplicar", "--respaldos", str(tmp_path / "respaldos")]) == 1
    carpetas = [p for p in (tmp_path / "respaldos").iterdir() if p.is_dir()]
    assert len(carpetas) == 1
    salida = capsys.readouterr().out.splitlines()
    assert "Error al verificar: timeout" in salida
    assert f"Restaurar desde el respaldo: {carpetas[0]}" in salida


# ---------------------------------------------------------------- E12: otras ligas fuera de la migración
def test_aplicar_no_toca_otras_ligas(monkeypatch, tmp_path):
    tablas = _datos_iniciales()
    otra = pd.DataFrame({"local": ["Universidad de Chile"], "visita": ["Arsenal"], "liga": ["ENG"]})
    tablas["partidos"] = pd.concat([tablas["partidos"].assign(liga="CHI"), otra], ignore_index=True)
    ent = _montar(monkeypatch, tmp_path, tablas=tablas)
    ent.main(["--aplicar", "--respaldos", str(tmp_path / "respaldos")])
    eng = ent.db.tablas["partidos"][ent.db.tablas["partidos"]["liga"] == "ENG"]
    assert list(eng["local"]) == ["Universidad de Chile"]  # nombre crudo de otra liga: intacto
    for c in ent.db.llamadas:
        if c[0] == "actualizar" and c[1] == "partidos":
            assert c[3].get("liga") == "CHI"
