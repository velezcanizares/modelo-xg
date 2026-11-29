"""Escudos de los equipos (S15): ``<repo>/escudos/<equipo>.png``. Módulo puro, sin Streamlit.

``nombre_archivo`` replica ``bajar_imagenes.archivo`` (que genera los archivos) para que
``app/`` se despliegue sin el script de descarga; un test de paridad vigila que coincidan.
"""
from __future__ import annotations

import base64
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

CARPETA = Path(__file__).resolve().parent.parent / "escudos"


def _clave(s) -> str:
    s = "".join(c for c in unicodedata.normalize("NFD", str(s)) if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9]+", " ", s.lower().replace("'", ""))
    return s.strip()


def nombre_archivo(equipo: str) -> str:
    """'U. de Chile' -> 'u_de_chile.png'."""
    return (_clave(equipo).replace(" ", "_") or "sin_nombre") + ".png"


def ruta(equipo: str, carpeta: Path | str | None = None) -> Path | None:
    """Ruta del escudo, o ``None`` si el archivo no existe."""
    p = Path(carpeta) / nombre_archivo(equipo) if carpeta is not None else CARPETA / nombre_archivo(equipo)
    return p if p.is_file() else None


@lru_cache(maxsize=256)
def _uri(path: str, mtime: float) -> str:
    return "data:image/png;base64," + base64.b64encode(Path(path).read_bytes()).decode("ascii")


def data_uri(equipo: str, carpeta: Path | str | None = None) -> str | None:
    """Escudo como data URI PNG, o ``None`` si no hay archivo."""
    p = ruta(equipo, carpeta)
    return None if p is None else _uri(str(p), p.stat().st_mtime)
