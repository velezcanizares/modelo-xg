"""Generador del sitio estático indexable (GitHub Pages) de pronósticos de la Primera División de Chile.

Uso: ``python -m sitio.generar --salida _site``. Ver ``sitio/LEEME.md``.
"""
import sys
from pathlib import Path

# Los módulos de app/ se importan por nombre simple (``import estadisticas``), igual que en la app y en las
# pruebas; ``supabase/`` trae ``db_supabase``. Ninguno necesita Streamlit para las funciones que se usan aquí.
_RAIZ = Path(__file__).resolve().parent.parent
for _ruta in (_RAIZ / "supabase", _RAIZ / "app", _RAIZ):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))
