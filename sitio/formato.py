"""Formato de textos para las páginas (es-CL): fechas, porcentajes y números con coma decimal."""
from __future__ import annotations

import html
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

import previa_stats as ps
from sitio.config import ZONA

MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def pct(v, decimales: int = 1) -> str:
    """57.14 -> «57,1 %» (con espacio duro, para que el % no quede solo en otra línea); «—» si falta."""
    if v is None or v != v:
        return "—"
    return f"{v:.{decimales}f}".replace(".", ",") + "\u00a0%"


CORTOS = {"Deportes La Serena": "La Serena", "Deportes Limache": "Limache", "Deportes Concepción": "D. Concepción",
          "Unión La Calera": "U. La Calera", "Universidad de Concepción": "U. de Concepción"}


def corto(nombre: str) -> str:
    """Nombre abreviado para tablas y gráficos angostos; el resto de los nombres queda igual."""
    return CORTOS.get(nombre, nombre)


def pct_prob(p, decimales: int = 0) -> str:
    """Probabilidad 0–1 -> «64 %»; «—» si falta."""
    return pct(None if p is None or p != p else p * 100, decimales)


def con_signo(v, decimales: int = 3) -> str:
    """+0,012 / −0,004 (con el signo menos tipográfico); «—» si falta."""
    if v is None or v != v:
        return "—"
    return ("+" if v >= 0 else "−") + f"{abs(v):.{decimales}f}".replace(".", ",")


def num(v, decimales: int = 2) -> str:
    """4.5 -> «4,50»; «—» si falta."""
    if v is None or v != v:
        return "—"
    return f"{v:.{decimales}f}".replace(".", ",")


def fecha_corta(dia) -> str:
    """2026-12-06 -> «6 dic 2026»."""
    f = pd.Timestamp(dia)
    return f"{f.day} {MESES_CORTOS[f.month - 1]} {f.year}"


def fecha_larga(dia) -> str:
    """2026-12-06 -> «domingo 6 de diciembre de 2026»."""
    return ps.fecha_larga(dia)


def fecha_hora_chile(ahora) -> str:
    """Instante -> «3 dic 2026, 14:35 (hora de Chile)»."""
    t = pd.Timestamp(ahora)
    t = t.tz_localize("UTC") if t.tzinfo is None else t
    t = t.tz_convert(ZONA)
    return f"{t.day} {MESES_CORTOS[t.month - 1]} {t.year}, {t:%H:%M} (hora de Chile)"


def iso_chile(dia, hora) -> str:
    """Día y hora de Chile -> ISO 8601 con el desfase de ese día («2026-12-06T18:00:00-03:00»).
    Sin hora, solo la fecha."""
    d = pd.Timestamp(dia).normalize()
    if hora is None or str(hora).strip() in ("", "—"):
        return f"{d:%Y-%m-%d}"
    try:
        h, m = (int(x) for x in str(hora).strip().split(":")[:2])
    except ValueError:
        return f"{d:%Y-%m-%d}"
    dt = datetime(d.year, d.month, d.day, h, m, tzinfo=ZoneInfo(ZONA))
    return dt.isoformat()


def negritas(texto: str) -> str:
    """Markdown mínimo -> HTML seguro: escapa todo y convierte ``**x**`` en ``<strong>x</strong>``."""
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(texto, quote=False))


def recortar(texto: str, largo: int = 158) -> str:
    """Recorta en el último espacio antes de ``largo`` caracteres (meta description)."""
    t = " ".join(str(texto).split())
    if len(t) <= largo:
        return t
    corte = t[:largo - 1].rsplit(" ", 1)[0].rstrip(" ,;:.")
    return corte + "…"


def rango_dias(dias) -> str:
    """Días de una fecha en lenguaje natural: «el sábado 5 de diciembre» o «entre el sábado 5 y el domingo 6 de diciembre»
    (si cruzan de mes, con los dos meses). Lista vacía -> cadena vacía."""
    ts = sorted({pd.Timestamp(d).normalize() for d in dias})
    if not ts:
        return ""
    nombre = lambda t: f"{ps.DIAS[t.weekday()]} {t.day}"  # noqa: E731
    if len(ts) == 1:
        return f"el {nombre(ts[0])} de {ps.MESES[ts[0].month - 1]}"
    a, b = ts[0], ts[-1]
    if (a.month, a.year) == (b.month, b.year):
        return f"entre el {nombre(a)} y el {nombre(b)} de {ps.MESES[b.month - 1]}"
    return f"entre el {nombre(a)} de {ps.MESES[a.month - 1]} y el {nombre(b)} de {ps.MESES[b.month - 1]}"
