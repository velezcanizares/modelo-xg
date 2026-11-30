"""Genera el diccionario de variables legible (``docs/modelo/diccionario_variables.md``).

Uso: ``python -m modelo.diccionario``.
"""
from __future__ import annotations

from pathlib import Path

from modelo.variables import DICCIONARIO, EXCLUIDAS, VERSION

RUTA = Path(__file__).resolve().parent.parent / "docs" / "modelo" / "diccionario_variables.md"


def a_markdown() -> str:
    """Diccionario de variables y exclusiones en Markdown (español)."""
    L = [f"# Diccionario de variables del modelo ({VERSION})", "",
         "Generado por `python -m modelo.diccionario` desde `modelo/variables.py`; no editar a mano.", "",
         "## Regla anti-fuga", "",
         "Las variables de un partido con fecha d usan solo partidos con fecha estrictamente "
         "anterior a d: nunca el propio partido, ni partidos del mismo día, ni posteriores. "
         "Los partidos adjudicados en mesa (ADJ) se excluyen.", "",
         f"## Variables ({len(DICCIONARIO)})", ""]
    for nombre, e in DICCIONARIO.items():
        L += [f"### `{nombre}`", "",
              f"- **Definición:** {e['definicion']}",
              f"- **Fuente:** {e['fuente']}",
              f"- **Momento:** {e['momento']}",
              f"- **Faltantes:** {e['faltantes']}", ""]
    L += ["## Variables excluidas en v1", ""]
    for nombre, motivo in EXCLUIDAS.items():
        L += [f"- **{nombre.capitalize()}:** {motivo}"]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    RUTA.parent.mkdir(parents=True, exist_ok=True)
    RUTA.write_text(a_markdown(), encoding="utf-8")
    print(f"Escrito {RUTA}")
