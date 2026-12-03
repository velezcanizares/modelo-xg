"""Sitio estático (``sitio/``): slugs, páginas generadas con datos falsos, SEO, escapado y links internos.

Sin red ni Supabase: todo sale de ``sitio.datos.datos_falsos`` con una fecha fija (jueves 3-12-2026).
"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from sitio import datos as sd  # noqa: E402  (importar sitio antes: agrega app/ y supabase/ al path)
from sitio import config  # noqa: E402
from sitio import formato as fm  # noqa: E402
from sitio import generar as gen  # noqa: E402
from sitio import paginas as pg  # noqa: E402
from sitio.slugs import ColisionDeSlug, Registro, slug  # noqa: E402

import juego_responsable  # noqa: E402

AHORA = pd.Timestamp("2026-12-03 15:00", tz="UTC")
BASE = "https://ejemplo.cl/modelo-xg"


class Analizador(HTMLParser):
    """Junta títulos, metas, links, imágenes y bloques JSON-LD de una página."""

    def __init__(self):
        super().__init__()
        self.title, self._en_title = "", False
        self.metas, self.links, self.imgs, self.scripts, self.ld = {}, [], [], [], []
        self.lang, self.canonical, self._ld = None, None, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "title" and not self.title:  # solo el <title> de la página, no los de los gráficos SVG
            self._en_title = True
        elif tag == "meta":
            self.metas[a.get("name") or a.get("property")] = a.get("content")
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonical = a["href"]
        elif tag == "link" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "img":
            self.imgs.append(a)
        elif tag == "script":
            self.scripts.append(a)
            if a.get("type") == "application/ld+json":
                self._ld = ""

    def handle_endtag(self, tag):
        if tag == "title":
            self._en_title = False
        elif tag == "script" and self._ld is not None:
            self.ld.append(json.loads(self._ld))
            self._ld = None

    def handle_data(self, data):
        if self._en_title:
            self.title += data
        if self._ld is not None:
            self._ld += data


def leer(salida: Path, ruta: str) -> tuple[str, Analizador]:
    archivo = salida / ruta if ruta.endswith(".html") else salida / ruta / "index.html"
    html = archivo.read_text(encoding="utf-8")
    an = Analizador()
    an.feed(html)
    return html, an


@pytest.fixture(scope="module")
def sitio(tmp_path_factory):
    salida = tmp_path_factory.mktemp("sitio")
    paginas = gen.generar(salida, BASE, sd.datos_falsos(AHORA), goatcounter="")
    return salida, paginas


# ---------------------------------------------------------------- slugs
@pytest.mark.parametrize("texto,esperado", [
    ("Unión La Calera", "union-la-calera"), ("O'Higgins", "ohiggins"), ("Colo-Colo", "colo-colo"),
    ("U. de Chile", "u-de-chile"), ("  Ñublense  ", "nublense"), ("José Cabero", "jose-cabero"),
    ("O’Higgins", "ohiggins"), ("***", "sin-nombre"),
])
def test_slug(texto, esperado):
    assert slug(texto) == esperado


def test_slug_es_determinista_e_idempotente():
    assert slug("Unión La Calera") == slug("Unión La Calera") == slug(slug("Unión La Calera"))


def test_registro_detecta_colisiones_y_acepta_repetidos():
    r = Registro("equipos")
    assert r.asignar("Colo-Colo") == r.asignar("Colo-Colo")
    with pytest.raises(ColisionDeSlug):
        r.asignar("Colo Colo")


# ---------------------------------------------------------------- páginas
def test_conjunto_de_paginas_esperado(sitio):
    salida, paginas = sitio
    rutas = {p.ruta for p in paginas}
    assert "" in rutas
    equipos = [e for e in sd.EQUIPOS_FALSOS]
    for e in equipos:
        s = slug(e)
        assert {f"equipo/{s}/", f"equipo/{s}/corners/", f"equipo/{s}/tarjetas/"} <= rutas
    for a in sd.ARBITROS_FALSOS:
        assert f"arbitro/{slug(a)}/" in rutas
    previas = [r for r in rutas if r.startswith("previa/")]
    assert len(previas) == 12  # 4 por jugar (jornada 11) + 4 + 4 de las dos últimas jornadas jugadas
    assert any(r == "previa/colo-colo-vs-everton-2026-12-06/" or re.match(r"previa/.+-vs-.+-2026-12-0[56]/", r)
               for r in previas)
    for r in rutas:
        assert (salida / r / "index.html").is_file()
    for f in ("404.html", "sitemap.xml", "robots.txt", "estilo.css"):
        assert (salida / f).is_file()


def test_las_previas_jugadas_muestran_resultado_y_las_futuras_no(sitio):
    salida, paginas = sitio
    jugadas = [p for p in paginas if p.tipo == "previa" and p.contexto["jugado"]]
    futuras = [p for p in paginas if p.tipo == "previa" and not p.contexto["jugado"]]
    assert len(jugadas) == 8 and len(futuras) == 4
    html, _ = leer(salida, jugadas[0].ruta)
    assert "Qué pasó" in html
    html_f, _ = leer(salida, futuras[0].ruta)
    assert "Qué pasó" not in html_f and "Ver la previa interactiva" in html_f


NOTA_DORMIDO = "Si el laboratorio estaba dormido, toca «Yes, get this app back up!» y espera cerca de un minuto."


def test_nota_de_app_dormida_junto_a_los_botones_al_laboratorio(sitio):
    salida, paginas = sitio
    futura = next(p for p in paginas if p.tipo == "previa" and not p.contexto["jugado"])
    html_previa, _ = leer(salida, futura.ruta)
    assert html_previa.count(NOTA_DORMIDO) == 2  # botón del bloque de previa + el del CTA final
    html_inicio, _ = leer(salida, "")
    assert html_inicio.count(NOTA_DORMIDO) == 2  # botón de arriba y el del final
    assert html_inicio.index(NOTA_DORMIDO) < html_inicio.index("</main>")


def test_cabecera_siempre_trae_el_boton_al_laboratorio(sitio):
    salida, paginas = sitio
    patron = re.compile(r'<a class="lab" href="([^"]+)" rel="noopener"')
    for p in paginas:
        html, _ = leer(salida, p.ruta)
        m = patron.search(html)
        assert m and m.group(1) == config.url_app(), p.ruta
        assert html.index('class="lab"') < html.index("</header>")
        assert html.index('class="lab"') > html.index('</nav>')  # fuera de la fila deslizable


def test_inicio_tiene_el_boton_antes_de_la_lista_de_partidos(sitio):
    salida, _ = sitio
    html, _ = leer(salida, "")
    boton = html.index("Abrir el laboratorio interactivo ↗")
    assert boton < html.index('id="fecha"')
    assert html.index(NOTA_DORMIDO) < html.index('id="fecha"')


def test_seo_de_cada_pagina(sitio):
    salida, paginas = sitio
    titulos = set()
    for p in paginas:
        _, an = leer(salida, p.ruta)
        assert an.lang == "es-CL"
        assert an.title.strip() and an.title not in titulos
        titulos.add(an.title)
        assert an.canonical == BASE + "/" + p.ruta
        assert an.metas["description"] and len(an.metas["description"]) <= 160
        assert an.metas["og:title"] == an.title and an.metas["og:url"] == an.canonical
        assert an.metas["twitter:card"] == ("summary_large_image" if p.imagen else "summary")
        tipos = [o["@type"] for o in an.ld]
        assert ("BreadcrumbList" in tipos) == bool(p.migas)
        assert tipos[0] in {"WebSite", "SportsEvent", "SportsTeam", "Person", "ItemList", "WebPage"}


def test_titulo_y_json_ld_de_una_previa(sitio):
    salida, paginas = sitio
    p = next(p for p in paginas if p.tipo == "previa" and not p.contexto["jugado"])
    _, an = leer(salida, p.ruta)
    assert re.fullmatch(r".+ vs .+: pronóstico, córners y tarjetas · \d{1,2} (ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic) \d{4}",
                        an.title.strip())
    ev = an.ld[0]
    assert ev["@type"] == "SportsEvent" and ev["homeTeam"]["name"] == p.contexto["local"]
    assert ev["awayTeam"]["name"] == p.contexto["visita"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:00-0[34]:00", ev["startDate"])
    crumbs = an.ld[1]["itemListElement"]
    assert [c["position"] for c in crumbs] == [1, 2, 3] and crumbs[0]["item"] == BASE + "/"


def test_sitemap_lista_todas_las_paginas_y_solo_esas(sitio):
    salida, paginas = sitio
    xml = (salida / "sitemap.xml").read_text(encoding="utf-8")
    locs = re.findall(r"<loc>(.+?)</loc>", xml)
    assert sorted(locs) == sorted(BASE + "/" + p.ruta for p in paginas)
    assert len(locs) == len(set(locs))
    assert all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", m) for m in re.findall(r"<lastmod>(.+?)</lastmod>", xml))
    assert "404" not in xml
    assert f"Sitemap: {BASE}/sitemap.xml" in (salida / "robots.txt").read_text()


def test_404_usa_links_desde_la_raiz_del_sitio(sitio):
    salida, _ = sitio
    html, an = leer(salida, "404.html")
    assert 'href="/modelo-xg/estilo.css"' in html and "noindex" in html and an.canonical is None


# ---------------------------------------------------------------- analítica, escapado y avisos
def test_goatcounter_solo_si_hay_codigo(tmp_path, monkeypatch):
    d = sd.datos_falsos(AHORA)
    monkeypatch.delenv("GOATCOUNTER_CODIGO", raising=False)
    gen.generar(tmp_path / "a", BASE, d)
    assert "goatcounter" not in (tmp_path / "a" / "index.html").read_text()
    monkeypatch.setenv("GOATCOUNTER_CODIGO", "mi-sitio")
    gen.generar(tmp_path / "b", BASE, d)
    html = (tmp_path / "b" / "index.html").read_text()
    assert ('<script data-goatcounter="https://mi-sitio.goatcounter.com/count" async '
            'src="//gc.zgo.at/count.js"></script>') in html


def test_sin_otros_scripts_ni_cookies(sitio):
    salida, paginas = sitio
    for p in paginas:
        _, an = leer(salida, p.ruta)
        assert all(s.get("type") == "application/ld+json" or (s.get("src") or "").endswith("tabla.js") for s in an.scripts)


def test_los_datos_se_escapan(tmp_path):
    malo = "<script>alert(1)</script>"
    d = sd.datos_falsos(AHORA, renombres={"Cobresal": malo, "José Cabero": "<b>Árbitro</b>"})
    gen.generar(tmp_path, BASE, d, goatcounter="")
    for f in tmp_path.rglob("*.html"):
        html = f.read_text(encoding="utf-8")
        assert malo not in html and "<b>Árbitro</b>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in (tmp_path / "index.html").read_text()
    assert (tmp_path / "equipo" / slug(malo) / "index.html").is_file()


def test_aviso_de_juego_responsable_atribucion_y_redes_en_todas_las_paginas(sitio):
    salida, paginas = sitio
    for p in paginas:
        html, _ = leer(salida, p.ruta)
        assert "<strong>Juego responsable.</strong>" in html
        assert "mayor de 18 años" in html and "Datos: FBref y ESPN" in html
        assert "Actualizado 3 dic 2026" in html
        for url in ("https://x.com/sense_char", "https://www.linkedin.com/in/mariovelez1995/",
                    "https://github.com/velezcanizares/modelo-xg"):
            assert url in html
    assert fm.negritas(juego_responsable.TEXTO).startswith("<strong>Juego responsable.</strong>")


def test_datos_falsos_no_se_indexan(sitio):
    salida, _ = sitio
    html, an = leer(salida, "")
    assert an.metas["robots"] == "noindex" and "Datos de ejemplo" in html


# ---------------------------------------------------------------- links y peso
def _destino(salida: Path, origen: str, href: str) -> Path | None:
    u = urlparse(href)
    if u.scheme or href.startswith("//") or href.startswith("#") or href.startswith("mailto:"):
        return None
    ruta = unquote(u.path)
    if ruta.startswith("/modelo-xg/"):  # 404.html: links desde la raíz del sitio
        base = salida / ruta[len("/modelo-xg/"):]
    else:
        base = (salida / origen / ruta).resolve() if origen else (salida / ruta).resolve()
    if base.is_dir() or ruta.endswith("/") or ruta == "":
        base = base / "index.html"
    return base


def test_todos_los_links_internos_existen(sitio):
    salida, paginas = sitio
    origenes = [p.ruta for p in paginas]
    revisados = 0
    for ruta in origenes + ["404.html"]:
        _, an = leer(salida, ruta)
        carpeta = "" if ruta == "404.html" else ruta
        for href in an.links:
            destino = _destino(salida, carpeta, href)
            if destino is None:
                continue
            assert destino.resolve().is_file(), f"{ruta}: link roto {href}"
            revisados += 1
        for img in an.imgs:
            assert img.get("alt") and img.get("width") and img.get("height")
            assert _destino(salida, carpeta, img["src"]).is_file()
    assert revisados > 300


def test_las_previas_se_enlazan_con_equipos_y_arbitro(sitio):
    salida, paginas = sitio
    p = next(p for p in paginas if p.tipo == "previa")
    html, _ = leer(salida, p.ruta)
    c = p.contexto
    assert f"equipo/{slug(c['local'])}/corners/" in html
    assert f"arbitro/{slug(c['arbitro'])}/" in html


def test_sin_rutas_locales_en_la_salida(sitio):
    salida, _ = sitio
    for f in salida.rglob("*"):
        if f.is_file() and f.suffix in (".html", ".xml", ".txt", ".css"):
            texto = f.read_text(encoding="utf-8")
            for malo in (str(RAIZ), str(salida), "/home/", "file://", "C:\\"):
                assert malo not in texto, f"{f}: {malo}"


def test_paginas_livianas(sitio):
    salida, paginas = sitio
    for p in paginas:
        assert (salida / p.ruta / "index.html").stat().st_size < 60_000
    assert (salida / "estilo.css").stat().st_size < 30_000
    for png in (salida / "escudos").glob("*.png"):
        assert png.stat().st_size < 30_000


# ---------------------------------------------------------------- piezas
def test_resultado_de_mercado():
    res = {"goles": (2, 0), "corners": (6, 3), "tarjetas": (1, 4)}
    assert pg.resultado_de_mercado("goles_mas_1.5", res) is True
    assert pg.resultado_de_mercado("ambos_marcan", res) is False
    assert pg.resultado_de_mercado("corners_visita_mas_3.5", res) is False
    assert pg.resultado_de_mercado("corners_mas_8.5", res) is True
    assert pg.resultado_de_mercado("tarjetas_visita_mas_2.5", res) is True
    assert pg.resultado_de_mercado("corners_mas_8.5", {"goles": (1, 1), "corners": None}) is None


def test_archivo_a_pron_toma_la_ultima_foto_y_tolera_vacio():
    assert len(sd.archivo_a_pron(pd.DataFrame())) == 0
    fila = {"fecha": "2026-11-29", "local": "A", "visita": "B", "liga": "CHI", "temporada": 2026, "jornada": 9,
            "version_modelo": "v1"}
    df = pd.DataFrame([
        {**fila, "generado": "2026-11-27T11:00:00+00:00", "mercados": {"goles_mas_2.5": {"prob": 0.4}}},
        {**fila, "generado": "2026-11-28T11:00:00+00:00",
         "mercados": json.dumps({"goles_mas_2.5": {"prob": 0.6, "lambda_local": 1.2}, "ambos_marcan": {"prob": None}})},
    ])
    out = sd.archivo_a_pron(df)
    assert list(out["mercado"]) == ["goles_mas_2.5"] and out["prob"].iloc[0] == 0.6


def test_fechas_y_numeros():
    assert fm.fecha_corta("2026-12-06") == "6 dic 2026"
    assert fm.iso_chile("2026-12-06", "18:00") == "2026-12-06T18:00:00-03:00"
    assert fm.iso_chile("2026-07-06", "18:00") == "2026-07-06T18:00:00-04:00"
    assert fm.iso_chile("2026-07-06", None) == "2026-07-06"
    assert fm.pct(57.14) == "57,1\u00a0%" and fm.num(None) == "—"
    assert fm.fecha_hora_chile(AHORA) == "3 dic 2026, 12:00 (hora de Chile)"


# ---------------------------------------------------------------- rediseño: reglas puras
from dataclasses import replace  # noqa: E402

from sitio import compartir as comp  # noqa: E402
from sitio import paginas_nuevas as pn  # noqa: E402
from sitio import reglas as rg  # noqa: E402


def _m(slug_, lado, prob, confiable, **kw):
    return {"slug": slug_, "lado": lado, "prob": prob, "confiable": confiable, **kw}


def _filas(*items):
    return {f["slug"]: f for f in items}


def test_corners_titular_prefiere_linea_4_5_confiable_de_mayor_prob():
    filas = _filas(_m("corners_local_mas_4.5", "local", 0.62, True), _m("corners_visita_mas_4.5", "visita", 0.71, True),
                   _m("corners_local_mas_5.5", "local", 0.90, True))
    t = rg.corners_titular(filas, "A", "B")
    assert (t["slug"], t["equipo"], t["regla"], t["confiable"], t["prob"]) == ("corners_visita_mas_4.5", "B", "4,5", True, 0.71)
    assert t["prob_rival"] == 0.62


def test_corners_titular_otra_linea_si_no_hay_4_5_confiable():
    filas = _filas(_m("corners_local_mas_4.5", "local", 0.80, False), _m("corners_local_mas_3.5", "local", 0.85, True))
    t = rg.corners_titular(filas, "A", "B")
    assert t["regla"] == "otra_linea" and t["linea"] == 3.5 and t["confiable"]


def test_corners_titular_orientativo_sin_confiables_y_sin_pronostico():
    filas = _filas(_m("corners_local_mas_4.5", "local", 0.55, False), _m("corners_visita_mas_4.5", "visita", 0.60, False))
    t = rg.corners_titular(filas, "A", "B")
    assert t["regla"] == "orientativo" and not t["confiable"] and t["equipo"] == "B"
    assert rg.corners_titular({}, "A", "B") is None
    assert rg.corners_titular(_filas(_m("goles_mas_2.5", "partido", 0.5, False)), "A", "B") is None


def test_numero_principal_es_prob_del_modelo_y_frecuencia_es_texto_de_apoyo():
    filas = _filas(_m("corners_local_mas_4.5", "local", 0.64, True, frec_local=69.0))
    t = rg.corners_titular(filas, "Cobresal", "X")
    assert t["prob"] == 0.64 and t["frec"] == 69.0
    assert rg.frase_frecuencia("Cobresal", 4.5, 69.0, 2026) == "En 2026, Cobresal superó 4,5 córners en 69\u00a0% de sus partidos"
    assert rg.frase_frecuencia("Cobresal", 4.5, None, 2026) is None


def test_previa_muestra_prob_modelo_en_grande(sitio):
    salida, paginas = sitio
    p = next(p for p in paginas if p.tipo == "previa" and not p.contexto["jugado"] and p.contexto.get("titular"))
    html, _ = leer(salida, p.ruta)
    assert fm.pct_prob(p.contexto["titular"]["prob"]) in html


def test_fechas_vecinas_solo_a_fechas_con_pagina():
    assert rg.fechas_vecinas([9, 10, 12], 10) == (9, 12)
    assert rg.fechas_vecinas([9, 10, 12], 9) == (None, 10)
    assert rg.fechas_vecinas([9, 10, 12], 12) == (10, None)


def test_enlaces_anterior_siguiente_en_fecha(sitio):
    salida, paginas = sitio
    fechas = sorted((p for p in paginas if p.tipo == "fecha"), key=lambda p: int(p.ruta.split("/")[1]))
    assert len(fechas) >= 3
    medio, _ = leer(salida, fechas[1].ruta)
    assert fechas[0].ruta in medio and fechas[2].ruta in medio
    primero, _ = leer(salida, fechas[0].ruta)
    assert fechas[0].ruta in primero and "fecha/8/" not in primero


def test_muestra_baja_y_rango_de_dias():
    assert rg.es_muestra_baja(7, 8) and not rg.es_muestra_baja(8, 8)
    assert fm.rango_dias([]) == ""
    assert fm.rango_dias(["2026-12-05"]) == "el sábado 5 de diciembre"
    assert fm.rango_dias(["2026-12-05", "2026-12-06"]) == "entre el sábado 5 y el domingo 6 de diciembre"


def test_nota_calibracion_honesta():
    bins = [{"p": 0.50, "freq": 0.40, "n": 20}, {"p": 0.55, "freq": 0.62, "n": 20}]
    n = rg.nota_calibracion(bins, False)
    assert "Mayor desvío" in n and "casi siempre lo mismo" in n
    assert rg.nota_calibracion([], True) == ""


# ---------------------------------------------------------------- posiciones, sitemap, imagen, historial
def test_posiciones_incluye_partidos_adjudicados():
    d = sd.datos_falsos(AHORA)
    adj = d.partidos_todos[d.partidos_todos["fin_partido"] == "ADJ"]
    assert len(adj) >= 1
    temp = int(adj.iloc[0]["temporada"])
    tabla, forma, n_adj = pn.tabla_posiciones(d, temp)
    assert n_adj >= 1
    sin = replace(d, partidos_todos=d.partidos_todos[d.partidos_todos["fin_partido"] != "ADJ"])
    tabla2, _, n0 = pn.tabla_posiciones(sin, temp)
    assert n0 == 0 and tabla["pj"].sum() == tabla2["pj"].sum() + 2 * n_adj
    assert all(len(v) <= 5 for v in forma.values())


def test_sitemap_incluye_paginas_nuevas(sitio):
    salida, _ = sitio
    locs = set(re.findall(r"<loc>(.+?)</loc>", (salida / "sitemap.xml").read_text(encoding="utf-8")))
    for ruta in ("rankings/", "rankings/corners/", "rankings/tarjetas/", "rankings/arbitros/", "posiciones/",
                 "equipos/", "arbitros/", "historial/"):
        assert BASE + "/" + ruta in locs, ruta
    assert any(u.startswith(BASE + "/fecha/") for u in locs)


def test_og_image_presente_en_previas_con_imagen(sitio):
    salida, paginas = sitio
    p = next(p for p in paginas if p.tipo == "previa" and p.imagen)
    _, an = leer(salida, p.ruta)
    assert (salida / p.ruta / "compartir.png").is_file()
    assert an.metas["og:image"] == BASE + "/" + p.ruta + "compartir.png"
    assert an.metas["twitter:image"] == an.metas["og:image"]
    assert an.metas["twitter:card"] == "summary_large_image"


def test_si_falla_la_imagen_el_build_sigue_sin_metas(tmp_path, monkeypatch, capsys):
    def roto(*a, **k):
        raise RuntimeError("sin fuente")
    monkeypatch.setattr(comp, "_dibujar", roto)
    paginas = gen.generar(tmp_path, BASE, sd.datos_falsos(AHORA), goatcounter="")
    assert not list(tmp_path.rglob("compartir.png"))
    assert all(p.imagen is None for p in paginas)
    p = next(p for p in paginas if p.tipo == "previa")
    _, an = leer(tmp_path, p.ruta)
    assert "og:image" not in an.metas and "twitter:image" not in an.metas and an.metas["twitter:card"] == "summary"
    assert "Aviso" in capsys.readouterr().err


def test_historial_vacio_sin_tabla_inventada(tmp_path):
    d = sd.datos_falsos(AHORA)
    d = replace(d, archivo=d.archivo.iloc[0:0])
    gen.generar(tmp_path, BASE, d, goatcounter="")
    html, _ = leer(tmp_path, "historial/")
    assert "Aún no hay partidos archivados" in html and "Dijimos y pasó," not in html


def test_historial_resume_confiables_y_calibracion(sitio):
    salida, _ = sitio
    html, _ = leer(salida, "historial/")
    assert "¿Qué tan bueno es el modelo?" in html and "Si dijimos 70" in html and "Veredicto por mercado" in html


def test_verificacion_google_solo_si_hay_variable(tmp_path, monkeypatch):
    d = sd.datos_falsos(AHORA)
    monkeypatch.delenv("GOOGLE_SITE_VERIFICATION", raising=False)
    gen.generar(tmp_path / "a", BASE, d, goatcounter="")
    assert "google-site-verification" not in (tmp_path / "a" / "index.html").read_text()
    monkeypatch.setenv("GOOGLE_SITE_VERIFICATION", "abc123")
    gen.generar(tmp_path / "b", BASE, d, goatcounter="")
    assert "google-site-verification" in (tmp_path / "b" / "index.html").read_text()
    assert "abc123" in (tmp_path / "b" / "index.html").read_text()


def test_tabla_js_solo_en_rankings(sitio):
    salida, paginas = sitio
    assert (salida / "tabla.js").is_file()
    for p in paginas:
        _, an = leer(salida, p.ruta)
        con_js = any((s.get("src") or "").endswith("tabla.js") for s in an.scripts)
        assert con_js == (p.tipo == "ranking"), p.ruta


def test_migas_en_paginas_nuevas(sitio):
    salida, _ = sitio
    _, an = leer(salida, "rankings/corners/")
    assert [o["@type"] for o in an.ld].count("BreadcrumbList") == 1


def test_aviso_corto_bajo_la_cabecera_y_junto_a_los_numeros(sitio):
    salida, paginas = sitio
    corto = juego_responsable.TEXTO_CORTO_SITIO
    assert "+18" not in corto
    for p in paginas:
        html, _ = leer(salida, p.ruta)
        assert html.count(corto) >= 1, p.ruta
        assert html.index("</header>") < html.index('class="jr-franja"') < html.index("<main"), p.ruta
    html, _ = leer(salida, "")
    assert html.count(corto) == 2
    assert html.index("Lo más destacado de la fecha") < html.index('class="jr-c"') < html.index('id="fecha"')
    futura = next(p for p in paginas if p.tipo == "previa" and not p.contexto["jugado"])
    html, _ = leer(salida, futura.ruta)
    assert html.count(corto) == 2
    assert html.index("La previa en 30 segundos") < html.index('class="jr-c"') < html.index('class="k3"')


def test_imagen_compartir_con_el_texto_nuevo():
    assert "Modelo estadístico, no predice el futuro" in Path(comp.__file__).read_text(encoding="utf-8")


# ------------------------------------------------ etiqueta «Mejor que el promedio» (ya no «Confiable»)
def _sin_atributos_internos(html: str) -> str:
    """El HTML sin atributos ``class``/``id``/``data-*``/``href`` (nombres internos) ni ``<style>``/``<script>``."""
    html = re.sub(r"<(style|script)\b.*?</\1>", "", html, flags=re.S)
    return re.sub(r"""\s(?:class|id|href|data-[\w-]+)=("[^"]*"|'[^']*')""", "", html)


def test_ninguna_pagina_dice_confiable_a_la_vista(sitio):
    salida, paginas = sitio
    for p in paginas:
        html, _ = leer(salida, p.ruta)
        assert "onfiable" not in _sin_atributos_internos(html), p.ruta


def test_la_previa_trae_la_leyenda_de_la_etiqueta(sitio):
    salida, paginas = sitio
    ley = ("en pruebas con partidos pasados, el modelo predijo este mercado algo mejor que el promedio de la liga. "
           "No significa que vaya a acertar ni es una recomendación de apuesta.")
    previas = [p for p in paginas if p.tipo == "previa"]
    assert previas
    for p in previas:
        html, _ = leer(salida, p.ruta)
        if "Mejor que el promedio" in html:
            assert ley in html, p.ruta
    historial, _ = leer(salida, "historial/")
    assert "predijo mejor que dos referencias simples (el promedio de la liga y el de la liga según local o visita)" in historial


def test_insignia_de_la_imagen_para_compartir_dice_mejor_que_el_promedio():
    import inspect
    assert "Mejor que el promedio" in inspect.getsource(comp._insignia)
    assert "Confiable" not in inspect.getsource(comp)
