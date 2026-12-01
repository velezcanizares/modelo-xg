"""Guarda en Supabase las métricas de los posts de la cuenta de X (E14) para el panel «Rendimiento en X».

La lectura de X la hace el navegador (las cifras públicas de cada post: vistas, respuestas, reposts, Me gusta y
guardados, más los seguidores del perfil) y la entrega como JSON. Este script la clasifica y la escribe:

    posts_x     un post por fila: tipo (post, hilo, comentario), serie (chile, ligas, comentario), tema, posición en
                el hilo, imágenes, caracteres y hashtags
    metricas_x  una medición por post y día (la última del día reemplaza a la anterior)
    cuenta_x    seguidores, siguiendo y posts del día

Entrada (JSON): {"seguidores": 3, "siguiendo": 18, "posts_total": 22,
                 "posts": [{"id", "fecha" (ISO), "texto", "fotos", "metr" (aria-label de X), "en_respuesta_a"}]}

Clasificación: los textos aprobados de cada serie (archivos de publicación con {"Día": {"posts": [...]}}) dicen
serie, tema y posición; los ids de comentarios en cuentas ajenas vienen en un archivo aparte (una URL o id por línea).

Uso:
    python3 metricas_x.py lectura.json --serie chile=publicacion_chile.json --serie ligas=publicacion_ligas.json \\
        --comentarios registro-comentarios.md [--simular]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

CARPETA = Path(__file__).parent
sys.path.insert(0, str(CARPETA / "supabase"))

ZONA = ZoneInfo("America/Santiago")
METRICAS = {"vistas": "views", "respuestas": "repl", "reposts": "repost", "likes": "like", "guardados": "bookmark"}


def leer_metricas(aria: str | None) -> dict[str, int]:
    """«1 reply, 2 reposts, 13 likes, 1 bookmark, 1,234 views» -> {vistas: 1234, respuestas: 1, ...}."""
    out = dict.fromkeys(METRICAS, 0)
    for numero, palabra in re.findall(r"([\d.,]+)\s+([A-Za-z]+)", aria or ""):
        n = int(re.sub(r"[.,]", "", numero))
        for clave, raiz in METRICAS.items():
            if palabra.lower().startswith(raiz):
                out[clave] = n
    return out


def _clave(texto: str, largo: int = 60) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", str(texto or "")) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", t.lower()).strip()[:largo]


def catalogo(series: dict[str, dict]) -> dict[str, dict]:
    """{clave del texto: {serie, tema, posicion}} a partir de los archivos de publicación de cada serie."""
    out = {}
    for serie, dias in series.items():
        for dia, d in dias.items():
            for i, texto in enumerate(d.get("posts", [])):
                out[_clave(texto)] = {"serie": serie, "tema": d.get("tema") or f"{dia} {d.get('fecha', '')}".strip(),
                                      "posicion": i}
    return out


def ids_comentarios(texto: str) -> set[str]:
    return set(re.findall(r"sense_char/status/(\d+)", texto or "")) | set(re.findall(r"^\s*(\d{15,})\s*$", texto or "", re.M))


def clasificar(post: dict, cat: dict[str, dict], comentarios: set[str]) -> dict:
    texto = post.get("texto") or ""
    if str(post["id"]) in comentarios:
        info = {"tipo": "comentario", "serie": "comentario", "tema": None, "posicion": None}
    elif (c := cat.get(_clave(texto))) is not None:
        info = {"tipo": "post" if c["posicion"] == 0 else "hilo", **c}
    else:
        info = {"tipo": "otro", "serie": None, "tema": None, "posicion": None}
    return {
        "post_id": str(post["id"]), "url": f"https://x.com/sense_char/status/{post['id']}",
        "publicado": post["fecha"], "imagenes": int(post.get("fotos") or 0), "caracteres": len(texto),
        "hashtags": len(re.findall(r"#\w+", texto)), "texto": texto[:500], **info,
    }


def tablas(lectura: dict, cat: dict[str, dict], comentarios: set[str], hoy: date | None = None):
    """(posts_x, metricas_x, cuenta_x) listos para subir. Puro."""
    hoy = hoy or datetime.now(ZONA).date()
    posts, metr = [], []
    for p in lectura.get("posts", []):
        if not p.get("id") or not p.get("fecha"):
            continue
        posts.append(clasificar(p, cat, comentarios))
        metr.append({"post_id": str(p["id"]), "medido": hoy.isoformat(), **leer_metricas(p.get("metr"))})
    cuenta = pd.DataFrame([{"medido": hoy.isoformat(), "seguidores": lectura.get("seguidores"),
                            "siguiendo": lectura.get("siguiendo"), "posts": lectura.get("posts_total")}])
    posts = pd.DataFrame(posts).drop_duplicates("post_id")
    # posicion mezcla enteros y vacíos: sin Int64 la columna queda en float y Supabase rechaza «0.0».
    posts["posicion"] = posts["posicion"].astype("Int64")
    return (posts, pd.DataFrame(metr).drop_duplicates("post_id"), cuenta)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("lectura", help="JSON con la lectura de X")
    ap.add_argument("--serie", action="append", default=[], help="nombre=archivo de publicación")
    ap.add_argument("--comentarios", help="archivo con las URL de nuestros comentarios en cuentas ajenas")
    ap.add_argument("--simular", action="store_true")
    a = ap.parse_args(argv)
    series = {}
    for s in a.serie:
        nombre, ruta = s.split("=", 1)
        series[nombre] = json.loads(Path(ruta).read_text(encoding="utf-8"))
    com = ids_comentarios(Path(a.comentarios).read_text(encoding="utf-8")) if a.comentarios else set()
    posts, metr, cuenta = tablas(json.loads(Path(a.lectura).read_text(encoding="utf-8")), catalogo(series), com)
    print(f"{len(posts)} posts ({posts['tipo'].value_counts().to_dict() if len(posts) else {}}), "
          f"{int(metr['vistas'].sum()) if len(metr) else 0} vistas, {cuenta.iloc[0]['seguidores']} seguidores")
    if a.simular:
        return 0
    import db_supabase as db  # noqa: PLC0415
    db.subir("posts_x", posts, "post_id")
    db.subir("metricas_x", metr, "post_id,medido")
    db.subir("cuenta_x", cuenta, "medido")
    print("Guardado en Supabase.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
