"""Imagen para compartir (PNG 1200×630) de cada previa, hecha con Pillow, sin navegador.

Va en ``og:image`` y ``twitter:image`` (``summary_large_image``). Fondo oscuro, escudos de ``escudos/``, los tres números
clave con su insignia, la URL del sitio y «+18 · Modelo estadístico, no predice el futuro». Diseño del boceto
``design/sitio-x10/02-imagen-compartir.html``.

Si Pillow o la fuente fallan, ``crear_imagen`` no levanta error: avisa por ``stderr`` y devuelve ``False``; el
generador entonces omite la imagen y las metas ``og:image``/``twitter:image`` de esa previa.
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import escudos as lib_escudos

ANCHO, ALTO = 1200, 630
CARPETA_FUENTES = Path(__file__).resolve().parent / "fuentes"
# Primero la fuente incluida en el repo (Liberation Sans, OFL); después las del sistema por si falta.
FUENTES = {"negrita": [CARPETA_FUENTES / "LiberationSans-Bold.ttf",
                       Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
                       Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf")],
           "normal": [CARPETA_FUENTES / "LiberationSans-Regular.ttf",
                      Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
                      Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf")]}
FONDO_1, FONDO_2, ACENTO = (15, 39, 66), (10, 27, 48), (29, 95, 168)
BLANCO, CLARO, TENUE = (255, 255, 255), (214, 228, 246), (185, 207, 233)
VERDE_FONDO, VERDE_BORDE, VERDE_TEXTO, VERDE_OSCURO = (231, 244, 236), (111, 207, 151), (16, 51, 31), (29, 107, 60)
AMBAR_FONDO, AMBAR_BORDE, AMBAR_TEXTO = (253, 242, 223), (168, 106, 18), (122, 74, 0)


class FuenteNoDisponible(RuntimeError):
    pass


@lru_cache(maxsize=64)
def _fuente(estilo: str, tam: int):
    from PIL import ImageFont  # noqa: PLC0415
    for ruta in FUENTES[estilo]:
        if ruta.is_file():
            return ImageFont.truetype(str(ruta), tam)
    raise FuenteNoDisponible(f"no hay fuente {estilo} disponible (se buscó en {CARPETA_FUENTES} y en el sistema)")


def _ancho(draw, texto: str, fuente) -> float:
    return draw.textlength(texto, font=fuente)


def ajustar(draw, texto: str, estilo: str, maximo: int, minimo: int, ancho: float):
    """Fuente más grande entre ``maximo`` y ``minimo`` con que ``texto`` cabe en ``ancho``; si no cabe ni al mínimo, el
    texto se corta con «…». Devuelve ``(fuente, texto)``."""
    for tam in range(maximo, minimo - 1, -1):
        f = _fuente(estilo, tam)
        if _ancho(draw, texto, f) <= ancho:
            return f, texto
    f = _fuente(estilo, minimo)
    while len(texto) > 1 and _ancho(draw, texto + "…", f) > ancho:
        texto = texto[:-1]
    return f, texto.rstrip() + "…"


def _fondo():
    import numpy as np  # noqa: PLC0415
    from PIL import Image  # noqa: PLC0415
    ys, xs = np.mgrid[0:ALTO, 0:ANCHO].astype("float32")
    t = np.clip((xs / ANCHO * 0.35 + ys / ALTO * 0.65), 0, 1)[..., None]       # degradado en diagonal
    base = np.array(FONDO_1, dtype="float32") * (1 - t) + np.array(FONDO_2, dtype="float32") * t
    d = np.hypot((xs - ANCHO * 0.85) / 900, (ys + ALTO * 0.1) / 500)             # resplandor azul arriba a la derecha
    a = np.clip(1 - d, 0, 1)[..., None] ** 1.5 * 0.9
    img = base * (1 - a) + np.array(ACENTO, dtype="float32") * a
    return Image.fromarray(np.clip(img, 0, 255).astype("uint8"), "RGB").convert("RGBA")


def _escudo(lienzo, nombre: str, x: int, y: int, lado: int = 112) -> None:
    from PIL import Image  # noqa: PLC0415
    ruta = lib_escudos.ruta(nombre)
    if ruta is None:
        return
    with Image.open(ruta) as im:
        im = im.convert("RGBA")
        im.thumbnail((lado, lado), Image.LANCZOS)
        lienzo.alpha_composite(im, (x + (lado - im.width) // 2, y + (lado - im.height) // 2))


def _marca(draw, x: int, y: int) -> None:
    draw.rounded_rectangle((x, y, x + 30, y + 30), radius=8, fill=ACENTO)
    draw.ellipse((x + 8, y + 8, x + 22, y + 22), outline=BLANCO, width=3)


def _check(draw, x: int, y: int, alto: int, color, ancho: int = 3) -> None:
    """Marca ✓ dibujada con líneas (la fuente reducida no trae el glifo)."""
    draw.line([(x, y + alto * 0.55), (x + alto * 0.35, y + alto * 0.9), (x + alto * 0.95, y + alto * 0.1)],
              fill=color, width=ancho, joint="curve")


def _insignia(draw, x: int, y: int, confiable: bool) -> None:
    f = _fuente("negrita", 20)
    texto = "Confiable" if confiable else "Orientativo"
    marca = 22
    ancho = int(_ancho(draw, texto, f)) + 14 * 2 + marca + 4
    fondo, borde, color = ((VERDE_OSCURO, VERDE_OSCURO, BLANCO) if confiable else (AMBAR_FONDO, AMBAR_BORDE, AMBAR_TEXTO))
    draw.rounded_rectangle((x, y, x + ancho, y + 36), radius=18, fill=fondo, outline=borde, width=2)
    if confiable:
        _check(draw, x + 14, y + 8, 18, color)
    else:
        draw.text((x + 14, y + 17), "≈", font=_fuente("negrita", 22), fill=color, anchor="lm")
    draw.text((x + 14 + marca + 4, y + 18), texto, font=f, fill=color, anchor="lm")


def _tarjeta(lienzo, draw, caja: tuple[int, int, int, int], t: dict) -> None:
    from PIL import Image, ImageDraw  # noqa: PLC0415
    x0, y0, x1, y1 = caja
    confiable = bool(t["confiable"])
    if confiable:
        draw.rounded_rectangle((x0 - 4, y0 - 4, x1 + 4, y1 + 4), radius=24, fill=VERDE_BORDE)
        draw.rounded_rectangle(caja, radius=20, fill=VERDE_FONDO)
        color, sub = VERDE_TEXTO, VERDE_TEXTO
    else:
        capa = Image.new("RGBA", lienzo.size, (0, 0, 0, 0))
        cd = ImageDraw.Draw(capa)
        cd.rounded_rectangle(caja, radius=20, fill=(255, 255, 255, 20), outline=(255, 255, 255, 46), width=1)
        lienzo.alpha_composite(capa)
        color, sub = BLANCO, CLARO
    pad = 26
    draw.text((x0 + pad, y0 + 18), t["titulo"].upper(), font=_fuente("negrita", 22), fill=sub)
    f_num, num = ajustar(draw, t["numero"], "negrita", 84, 56, x1 - x0 - 2 * pad)
    draw.text((x0 + pad, y0 + 38), num, font=f_num, fill=color)
    f_txt, txt = ajustar(draw, t["texto"], "negrita", 24, 16, x1 - x0 - 2 * pad)
    draw.text((x0 + pad, y0 + 128), txt, font=f_txt, fill=color)
    _insignia(draw, x0 + pad, y1 - 18 - 36, confiable)


def _dibujar(datos: dict, url: str):
    """Arma la imagen (``PIL.Image`` RGBA de 1200×630) con el diseño del boceto."""
    from PIL import ImageDraw  # noqa: PLC0415
    lienzo = _fondo()
    draw = ImageDraw.Draw(lienzo)
    margen = 56
    # Cabecera: marca y contexto
    _marca(draw, margen, 40)
    draw.text((margen + 42, 55), datos["marca"], font=_fuente("negrita", 26), fill=BLANCO, anchor="lm")
    draw.text((ANCHO - margen, 55), datos["contexto"].upper(), font=_fuente("negrita", 22), fill=TENUE, anchor="rm")
    # Duelo
    lado = 112
    ancho_nombre = 330
    for nombre, izquierda in ((datos["local"], True), (datos["visita"], False)):
        f, txt = ajustar(draw, nombre, "negrita", 50, 30, ancho_nombre)
        if izquierda:
            _escudo(lienzo, nombre, margen, 100, lado)
            draw.text((margen + lado + 22, 156), txt, font=f, fill=BLANCO, anchor="lm")
        else:
            _escudo(lienzo, nombre, ANCHO - margen - lado, 100, lado)
            draw.text((ANCHO - margen - lado - 22, 156), txt, font=f, fill=BLANCO, anchor="rm")
    draw.text((ANCHO / 2, 156), "vs", font=_fuente("normal", 26), fill=(143, 176, 214), anchor="mm")
    f, txt = ajustar(draw, datos["cuando"], "negrita", 28, 18, ANCHO - 2 * margen)
    draw.text((ANCHO / 2, 250), txt, font=f, fill=CLARO, anchor="mm")
    # Tres números
    hueco, total = 20, ANCHO - 2 * margen
    unidad = (total - 2 * hueco) / 3.2
    anchos = [unidad * 1.2, unidad, unidad]
    x = margen
    for t, w in zip(datos["tarjetas"], anchos):
        _tarjeta(lienzo, draw, (round(x), 290, round(x + w), 290 + 218), t)
        x += w + hueco
    # Pie
    f_url = _fuente("negrita", 22)
    draw.text((margen, ALTO - 34), url, font=f_url, fill=BLANCO, anchor="lm")
    libre = ANCHO - 2 * margen - draw.textlength(url, font=f_url) - 32
    f_av, aviso = ajustar(draw, "+18 · Modelo estadístico, no predice el futuro", "normal", 22, 14, libre)
    draw.text((ANCHO - margen, ALTO - 34), aviso, font=f_av, fill=TENUE, anchor="rm")
    return lienzo


def crear_imagen(datos: dict, destino: Path, url: str) -> bool:
    """Escribe el PNG de la previa en ``destino``. ``True`` si se creó; si algo falla, avisa por ``stderr``,
    no deja un archivo a medias y devuelve ``False`` (el sitio se genera igual, sin imagen)."""
    try:
        lienzo = _dibujar(datos, url)
        destino.parent.mkdir(parents=True, exist_ok=True)
        lienzo.convert("RGB").save(destino, "PNG", optimize=True)
        return True
    except Exception as e:  # noqa: BLE001 - la imagen es opcional; nunca debe romper el build
        print(f"Aviso: no se pudo crear la imagen para compartir {destino.parent.name}: {type(e).__name__}: {e}",
              file=sys.stderr)
        try:
            destino.unlink(missing_ok=True)
        except OSError:
            pass
        return False
