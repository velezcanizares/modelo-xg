"""Slugs de las URL: minúsculas, sin tildes, lo que no es letra o número pasa a «-».

«Unión La Calera» -> ``union-la-calera``; «O'Higgins» -> ``ohiggins``. Son deterministas; si dos nombres
distintos dan el mismo slug, ``Registro`` falla en vez de pisar una página con otra.
"""
from __future__ import annotations

import re
import unicodedata

SIN_NOMBRE = "sin-nombre"


def slug(texto) -> str:
    """Texto -> slug (``sin-nombre`` si queda vacío)."""
    s = unicodedata.normalize("NFKD", str(texto))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"['’`´]", "", s.lower())
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or SIN_NOMBRE


class ColisionDeSlug(ValueError):
    """Dos nombres distintos producen el mismo slug."""


class Registro:
    """Asigna el slug de cada nombre y detecta colisiones dentro de un mismo espacio (equipos, árbitros…)."""

    def __init__(self, espacio: str):
        self.espacio = espacio
        self._por_slug: dict[str, str] = {}

    def asignar(self, nombre: str) -> str:
        s = slug(nombre)
        previo = self._por_slug.setdefault(s, nombre)
        if previo != nombre:
            raise ColisionDeSlug(f"{self.espacio}: «{previo}» y «{nombre}» dan el mismo slug «{s}»")
        return s
