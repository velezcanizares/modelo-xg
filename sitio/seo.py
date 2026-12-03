"""SEO: JSON-LD, sitemap y robots. Funciones puras; las URL absolutas salen de ``base_url``."""
from __future__ import annotations

from xml.sax.saxutils import escape

from sitio.config import NOMBRE_LIGA, NOMBRE_SITIO, URL_REPO
from sitio.paginas import Pagina


def url_absoluta(base_url: str, ruta: str) -> str:
    return base_url.rstrip("/") + "/" + ruta.lstrip("/")


def jsonld(p: Pagina, base_url: str, escudo_url=None, imagen_url=None) -> list[dict]:
    """Datos estructurados de la página: el objeto propio del tipo y las migas (``BreadcrumbList``)."""
    url = url_absoluta(base_url, p.ruta)
    objetos: list[dict] = []
    ctx = "https://schema.org"
    if p.tipo == "inicio":
        objetos.append({"@context": ctx, "@type": "WebSite", "name": NOMBRE_SITIO, "url": url,
                        "inLanguage": "es-CL", "description": p.descripcion})
    elif p.tipo == "previa":
        s = p.schema
        ev = {"@context": ctx, "@type": "SportsEvent", "name": f"{s['local']} vs {s['visita']}", "url": url,
              "description": p.descripcion, "sport": "Fútbol", "inLanguage": "es-CL", "startDate": s["inicio"],
              "homeTeam": {"@type": "SportsTeam", "name": s["local"], "sport": "Fútbol"},
              "awayTeam": {"@type": "SportsTeam", "name": s["visita"], "sport": "Fútbol"},
              "location": {"@type": "Place", "name": s["estadio"] or "Estadio por confirmar",
                           "address": {"@type": "PostalAddress", "addressCountry": "CL"}},
              "superEvent": {"@type": "SportsEvent", "name": NOMBRE_LIGA}}
        if not s["jugado"]:
            ev["eventStatus"] = "https://schema.org/EventScheduled"
        if imagen_url:
            ev["image"] = imagen_url
        objetos.append(ev)
    elif p.tipo in ("equipo", "equipo_corners", "equipo_tarjetas"):
        eq = {"@context": ctx, "@type": "SportsTeam", "name": p.schema["nombre"], "sport": "Fútbol", "url": url,
              "memberOf": {"@type": "SportsOrganization", "name": NOMBRE_LIGA}}
        if escudo_url:
            eq["logo"] = escudo_url
        objetos.append(eq)
    elif p.tipo == "arbitro":
        objetos.append({"@context": ctx, "@type": "Person", "name": p.schema["nombre"],
                        "jobTitle": "Árbitro de fútbol", "url": url})
    elif p.tipo in ("fecha", "ranking", "equipos", "arbitros", "rankings") and p.schema.get("items"):
        objetos.append({"@context": ctx, "@type": "ItemList", "name": p.titulo, "url": url, "inLanguage": "es-CL",
                        "numberOfItems": len(p.schema["items"]),
                        "itemListElement": [{"@type": "ListItem", "position": i, "name": nombre,
                                             "url": url_absoluta(base_url, ruta)}
                                            for i, (nombre, ruta) in enumerate(p.schema["items"], start=1)]})
    elif p.tipo in ("posiciones", "historial"):
        objetos.append({"@context": ctx, "@type": "WebPage", "name": p.titulo, "url": url, "inLanguage": "es-CL",
                        "description": p.descripcion, "isPartOf": {"@type": "WebSite", "name": NOMBRE_SITIO}})
    if p.migas:
        items = [{"@type": "ListItem", "position": 1, "name": "Inicio", "item": url_absoluta(base_url, "")}]
        for i, (nombre, ruta) in enumerate(p.migas, start=2):
            items.append({"@type": "ListItem", "position": i, "name": nombre, "item": url_absoluta(base_url, ruta)})
        objetos.append({"@context": ctx, "@type": "BreadcrumbList", "itemListElement": items})
    return objetos


def sitemap(paginas: list[Pagina], base_url: str, lastmod_defecto: str) -> str:
    """``sitemap.xml`` con todas las páginas indexables y su fecha de actualización."""
    filas = [f"  <url><loc>{escape(url_absoluta(base_url, p.ruta))}</loc>"
             f"<lastmod>{p.lastmod or lastmod_defecto}</lastmod></url>" for p in paginas if p.indexable]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(filas) + "\n</urlset>\n")


def robots(base_url: str, indexable: bool = True) -> str:
    if not indexable:
        return "User-agent: *\nDisallow: /\n"
    return f"User-agent: *\nAllow: /\n\nSitemap: {url_absoluta(base_url, 'sitemap.xml')}\n"


__all__ = ["jsonld", "sitemap", "robots", "url_absoluta", "URL_REPO"]
