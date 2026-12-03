"""Generador del sitio estático: ``python -m sitio.generar --salida _site [--base-url URL] [--datos-falsos]``.

Lee Supabase (solo lectura), arma las páginas (``sitio.paginas``), las renderiza con Jinja2 (autoescape activo)
y escribe ``<salida>/<ruta>/index.html`` más ``estilo.css``, ``sitemap.xml``, ``robots.txt``, ``404.html`` y los
escudos usados en ``escudos/``.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
from jinja2 import Environment, FileSystemLoader, pass_context, select_autoescape

import escudos as lib_escudos
import juego_responsable
import redes
from sitio import compartir, config, formato as fm, paginas as pg, seo
from sitio.config import CARPETA_ESTATICA, CARPETA_PLANTILLAS, LADO_ESCUDO_PX
from sitio.datos import Datos, cargar_supabase, datos_falsos


def _base_path(base_url: str) -> str:
    return urlparse(base_url).path.rstrip("/")


class Render:
    """Entorno de plantillas y utilidades que dependen del sitio (slugs, escudos usados, links relativos)."""

    def __init__(self, d: Datos, ix: pg.Indice, base_url: str, goatcounter: str | None,
                 verificacion_google: str | None = None):
        self.d, self.ix, self.base_url, self.goatcounter = d, ix, base_url, goatcounter
        self.verificacion_google = verificacion_google
        self.escudos_usados: dict[str, str] = {}   # archivo -> nombre del equipo
        self.env = Environment(loader=FileSystemLoader(str(CARPETA_PLANTILLAS)), autoescape=select_autoescape(
            enabled_extensions=("html",), default=True), trim_blocks=True, lstrip_blocks=True)
        self.env.globals.update(ir=self._ir, escudo=self._escudo, slug_equipo=ix.equipos.get,
                                slug_arbitro=ix.arbitros.get, pct=fm.pct, num=fm.num, pct_prob=fm.pct_prob,
                                con_signo=fm.con_signo)
        self.env.filters["negritas"] = lambda t: __import__("markupsafe").Markup(fm.negritas(t))

    @pass_context
    def _ir(self, ctx, destino: str) -> str:
        """Link a ``destino`` (ruta del sitio) relativo a la página que se está dibujando."""
        ruta = ctx.get("ruta", "")
        if ctx.get("absoluto"):  # 404.html se sirve desde cualquier ruta: links desde la raíz del sitio
            return f"{_base_path(self.base_url)}/{destino}"
        profundidad = len([x for x in ruta.split("/") if x])
        return ("../" * profundidad + destino) or "./"

    def _escudo(self, nombre: str) -> str | None:
        ruta = lib_escudos.ruta(nombre)
        if ruta is None:
            return None
        self.escudos_usados[ruta.name] = nombre
        return ruta.name

    @property
    def nav(self) -> list[tuple[str, str, str]]:
        """Menú global (clave, texto, ruta): solo las secciones que existen en este sitio."""
        items = [("fecha", "Fecha", self.ix.ruta_fecha), ("equipos", "Equipos", "equipos/"),
                 ("arbitros", "Árbitros", "arbitros/"), ("rankings", "Rankings", "rankings/"),
                 ("posiciones", "Posiciones", "posiciones/"), ("historial", "Historial", "historial/")]
        return [(k, t, r) for k, t, r in items if r and r in self.ix.rutas]

    def pagina(self, p: pg.Pagina, lastmod: str) -> str:
        absoluto = p.ruta == "404.html"
        escudo_url = None
        if p.tipo in ("equipo", "equipo_corners", "equipo_tarjetas"):
            f = self._escudo(p.schema["nombre"])
            escudo_url = f and seo.url_absoluta(self.base_url, f"escudos/{f}")
        imagen_url = seo.url_absoluta(self.base_url, p.imagen) if p.imagen else None
        datos_ld = [] if absoluto else seo.jsonld(p, self.base_url, escudo_url, imagen_url)
        return self.env.get_template(p.plantilla).render(
            p=p, ruta="" if absoluto else p.ruta, absoluto=absoluto, c=p.contexto, ix=self.ix,
            canonical=seo.url_absoluta(self.base_url, p.ruta if not absoluto else ""), jsonld=datos_ld,
            goatcounter=self.goatcounter, actualizado=fm.fecha_hora_chile(self.d.ahora), ficticios=self.d.ficticios,
            url_app=config.url_app(), aviso=juego_responsable.TEXTO, aviso_corto=juego_responsable.TEXTO_CORTO_SITIO, redes=redes.REDES, nombre_sitio=config.NOMBRE_SITIO,
            liga=config.NOMBRE_LIGA, url_repo=config.URL_REPO, anio=self.d.hoy.year, fm=fm,
            noindex=p.tipo == "error" or self.d.ficticios, nav=self.nav, imagen_url=imagen_url,
            imagen_alt=(f"{p.contexto['local']} vs {p.contexto['visita']}: pronóstico del modelo" if imagen_url else ""),
            verificacion_google=self.verificacion_google)


def _copiar_escudo(origen: Path, destino: Path) -> None:
    """Copia el escudo reducido a ``LADO_ESCUDO_PX`` (los originales pesan hasta 200 KB); sin Pillow, tal cual."""
    try:
        from PIL import Image  # noqa: PLC0415
    except ImportError:
        shutil.copyfile(origen, destino)
        return
    with Image.open(origen) as im:
        im = im.convert("RGBA")
        im.thumbnail((LADO_ESCUDO_PX, LADO_ESCUDO_PX))
        im.save(destino, optimize=True)


def _imagenes_para_compartir(paginas: list[pg.Pagina], salida: Path, base_url: str) -> int:
    """Crea ``<previa>/compartir.png`` de cada previa con pronóstico y marca ``Pagina.imagen``. Una imagen que
    falla (Pillow, fuente) se omite con un aviso: la previa sale igual, sin ``og:image``."""
    url_sitio = base_url.split("://", 1)[-1].rstrip("/")
    hechas = 0
    for p in paginas:
        datos = p.contexto.get("compartir") if p.tipo == "previa" else None
        if not datos:
            continue
        if compartir.crear_imagen(datos, salida / p.ruta / "compartir.png", url_sitio):
            p.imagen = f"{p.ruta}compartir.png"
            hechas += 1
    return hechas


def generar(salida, base_url: str = config.BASE_URL_DEFECTO, datos: Datos | None = None,
            goatcounter: str | None = None, verificacion_google: str | None = None) -> list[pg.Pagina]:
    """Escribe el sitio completo en ``salida`` y devuelve las páginas. ``goatcounter``: código de la cuenta; si es
    ``None`` se lee ``GOATCOUNTER_CODIGO`` del entorno (sin código no se agrega ningún script)."""
    salida = Path(salida)
    d = datos if datos is not None else cargar_supabase()
    base_url = base_url.rstrip("/")
    gc = goatcounter if goatcounter is not None else (os.environ.get("GOATCOUNTER_CODIGO") or None)
    vg = verificacion_google if verificacion_google is not None else (os.environ.get("GOOGLE_SITE_VERIFICATION") or None)
    paginas, ix = pg.construir_paginas(d)
    lastmod = f"{d.fecha_datos:%Y-%m-%d}"
    for p in paginas:
        p.lastmod = p.lastmod or lastmod
    r = Render(d, ix, base_url, gc, vg)
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    _imagenes_para_compartir(paginas, salida, base_url)
    for p in paginas + [pg.pagina_404()]:
        destino = salida / p.ruta if p.ruta.endswith(".html") else salida / p.ruta / "index.html"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(r.pagina(p, lastmod), encoding="utf-8")
    shutil.copyfile(CARPETA_ESTATICA / "estilo.css", salida / "estilo.css")
    shutil.copyfile(CARPETA_ESTATICA / "tabla.js", salida / "tabla.js")
    (salida / "sitemap.xml").write_text(seo.sitemap(paginas, base_url, lastmod), encoding="utf-8")
    (salida / "robots.txt").write_text(seo.robots(base_url), encoding="utf-8")
    (salida / ".nojekyll").write_text("", encoding="utf-8")
    (salida / "escudos").mkdir()
    for archivo in r.escudos_usados:
        _copiar_escudo(lib_escudos.CARPETA / archivo, salida / "escudos" / archivo)
    return paginas


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m sitio.generar", description=__doc__.splitlines()[0])
    ap.add_argument("--salida", default="_site", help="carpeta de salida (se borra y se vuelve a crear)")
    ap.add_argument("--base-url", default=os.environ.get("SITIO_BASE_URL") or config.BASE_URL_DEFECTO,
                    help="URL pública del sitio, para canonical, sitemap y datos estructurados")
    ap.add_argument("--datos-falsos", action="store_true", help="usa datos sintéticos, sin red (pruebas y vista previa)")
    a = ap.parse_args(argv)
    try:
        datos = datos_falsos() if a.datos_falsos else cargar_supabase()
    except Exception as e:  # noqa: BLE001 - se explica sin traceback
        print(f"No se pudieron leer los datos: {e}", file=sys.stderr)
        return 1
    paginas = generar(a.salida, a.base_url, datos)
    print(f"Sitio generado en {a.salida}: {len(paginas) + 1} páginas ({a.base_url})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
