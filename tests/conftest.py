"""Fixtures compartidas. Sin red ni Supabase: la base se inyecta como módulo falso."""
import os
import sys
import types
from pathlib import Path

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parent.parent
# Las pruebas nunca usan una base DuckDB guardada en este equipo (ver supabase/db_duckdb.py).
os.environ["GOLES_BACKEND"] = "supabase"
for ruta in (RAIZ, RAIZ / "supabase"):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))


@pytest.fixture
def ruta_semilla():
    return RAIZ / "equivalencia_equipos.csv"


@pytest.fixture
def fake_db(monkeypatch):
    """Módulo db_supabase falso; registra las llamadas a leer()."""
    modulo = types.ModuleType("db_supabase")
    modulo.llamadas = []
    modulo.filas = pd.DataFrame(columns=["nombre_fuente", "nombre"])

    def leer(tabla, orden=None, **filtros):
        modulo.llamadas.append(tabla)
        return modulo.filas.copy()

    modulo.leer = leer

    def no_red(*a, **k):
        raise AssertionError("las pruebas no deben usar la red")

    modulo.subir = no_red
    modulo.reemplazar = no_red
    modulo.cliente = no_red
    monkeypatch.setitem(sys.modules, "db_supabase", modulo)
    return modulo


@pytest.fixture
def eq():
    """Módulo equipos.py (se importa aquí para que su ausencia falle en cada prueba)."""
    import equipos
    return equipos
