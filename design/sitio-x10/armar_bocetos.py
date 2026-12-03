"""Arma los 6 bocetos HTML del rediseño x10 a partir de ``datos-reales.json`` (y ``escudos-56px.json``).

Uso: python design/sitio-x10/armar_bocetos.py        (genera 01..06 en esta carpeta; sin red, sin base de datos)
Los datos salen de ``volcar_datos.py``. Cada HTML es autocontenido (CSS inline, escudos como data URI, sin frameworks).
"""
from __future__ import annotations

import json
import re
from html import escape as h
from pathlib import Path

AQUI = Path(__file__).resolve().parent
D = json.loads((AQUI / "datos-reales.json").read_text(encoding="utf-8"))
ESC = json.loads((AQUI / "escudos-56px.json").read_text(encoding="utf-8"))
URL_LAB = "https://modelo-xg-chile.streamlit.app"
URL_SITIO = "velezcanizares.github.io/modelo-xg"
AVISO = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", D["juego_responsable"])
NB = " "

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
MESES_L = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
           "noviembre", "diciembre"]
DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
DIAS_L = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


# ------------------------------------------------------------------ formato (coma decimal, % con espacio duro)
def n(x, d=1):
    return "—" if x is None else f"{x:.{d}f}".replace(".", ",")


def pc(x, d=0):
    """Probabilidad 0-1 -> '64 %'."""
    return "—" if x is None else f"{x * 100:.{d}f}".replace(".", ",") + NB + "%"


def pp(x, d=1):
    """Porcentaje ya en 0-100."""
    return "—" if x is None else f"{x:.{d}f}".replace(".", ",") + NB + "%"


def sg(x, d=3):
    return "—" if x is None else ("+" if x >= 0 else "−") + f"{abs(x):.{d}f}".replace(".", ",")


def fecha_corta(iso):
    import datetime as dt
    f = dt.date.fromisoformat(iso)
    return f"{DIAS[f.weekday()]} {f.day} {MESES[f.month - 1]}"


def fecha_larga(iso):
    import datetime as dt
    f = dt.date.fromisoformat(iso)
    return f"{DIAS_L[f.weekday()]} {f.day} de {MESES_L[f.month - 1]}"


def slug(s):
    import unicodedata
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", s.lower().replace("'", "")).strip("-")


CORTO = {"Deportes La Serena": "La Serena", "Deportes Limache": "Limache", "Deportes Concepción": "D. Concepc.",
         "Unión La Calera": "U. La Calera", "U. de Concepción": "U. de Conce.", "Audax Italiano": "Audax Italiano"}


def corto(t):
    return CORTO.get(t, t)


# ------------------------------------------------------------------ datos derivados
PART = D["partidos"]


def mercado(p, s):
    return next(m for m in p["mercados"] if m["slug"] == s)


def clave(p):
    """Señal confiable de córners del partido: el equipo con más probabilidad de superar 4,5."""
    ml, mv = mercado(p, "corners_local_mas_4.5"), mercado(p, "corners_visita_mas_4.5")
    if ml["prob"] >= mv["prob"]:
        return {"eq": p["local"], "prob": ml["prob"], "freq": ml["frec_local"], "otro": p["visita"], "p_otro": mv["prob"],
                "liga": ml["liga"], "lado": "local"}
    return {"eq": p["visita"], "prob": mv["prob"], "freq": mv["frec_visita"], "otro": p["local"], "p_otro": ml["prob"],
            "liga": mv["liga"], "lado": "visita"}


def total_corners(p):
    return p["lambda"]["corners"]["local"] + p["lambda"]["corners"]["visita"]


PREVIA = next(p for p in PART if p["local"] == "Cobresal" and p["visita"] == "Colo-Colo")
ACTUALIZADO = "3 dic 2026, " + D["generado"].split(" ")[1] + " h"
CONF = set(D["confiables"])


# ------------------------------------------------------------------ CSS compartido
CSS = """
:root{--ac:#1d5fa8;--ac-soft:#e8f0fa;--tx:#1b2430;--mu:#556070;--bg:#f5f7fa;--wh:#fff;--bd:#dde2ea;--ctl:#8793a1;--tr:#eef1f5;
 --ok:#1d6b3c;--ok-bg:#e7f4ec;--ok-bd:#8cc7a1;--or:#7a4a00;--or-bg:#fdf2df;--or-bd:#a86a12;--bad:#a32121;--bad-bg:#fbe9e9;
 --loc:#1d5fa8;--vis:#c2410c;--liga:#8793a1;--mod:#2f3b4d;--hero:#0f2742}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--ac:#7fb0ea;--ac-soft:#1c2b3f;--tx:#e8edf3;--mu:#a3afbd;--bg:#12171d;--wh:#1a212a;--bd:#2c3642;--ctl:#6f7c8b;--tr:#222b36;
 --ok:#6fcf97;--ok-bg:#16301f;--ok-bd:#2f6b46;--or:#f0c070;--or-bg:#33260f;--or-bd:#a86a12;--bad:#f08080;--bad-bg:#3a1b1b;
 --loc:#5aa0e6;--vis:#e5733a;--liga:#6f7c8b;--mod:#cbd5e1;--hero:#0b1a2e}}
*{box-sizing:border-box}
html{scroll-behavior:smooth;-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--tx);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
a{color:var(--ac)}
a:focus-visible,summary:focus-visible,button:focus-visible{outline:3px solid var(--ac);outline-offset:2px}
.salto{position:absolute;left:8px;top:-60px;background:var(--wh);padding:8px 12px;border:2px solid var(--ac);z-index:20}
.salto:focus{top:8px}
.w{max-width:1040px;margin:0 auto;padding:0 16px}
.boceto{background:var(--hero);color:#cfe0f5;font-size:.72rem;text-align:center;padding:4px 8px;letter-spacing:.02em}
/* tipografía: 12 / 13 / 14 / 16 / 20 / 24 / 36 */
h1{font-size:1.5rem;line-height:1.2;margin:0 0 6px}
h2{font-size:1.25rem;line-height:1.25;margin:0 0 6px}
h3{font-size:1rem;margin:0 0 4px}
p{margin:0 0 8px}
.mu{color:var(--mu)}.s{font-size:.8125rem}.xs{font-size:.75rem}
.sec{padding:14px 0 0;scroll-margin-top:52px}
.sec>h2{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.lead{color:var(--mu);font-size:.875rem;margin-bottom:10px}
/* cabecera global */
.cab{background:var(--wh);border-bottom:1px solid var(--bd)}
.cab.fija{position:sticky;top:0;z-index:10}
.cab-f{display:flex;align-items:center;gap:4px;min-height:48px}
.marca{font-weight:800;color:var(--tx);text-decoration:none;display:inline-flex;align-items:center;gap:6px;margin-right:6px;white-space:nowrap}
.marca i{display:inline-block;width:22px;height:22px;border-radius:6px;background:var(--ac);position:relative}
.marca i::after{content:"";position:absolute;inset:6px;border:2px solid #fff;border-radius:50%}
.nav{display:flex;gap:2px;overflow-x:auto;scrollbar-width:none;flex:1}
.nav::-webkit-scrollbar{display:none}
.nav a{color:var(--mu);text-decoration:none;font-size:.875rem;font-weight:600;padding:12px 9px;white-space:nowrap;border-bottom:3px solid transparent}
.nav a[aria-current]{color:var(--ac);border-bottom-color:var(--ac)}
.nav a:hover{color:var(--tx)}
.lab{font-size:.8125rem;font-weight:700;text-decoration:none;white-space:nowrap;display:none}
@media (min-width:720px){.lab{display:inline}.nav a{padding:14px 12px}}
/* mini-nav de la previa */
.mini{position:sticky;top:0;z-index:10;background:var(--wh);border-bottom:1px solid var(--bd);box-shadow:0 1px 0 rgba(0,0,0,.03)}
.mini .w{display:flex}
.mini a{flex:1;text-align:center;padding:11px 4px;font-size:.875rem;font-weight:600;text-decoration:none;color:var(--mu);border-bottom:3px solid transparent}
.mini a:hover,.mini a:focus-visible{color:var(--ac);border-bottom-color:var(--ac)}
/* escudos */
.esc{display:inline-block;width:var(--s,28px);height:var(--s,28px);background:center/contain no-repeat;flex:none;vertical-align:middle}
/* insignias */
.b{display:inline-flex;align-items:center;gap:4px;font-size:.75rem;font-weight:700;line-height:1;padding:4px 8px;border-radius:999px;white-space:nowrap;border:1px solid}
.b.ok{background:var(--ok-bg);color:var(--ok);border-color:var(--ok-bd)}
.b.or{background:var(--or-bg);color:var(--or);border-color:var(--or-bd)}
.b.re{background:var(--tr);color:var(--mu);border-color:var(--bd)}
.b.ej{background:var(--bad-bg);color:var(--bad);border-color:var(--bad)}
.b.mini-b{padding:3px 6px}
/* hero previa */
.hero{background:var(--wh);border-bottom:1px solid var(--bd);padding:10px 0 10px}
.hero .meta{font-size:.8125rem;color:var(--mu);margin:0 0 10px;text-transform:uppercase;letter-spacing:.05em}
.vs{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:8px}
.eq{display:flex;flex-direction:column;align-items:center;text-align:center;gap:4px;font-weight:800;font-size:1.0625rem;line-height:1.2}
.vs .x{color:var(--mu);font-weight:600;font-size:.875rem}
.datos{display:flex;flex-wrap:wrap;justify-content:center;gap:2px 14px;margin:12px 0 0;font-size:.8125rem;color:var(--mu)}
.datos strong{color:var(--tx)}
/* tarjetas 30 segundos */
.k3{display:grid;gap:10px}
.k{background:var(--wh);border:1px solid var(--bd);border-radius:12px;padding:12px 14px}
.k.ok{border-color:var(--ok-bd);border-top:4px solid var(--ok);box-shadow:0 1px 0 var(--ok-bg)}
.k.or{border-top:4px solid var(--or-bd)}
.k2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.k2 .big{flex-direction:column;gap:0;margin-bottom:4px}.k2 .big .num{font-size:1.75rem}.k2 .big .txt{font-size:.8125rem;font-weight:600;color:var(--mu)}
.k2 .k{padding:10px 10px}.k2 .b{font-size:.625rem;padding:3px 5px}.k2 .k-h h3{letter-spacing:.02em;font-size:.6875rem}
@media (min-width:860px){.k3{grid-template-columns:1.25fr 1.5fr}.k3 .k2{gap:10px}}
.k-h{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:2px}
.k-h h3{font-size:.75rem;text-transform:uppercase;letter-spacing:.07em;color:var(--mu);margin:0}
.big{display:flex;align-items:baseline;gap:8px;margin:0 0 6px;line-height:1.15}
.big .num{white-space:nowrap;font-size:2.25rem;font-weight:800;letter-spacing:-.02em}
.k.ok .big .num{color:var(--ok)}
.big .txt{font-size:1rem;font-weight:600}
.mb{display:grid;grid-template-columns:84px 1fr 42px;align-items:center;gap:6px;font-size:.8125rem;margin:3px 0}
.mb .t{height:8px;background:var(--tr);border-radius:4px;overflow:hidden}
.mb .t i{display:block;height:100%;border-radius:4px}
.mb b{text-align:right;font-weight:700}
.k .pie{font-size:.75rem;color:var(--mu);margin:6px 0 0}
@media (min-width:860px){.hero .vs{max-width:640px;margin:0 auto}}
/* gráficos */
.fig{background:var(--wh);border:1px solid var(--bd);border-radius:12px;padding:8px 12px;margin:6px 0}
.fig svg{display:block;width:100%;max-width:560px;height:auto;overflow:visible}
.fig .cap{font-size:.75rem;color:var(--mu);margin:4px 0 0}
.fig-t{font-size:.8125rem;font-weight:700;margin:0 0 2px}
svg text{font-family:inherit;fill:var(--tx);font-size:11px}
svg .mu{fill:var(--mu)}
svg .gr{stroke:var(--bd);stroke-width:1}
svg .ref{stroke:var(--mu);stroke-width:1;stroke-dasharray:3 3}
.lg{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:.75rem;color:var(--mu);margin:4px 0 0}
.lg i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px;vertical-align:-1px}
.lg u{display:inline-block;width:14px;height:0;border-top:3px solid var(--tx);margin-right:5px;vertical-align:3px}
/* grupos de mercados */
details.g{background:var(--wh);border:1px solid var(--bd);border-radius:12px;margin:8px 0;overflow:hidden}
details.g>summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:8px;padding:12px 14px;font-weight:700;min-height:48px}
details.g>summary::-webkit-details-marker{display:none}
details.g>summary::after{content:"";margin-left:auto;width:8px;height:8px;border-right:2px solid var(--mu);border-bottom:2px solid var(--mu);transform:rotate(45deg);transition:transform .15s}
details.g[open]>summary::after{transform:rotate(-135deg)}
details.g .cuenta{font-weight:400;color:var(--mu);font-size:.8125rem}
.tm{width:100%;border-collapse:collapse;font-size:.875rem}
.tm th{font-size:.75rem;font-weight:600;color:var(--mu);text-align:right;padding:4px 8px;border-top:1px solid var(--bd);background:var(--tr)}
.tm th:first-child,.tm td:first-child{text-align:left;padding-left:14px}
.tm td{padding:4px 8px;border-top:1px solid var(--bd);text-align:right;line-height:1.25}
.tm td.p{font-weight:700;position:relative}
.tm tr.cf td:first-child{box-shadow:inset 3px 0 0 var(--ok)}
.tm .sep td{background:var(--tr);font-size:.75rem;font-weight:700;color:var(--mu);text-align:left;padding:3px 14px;text-transform:uppercase;letter-spacing:.05em}
.ic{display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:50%;font-size:.75rem;font-weight:800;border:1px solid}
.ic.ok{background:var(--ok-bg);color:var(--ok);border-color:var(--ok-bd)}
.ic.or{background:var(--or-bg);color:var(--or);border-color:var(--or-bd)}
.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.leyenda{font-size:.75rem;color:var(--mu);margin:2px 0 0}
/* forma */
.fm{display:flex;align-items:center;gap:10px;background:var(--wh);border:1px solid var(--bd);border-radius:12px;padding:6px 12px;margin:6px 0}
.fm .nom{font-weight:700;flex:1;min-width:0;line-height:1.2}
.fm .nom small{display:block;font-weight:400;color:var(--mu);font-size:.75rem}
.chips{display:flex;gap:4px}
.ch{width:24px;height:24px;border-radius:6px;font-size:.75rem;font-weight:800;display:inline-flex;align-items:center;justify-content:center}
.ch.G{background:var(--ok-bg);color:var(--ok);border:1px solid var(--ok-bd)}
.ch.E{background:var(--tr);color:var(--mu);border:1px solid var(--bd)}
.ch.P{background:var(--bad-bg);color:var(--bad);border:1px solid var(--bad)}
.h2h{background:var(--wh);border:1px solid var(--bd);border-radius:12px;padding:8px 12px;margin:6px 0}
.stack{display:flex;height:22px;border-radius:6px;overflow:hidden;gap:2px;margin:6px 0 4px;font-size:.75rem;font-weight:700;color:#fff}
.stack span{display:flex;align-items:center;justify-content:center;min-width:0}
/* tarjetas partido */
.pl{display:grid;gap:10px}
@media (min-width:720px){.pl{grid-template-columns:1fr 1fr}}
@media (min-width:1000px){.pl.c3{grid-template-columns:1fr 1fr 1fr}}
.mc{display:block;background:var(--wh);border:1px solid var(--bd);border-radius:12px;padding:10px 12px;text-decoration:none;color:var(--tx)}
.mc:hover{border-color:var(--ac)}
.mc-eq{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:8px;font-weight:700;font-size:.9375rem;line-height:1.2}
.mc-eq span{display:flex;align-items:center;gap:8px;min-width:0}
.mc-eq span:last-child{justify-content:flex-end;text-align:right}
.mc-eq em{font-style:normal;font-size:.75rem;color:var(--mu);font-weight:600}
.mc-m{font-size:.75rem;color:var(--mu);margin:2px 0 6px}
.mc-k{border-top:1px dashed var(--bd);padding-top:6px;margin-top:6px}
.mc-k .mb{grid-template-columns:96px 1fr 40px}
.chip{display:inline-flex;align-items:center;gap:6px;font-size:.75rem;background:var(--tr);border-radius:6px;padding:3px 8px;margin:2px 4px 0 0}
.chip b{font-weight:800}
.dia{font-size:.8125rem;text-transform:uppercase;letter-spacing:.06em;color:var(--mu);margin:16px 0 6px;font-weight:700}
/* tablas de ranking */
.tb{width:100%;border-collapse:collapse;background:var(--wh);font-size:.875rem}
.tw{background:var(--wh);border:1px solid var(--bd);border-radius:12px;overflow:hidden}
.tb th{font-size:.75rem;font-weight:600;color:var(--mu);padding:8px 6px;text-align:right;background:var(--tr);white-space:nowrap}
.tb th button{all:unset;cursor:pointer;color:inherit;font:inherit;padding:4px 2px}
.tb th button:hover{color:var(--tx)}
.tb th[aria-sort] button{color:var(--ac);font-weight:700}
.tb td{padding:7px 6px;border-top:1px solid var(--bd);text-align:right}
.tb th.l,.tb td.l{text-align:left}
.tb .pos{width:30px;color:var(--mu);padding-left:10px;white-space:nowrap}
.tb td.eqc{text-align:left;font-weight:600;padding:6px 4px}.eqw{display:flex;align-items:center;gap:8px;line-height:1.2;min-width:0}.eqw>span:last-child{min-width:0}
.tb td,.tb th{white-space:nowrap}.tb td.eqc,.tb td.l{white-space:normal}
.tb tr{border-top:1px solid var(--bd)}
.tb .bar{display:block;height:5px;background:var(--tr);border-radius:3px;margin-top:3px;min-width:44px}
.tb .bar i{display:block;height:100%;border-radius:3px}
.hm{display:none}
@media (min-width:720px){.hm{display:table-cell}.sm{display:none!important}}
.dest{background:var(--ac-soft)}
.pts{font-weight:800}
.dots{display:flex;gap:3px;margin-top:3px}
.dots i{width:9px;height:9px;border-radius:50%;display:block}
.dots .G{background:var(--ok)}.dots .E{background:var(--ctl)}.dots .P{background:var(--bad)}
/* tarjetas informativas */
.cajas{display:grid;gap:10px}
@media (min-width:720px){.cajas{grid-template-columns:repeat(3,1fr)}}
.caja{background:var(--wh);border:1px solid var(--bd);border-radius:12px;padding:12px 14px}
.caja .nu{font-size:1.5rem;font-weight:800;line-height:1.1}
.caja .e{font-size:.75rem;text-transform:uppercase;letter-spacing:.06em;color:var(--mu);font-weight:700}
.caja p{margin:2px 0 0;font-size:.8125rem;color:var(--mu)}
.cta{display:inline-block;background:var(--ac);color:#fff;font-weight:700;text-decoration:none;border-radius:8px;padding:10px 16px}
@media (prefers-color-scheme:dark){.cta{color:#0b1220}}
.hub{display:flex;flex-wrap:wrap;gap:8px}
.hub a{display:inline-flex;align-items:center;gap:8px;background:var(--wh);border:1px solid var(--bd);border-radius:999px;padding:6px 12px 6px 8px;text-decoration:none;color:var(--tx);font-size:.875rem;font-weight:600;min-height:44px}
.hub a.t{border-radius:10px;padding:10px 14px}
.boceto-sec{border:2px dashed var(--ctl);border-radius:12px;padding:12px 14px;margin:12px 0;background:var(--wh)}
.url{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.75rem;background:var(--tr);padding:2px 6px;border-radius:4px;color:var(--mu)}
.vacio{border:2px dashed var(--ctl);border-radius:12px;padding:14px;background:var(--wh);text-align:center}
.ejemplo{position:relative;border:2px dashed var(--bad);border-radius:12px;background:var(--wh);padding:10px 12px;margin-top:10px}
.ejemplo .rib{position:absolute;top:-11px;left:12px}
/* pie */
.pie-s{margin-top:20px;border-top:1px solid var(--bd);background:var(--wh);padding:12px 0 16px;font-size:.75rem;color:var(--mu)}
.pie-s p{margin:0 0 8px}
.pie-s .l{display:flex;flex-wrap:wrap;gap:4px 16px}
.crumb{font-size:.75rem;color:var(--mu);margin:10px 0 6px}
"""


# ------------------------------------------------------------------ bloques reutilizables
def escudo(eq, s=28):
    return f'<span class="esc e-{slug(eq)}" role="img" aria-label="Escudo de {h(eq)}" style="--s:{s}px"></span>'


def css_escudos(html):
    usados = sorted(set(re.findall(r"\be-([a-z0-9-]+)\b", html)))
    por_slug = {slug(k): v for k, v in ESC.items() if v}
    return "".join(f".e-{u}{{background-image:url(data:image/png;base64,{por_slug[u]})}}" for u in usados if u in por_slug)


NAV = [("Fecha", "05-posiciones-y-fecha.html#fecha"), ("Equipos", "03-inicio-y-navegacion.html#equipos"),
       ("Árbitros", "04-rankings.html#arbitros"), ("Rankings", "04-rankings.html"),
       ("Posiciones", "05-posiciones-y-fecha.html"), ("Historial", "06-historial.html")]


def cabecera(activo=None, fija=False):
    links = "".join(f'<a href="{u}"{" aria-current=\"page\"" if t == activo else ""}>{t}</a>' for t, u in NAV)
    return (f'<div class="boceto">BOCETO x10 · datos reales al {ACTUALIZADO}</div>'
            f'<header class="cab{" fija" if fija else ""}"><div class="w cab-f">'
            f'<a class="marca" href="03-inicio-y-navegacion.html"><i aria-hidden="true"></i>Modelo xG Chile</a>'
            f'<nav class="nav" aria-label="Principal">{links}</nav>'
            f'<a class="lab" href="{URL_LAB}" rel="noopener">Laboratorio ↗</a></div></header>')


def pie():
    return (f'<footer class="pie-s"><div class="w"><p>{AVISO}</p>'
            f'<p><strong>+18.</strong> Estimaciones, no recomendaciones. Cuota justa = 1 / probabilidad, sin margen de casa.</p>'
            f'<p>Datos: FBref y ESPN · modelo Poisson · actualizado {ACTUALIZADO} (Chile).</p>'
            f'<div class="l"><a href="{URL_LAB}/previa" rel="noopener">Ver la previa interactiva ↗</a><a href="{URL_LAB}" rel="noopener">Laboratorio ↗</a>'
            f'<a href="06-historial.html">Qué tan bueno es el modelo</a>'
            f'<a href="https://github.com/velezcanizares/modelo-xg" rel="noopener">GitHub</a></div></div></footer>')


def insignia(conf, corta=False):
    if conf:
        return '<span class="b ok">✓ Confiable</span>'
    return '<span class="b or">≈ Orientativo</span>'


def ic(conf):
    return ('<span class="ic ok" title="Confiable" aria-label="Confiable">✓</span>' if conf
            else '<span class="ic or" title="Orientativo" aria-label="Orientativo">≈</span>')


def mbar(label, val, color, txt=None, maxv=1.0):
    w = max(0, min(100, val / maxv * 100))
    return (f'<div class="mb"><span>{h(label)}</span><span class="t"><i style="width:{w:.1f}%;background:{color}"></i></span>'
            f'<b>{txt or pc(val)}</b></div>')


def pagina(titulo, desc, cuerpo, og=None, extra_css="", extra_js=""):
    html = (f'<!doctype html>\n<html lang="es-CL"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{h(titulo)}</title><meta name="description" content="{h(desc)}">'
            f'<meta property="og:title" content="{h(titulo)}"><meta property="og:description" content="{h(desc)}">'
            + (f'<meta property="og:image" content="{og}"><meta name="twitter:card" content="summary_large_image">' if og else "")
            + f'<style>{CSS}{extra_css}</style>@@ESC@@</head><body><a class="salto" href="#main">Saltar al contenido</a>'
            f'{cuerpo}{extra_js}</body></html>')
    return html.replace("@@ESC@@", f"<style>{css_escudos(html)}</style>")


# ------------------------------------------------------------------ gráficos SVG
def svg_corners10(p):
    """Córners a favor (barras) y en contra (marca) de los últimos 10 partidos de cada equipo, con la línea de 4,5."""
    W, x0, ph, gap = 342, 24, 44, 24
    allv = [v for t in ("local", "visita") for r in p["ultimos10"][t] for v in (r["c_favor"], r["c_contra"])]
    vmax = max(20, max(allv))
    out, y = [], 0
    for lado, color in (("local", "var(--loc)"), ("visita", "var(--vis)")):
        eq, rows = p[lado], p["ultimos10"][lado]
        fav = sum(r["c_favor"] for r in rows) / len(rows)
        con = sum(r["c_contra"] for r in rows) / len(rows)
        base = y + 20 + ph
        sy = lambda v: base - v / vmax * ph  # noqa: E731
        out.append(f'<text x="0" y="{y + 11}" style="font-weight:700">{h(eq)}</text>'
                   f'<text x="{W}" y="{y + 11}" text-anchor="end" class="mu">prom. {n(fav)} a favor · {n(con)} en contra</text>')
        for g in (10,):
            out.append(f'<line class="gr" x1="{x0}" x2="{W}" y1="{sy(g):.1f}" y2="{sy(g):.1f}"/>'
                       f'<text class="mu" x="{x0 - 4}" y="{sy(g) + 3:.1f}" text-anchor="end">{g}</text>')
        out.append(f'<line class="gr" x1="{x0}" x2="{W}" y1="{base}" y2="{base}"/><text class="mu" x="{x0 - 4}" y="{base + 3}" text-anchor="end">0</text>')
        step = (W - 20 - x0) / 10
        bw = 15
        for i, r in enumerate(rows):
            cx = x0 + step * i + step / 2
            top = sy(r["c_favor"])
            tip = f'{"vs" if r["cond"] == "L" else "en"} {r["rival"]} ({fecha_corta(r["fecha"])}): {n(r["c_favor"], 0)} a favor, {n(r["c_contra"], 0)} en contra'
            out.append(f'<g><title>{h(tip)}</title><rect x="{cx - bw / 2:.1f}" y="{top:.1f}" width="{bw}" height="{max(base - top, 1):.1f}" rx="3" fill="{color}" opacity="{1 if r["cond"] == "L" else .62}"/>'
                       f'<line x1="{cx - bw / 2 - 2:.1f}" x2="{cx + bw / 2 + 2:.1f}" y1="{sy(r["c_contra"]):.1f}" y2="{sy(r["c_contra"]):.1f}" stroke="var(--tx)" stroke-width="2.5" stroke-linecap="round"/></g>')
        out.append(f'<line class="ref" x1="{x0}" x2="{W - 18}" y1="{sy(4.5):.1f}" y2="{sy(4.5):.1f}"/>'
                   f'<text x="{W}" y="{sy(4.5) + 3:.1f}" text-anchor="end" class="mu" style="font-size:10px">4,5</text>')
        y += 20 + ph + gap - 8
    leg = (f'<div class="lg"><span><i style="background:var(--loc)"></i><i style="background:var(--vis);margin-left:-10px"></i>A favor</span>'
           f'<span><u></u>En contra</span><span>Clara = de visita</span></div>')
    return (f'<svg viewBox="0 0 {W} {y}" role="img" aria-label="Córners a favor y en contra de los últimos 10 partidos de {h(p["local"])} y {h(p["visita"])}">'
            + "".join(out) + f'</svg>{leg}')


def svg_hbars(grupos, vmax, ref=None, ref_txt="", series=(("Modelo", "var(--mod)"), ("Temporada 2026", "var(--liga)")), fmt=n):
    """Barras horizontales agrupadas: ``grupos`` = [(etiqueta, [valor_serie1, valor_serie2])]."""
    W, x0, bh, g = 342, 90, 10, 8
    out, y = [], 4
    sx = lambda v: x0 + v / vmax * (W - x0 - 34)  # noqa: E731
    for etq, vals in grupos:
        out.append(f'<text x="0" y="{y + bh + 3}" style="font-weight:600">{h(etq)}</text>')
        for i, v in enumerate(vals):
            yy = y + i * (bh + 2)
            out.append(f'<rect x="{x0}" y="{yy}" width="{max(sx(v) - x0, 1):.1f}" height="{bh}" rx="3" fill="{series[i][1]}"/>'
                       f'<text x="{sx(v) + 5:.1f}" y="{yy + bh - 1}" style="font-weight:700;font-size:10px;paint-order:stroke;stroke:var(--wh);stroke-width:3px">{fmt(v, 2)}</text>')
        y += 2 * bh + 2 + g
    if ref is not None:
        out.append(f'<line class="ref" x1="{sx(ref):.1f}" x2="{sx(ref):.1f}" y1="0" y2="{y - g + 2}"/>'
                   "")
    leg = '<div class="lg">' + "".join(f'<span><i style="background:{c}"></i>{h(t)}</span>' for t, c in series) + (
        f'<span><u style="border-top:2px dashed var(--mu);width:12px"></u>{h(ref_txt)}</span>' if ref is not None else "") + "</div>"
    return f'<svg viewBox="0 0 {W} {y - g + 4}" role="img">' + "".join(out) + f'</svg>{leg}'


def svg_calibracion(c, titulo):
    """Probabilidad dicha (x) frente a frecuencia observada (y) por tramo, con la diagonal de calibración perfecta."""
    S, m = 300, 34
    lo, hi = .20, .90
    sx = lambda v: m + (v - lo) / (hi - lo) * (S - m - 8)  # noqa: E731
    sy = lambda v: S - m - (v - lo) / (hi - lo) * (S - m - 8)  # noqa: E731
    out = []
    for t in (.2, .3, .4, .5, .6, .7, .8, .9):
        out.append(f'<line class="gr" x1="{sx(t):.1f}" x2="{sx(t):.1f}" y1="{sy(lo):.1f}" y2="{sy(hi):.1f}"/>'
                   f'<line class="gr" x1="{sx(lo):.1f}" x2="{sx(hi):.1f}" y1="{sy(t):.1f}" y2="{sy(t):.1f}"/>'
                   f'<text class="mu" x="{sx(t):.1f}" y="{S - m + 14}" text-anchor="middle" style="font-size:10px">{int(t * 100)}</text>'
                   f'<text class="mu" x="{m - 6}" y="{sy(t) + 3:.1f}" text-anchor="end" style="font-size:10px">{int(t * 100)}</text>')
    out.append(f'<line x1="{sx(lo):.1f}" y1="{sy(lo):.1f}" x2="{sx(hi):.1f}" y2="{sy(hi):.1f}" stroke="var(--mu)" stroke-width="1.5" stroke-dasharray="5 4"/>')
    pts = [(sx(b["p"]), sy(min(max(b["freq"], lo), hi))) for b in c["bins"]]
    out.append('<polyline fill="none" stroke="var(--ac)" stroke-width="2" points="' + " ".join(f"{a:.1f},{b:.1f}" for a, b in pts) + '"/>')
    for b, (a, yv) in zip(c["bins"], pts):
        out.append(f'<g><title>Dijo {pc(b["p"])} · pasó {pc(b["freq"])} · {b["n"]} partidos</title>'
                   f'<circle cx="{a:.1f}" cy="{yv:.1f}" r="5" fill="var(--ac)" stroke="var(--wh)" stroke-width="2"/></g>')
    out.append(f'<text x="{(m + S) / 2:.0f}" y="{S - 2}" text-anchor="middle" class="mu" style="font-size:11px">Probabilidad que dijo el modelo (%)</text>'
               f'<text transform="translate(10 {S / 2 - 10}) rotate(-90)" text-anchor="middle" class="mu" style="font-size:11px">Frecuencia real (%)</text>'
               f'<text x="{sx(.70):.0f}" y="{sy(.60) + 16:.0f}" class="mu" style="font-size:10px" transform="rotate(-38 {sx(.70):.0f} {sy(.60) + 16:.0f})">calibración perfecta</text>')
    return f'<svg viewBox="0 0 {S} {S}" role="img" aria-label="{h(titulo)}">' + "".join(out) + "</svg>"


# ------------------------------------------------------------------ 01 previa
def etq_corta(m, L, V):
    s = m["slug"]
    if s == "ambos_marcan":
        return "Ambos marcan"
    num = s.split("_")[-1].replace(".", ",")
    suf = {"corners": "", "tarjetas": " tarj.", "goles": " goles"}[s.split("_")[0]]
    if m["lado"] == "partido":
        return f"Total +{num}{suf}"
    return f"{L if m['lado'] == 'local' else V} +{num}{suf}"


def tabla_grupo(p, slugs, ordenar=True):
    L, V = corto(p["local"]), corto(p["visita"])
    ms = [mercado(p, s) for s in slugs]
    ms.sort(key=lambda m: (not m["confiable"]) if ordenar else 0)
    filas, ult = [], None
    for m in ms:
        if ordenar and ult is not None and ult != m["confiable"] and ult:
            filas.append('<tr class="sep"><td colspan="4">Orientativos</td></tr>')
        ult = m["confiable"]
        corto_e = etq_corta(m, L, V)
        pr = m["prob"]
        filas.append(f'<tr class="{"cf" if m["confiable"] else ""}"><td>{h(corto_e)}</td>'
                     f'<td class="p" style="background:linear-gradient(90deg,{"var(--ok-bg)" if m["confiable"] else "var(--tr)"} {pr * 100:.0f}%,transparent {pr * 100:.0f}%)">{pc(pr, 1)}</td>'
                     f'<td>{h(m["cuota"])}</td><td>{ic(m["confiable"])}</td></tr>')
    head = '<tr><th scope="col">Mercado</th><th scope="col">Prob.</th><th scope="col" title="Cuota justa = 1 / probabilidad">Cuota</th><th scope="col"><span class="vh">Veredicto</span></th></tr>'
    return f'<table class="tm"><thead>{head}</thead><tbody>{"".join(filas)}</tbody></table>'


def construir_previa():
    p = PREVIA
    L, V = p["local"], p["visita"]
    k = clave(p)
    ml, mv = mercado(p, "corners_local_mas_4.5"), mercado(p, "corners_visita_mas_4.5")
    t45, g25, amb = mercado(p, "tarjetas_mas_4.5"), mercado(p, "goles_mas_2.5"), mercado(p, "ambos_marcan")
    lam = p["lambda"]
    ref = p["referencia_tarjetas"]["temporada"]
    ct = {r["fila"]: r for r in p["corners_tarjetas"]}
    gt = {r["fila"]: r for r in p["goles_tabla"]}
    liga_ct, liga_gt = ct["Liga (promedio por equipo)"], gt["Liga (promedio por equipo)"]
    col = lambda eq: "var(--loc)" if eq == L else "var(--vis)"  # noqa: E731

    cards = f"""
<div class="k3">
 <article class="k ok" aria-labelledby="k-c">
  <div class="k-h"><h3 id="k-c">Córners</h3>{insignia(True)}</div>
  <p class="big"><span class="num">{pc(k['prob'])}</span><span class="txt">{h(k['eq'])} supera 4,5 córners</span></p>
  {mbar(corto(L), ml['prob'], 'var(--loc)')}{mbar(corto(V), mv['prob'], 'var(--vis)')}{mbar('Liga', k['liga'] / 100, 'var(--liga)', pp(k['liga'], 0))}
  <p class="pie">Esperados: {h(L)} {n(lam['corners']['local'])} · {h(V)} {n(lam['corners']['visita'])}. En 2026, {h(k['eq'])} superó 4,5 en {pp(k['freq'], 0)} de sus partidos. <a href="#corners">Detalle ↓</a></p>
 </article>
 <div class="k2">
 <article class="k or" aria-labelledby="k-t">
  <div class="k-h"><h3 id="k-t">Tarjetas</h3>{insignia(False)}</div>
  <p class="big"><span class="num">{pc(t45['prob'])}</span><span class="txt">más de 4,5</span></p>
  <p class="pie" style="margin:0">Liga: {pp(t45['liga'], 0)}. Árbitro por confirmar.</p>
 </article>
 <article class="k or" aria-labelledby="k-g">
  <div class="k-h"><h3 id="k-g">Goles</h3>{insignia(False)}</div>
  <p class="big"><span class="num">{pc(g25['prob'])}</span><span class="txt">más de 2,5</span></p>
  <p class="pie" style="margin:0">Liga: {pp(g25['liga'], 0)}. Ambos marcan {pc(amb['prob'])}.</p>
 </article>
 </div>
</div>"""

    sec_corners = f"""
<section class="sec" id="corners" aria-labelledby="h-c">
 <h2 id="h-c">Córners {insignia(True)}</h2>
 <figure class="fig" style="margin-left:0;margin-right:0"><p class="fig-t">Córners en los últimos 10 partidos</p>{svg_corners10(p)}</figure>
 <details class="g" open><summary>Córners <span class="cuenta">9 mercados · 5 confiables</span></summary>
  {tabla_grupo(p, ['corners_local_mas_3.5', 'corners_local_mas_4.5', 'corners_local_mas_5.5', 'corners_visita_mas_3.5', 'corners_visita_mas_4.5', 'corners_visita_mas_5.5', 'corners_mas_8.5', 'corners_mas_9.5', 'corners_mas_10.5'])}
 </details>
 <p class="leyenda">{ic(True)} Confiable (superó a las dos referencias) · {ic(False)} Orientativo. Cuota justa = 1 / prob.</p>
</section>"""

    sec_tarj = f"""
<section class="sec" id="tarjetas" aria-labelledby="h-t">
 <h2 id="h-t">Tarjetas {insignia(False)}</h2>
 <figure class="fig" style="margin-left:0;margin-right:0"><p class="fig-t">Tarjetas esperadas por equipo (por partido)</p>
 {svg_hbars([(corto(L), [lam['tarjetas']['local'], ct[L]['tarjetas_pp']]), (corto(V), [lam['tarjetas']['visita'], ct[V]['tarjetas_pp']])], 4, ref=liga_ct['tarjetas_pp'], ref_txt='Liga ' + n(liga_ct['tarjetas_pp']))}
 <p class="cap">Árbitro por confirmar: al designarse, aquí irá su promedio.</p></figure>
 <details class="g"><summary>Tarjetas <span class="cuenta">7 mercados · 0 confiables</span></summary>
  {tabla_grupo(p, ['tarjetas_mas_3.5', 'tarjetas_mas_4.5', 'tarjetas_mas_5.5', 'tarjetas_local_mas_1.5', 'tarjetas_local_mas_2.5', 'tarjetas_visita_mas_1.5', 'tarjetas_visita_mas_2.5'], False)}
 </details>
</section>"""

    sec_goles = f"""
<section class="sec" id="goles" aria-labelledby="h-g">
 <h2 id="h-g">Goles {insignia(False)}</h2>
 <figure class="fig" style="margin-left:0;margin-right:0"><p class="fig-t">Goles esperados por equipo</p>
 {svg_hbars([(corto(L), [lam['goles']['local'], gt[L]['gf_pp']]), (corto(V), [lam['goles']['visita'], gt[V]['gf_pp']])], 2.6, ref=liga_gt['gf_pp'], ref_txt='Liga ' + n(liga_gt['gf_pp']))}
</figure>
 <details class="g"><summary>Goles <span class="cuenta">8 mercados · 0 confiables</span></summary>
  {tabla_grupo(p, ['goles_mas_1.5', 'goles_mas_2.5', 'goles_mas_3.5', 'ambos_marcan', 'goles_local_mas_0.5', 'goles_local_mas_1.5', 'goles_visita_mas_0.5', 'goles_visita_mas_1.5'], False)}
 </details>
</section>"""

    def fila_forma(eq, rows, g):
        res = [r["resultado"] for r in rows[::-1]]
        cnt = {x: res.count(x) for x in "GEP"}
        return (f'<div class="fm">{escudo(eq, 32)}<div class="nom">{h(eq)}<small>{cnt["G"]}G {cnt["E"]}E {cnt["P"]}P</small></div>'
                f'<div class="chips" role="img" aria-label="Últimos 5, del más antiguo al más reciente: {" ".join(res)}">'
                + "".join(f'<span class="ch {x}">{x}</span>' for x in res) + '</div></div>')

    hh = p["h2h"]["resumen"]
    tot = hh["victorias_local"] + hh["empates"] + hh["victorias_visita"]
    u = p["h2h"]["partidos"][0]
    sec_forma = f"""
<section class="sec" id="forma" aria-labelledby="h-f">
 <h2 id="h-f">Forma y cara a cara</h2>
 {fila_forma(L, p['forma']['local'], gt[L])}{fila_forma(V, p['forma']['visita'], gt[V])}
 <div class="h2h"><h3>Cara a cara · {tot} partidos</h3>
  <div class="stack" role="img" aria-label="{h(L)} {hh['victorias_local']} triunfos, {hh['empates']} empates, {h(V)} {hh['victorias_visita']} triunfos">
   <span style="flex:{hh['victorias_local']};background:var(--loc)">{hh['victorias_local']}</span><span style="flex:{hh['empates']};background:var(--ctl)">{hh['empates']}</span><span style="flex:{hh['victorias_visita']};background:var(--vis)">{hh['victorias_visita']}</span></div>
  <p class="xs mu" style="margin:0">{n(hh['goles_pp'])} goles por partido; {pp(hh['pct_mas_2_5'], 0)} con más de 2,5. Último: {h(u['local'])} {u['marcador']} {h(u['visita'])}.</p></div>
</section>"""

    hero = f"""
<section class="hero" aria-labelledby="h1"><div class="w">
 <p class="meta">Primera División 2026 · Jornada {p['jornada']}</p>
 <h1 class="vh" id="h1">{h(L)} vs {h(V)}: pronóstico, córners y tarjetas</h1>
 <div class="vs" aria-hidden="false"><div class="eq">{escudo(L, 48)}{h(L)}</div><span class="x">vs</span><div class="eq">{escudo(V, 48)}{h(V)}</div></div>
 <p class="datos"><span><strong>{fecha_larga(p['dia'])}</strong> · {p['hora']} h (Chile)</span><span>{h(p['estadio'])}</span><span>Árbitro: <strong>por confirmar</strong></span></p>
</div></section>"""

    cuerpo = f"""{cabecera()}
{hero}
<nav class="mini" aria-label="En esta página"><div class="w"><a href="#corners">Córners</a><a href="#tarjetas">Tarjetas</a><a href="#goles">Goles</a><a href="#forma">Forma</a></div></nav>
<main id="main" class="w">
 <section class="sec ancha" aria-labelledby="h-30"><h2 id="h-30">La previa en 30 segundos</h2>{cards}</section>
 {sec_corners}{sec_tarj}{sec_goles}{sec_forma}
</main>{pie()}"""
    return pagina(f"{L} vs {V}: pronóstico, córners y tarjetas · {fecha_corta(p['dia'])}",
                  f"Previa de {L} vs {V}: {k['eq']} tiene {pc(k['prob'])} de superar 4,5 córners (confiable); tarjetas y goles como contexto.",
                  cuerpo, og="02-imagen-compartir.png", extra_css=".sec{max-width:820px}.sec.ancha{max-width:none}")


# ------------------------------------------------------------------ 02 imagen para compartir
def construir_imagen():
    p = PREVIA
    L, V = p["local"], p["visita"]
    k = clave(p)
    t45, g25 = mercado(p, "tarjetas_mas_4.5"), mercado(p, "goles_mas_2.5")
    css = """
:root{--hero:#0f2742}
html,body{margin:0;background:#0f2742}
.c{width:1200px;height:630px;position:relative;overflow:hidden;color:#fff;font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;font-variant-numeric:tabular-nums;
 background:radial-gradient(900px 500px at 85% -10%,#1d5fa8 0%,rgba(29,95,168,0) 70%),linear-gradient(160deg,#0f2742,#0a1b30)}
.top{position:absolute;left:56px;right:56px;top:40px;display:flex;justify-content:space-between;align-items:center;font-size:22px;color:#b9cfe9;letter-spacing:.04em;text-transform:uppercase;font-weight:600}
.marca{display:flex;align-items:center;gap:12px;color:#fff;font-weight:800;text-transform:none;font-size:26px;letter-spacing:0}
.marca i{width:30px;height:30px;border-radius:8px;background:#1d5fa8;position:relative;display:block}
.marca i::after{content:"";position:absolute;inset:8px;border:3px solid #fff;border-radius:50%}
.duelo{position:absolute;left:56px;right:56px;top:100px;display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:28px}
.eq{display:flex;align-items:center;gap:22px;font-size:50px;font-weight:800;line-height:1.05}
.eq.v{justify-content:flex-end;text-align:right}
.eq .esc{--s:112px!important}
.vs{font-size:26px;color:#8fb0d6;font-weight:600}
.cuando{position:absolute;left:56px;right:56px;top:236px;text-align:center;font-size:28px;color:#d6e4f6;font-weight:600}
.tres{position:absolute;left:56px;right:56px;top:290px;display:grid;grid-template-columns:1.2fr 1fr 1fr;gap:20px}
.t{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.18);border-radius:20px;padding:18px 26px;height:218px;display:flex;flex-direction:column}
.t.ok{background:#e7f4ec;color:#10331f;border:0;box-shadow:0 0 0 4px #6fcf97}
.t .e{font-size:22px;text-transform:uppercase;letter-spacing:.1em;font-weight:700;opacity:.85}
.t .nu{font-size:84px;font-weight:800;line-height:1;letter-spacing:-.03em;margin:6px 0 4px}
.t .d{font-size:24px;line-height:1.2;font-weight:600;flex:1}
.b{align-self:flex-start;font-size:20px;font-weight:800;border-radius:999px;padding:6px 14px;border:2px solid}
.b.ok{background:#1d6b3c;color:#fff;border-color:#1d6b3c}
.b.or{background:#fdf2df;color:#7a4a00;border-color:#a86a12}
.pie{position:absolute;left:56px;right:56px;bottom:22px;display:flex;justify-content:space-between;align-items:center;font-size:22px;color:#b9cfe9}
.pie b{color:#fff}
"""
    cuerpo = f"""<div class="c">
 <div class="top"><div class="marca"><i></i>Modelo xG Chile</div><div>Primera División · Jornada {p['jornada']}</div></div>
 <div class="duelo"><div class="eq">{escudo(L, 112)}<span>{h(L)}</span></div><div class="vs">vs</div><div class="eq v"><span>{h(V)}</span>{escudo(V, 112)}</div></div>
 <div class="cuando">{fecha_larga(p['dia']).capitalize()} · {p['hora']} h (Chile) · {h(p['estadio'])}</div>
 <div class="tres">
  <div class="t ok"><div class="e">Córners</div><div class="nu">{pc(k['prob'])}</div><div class="d">{h(k['eq'])} supera 4,5 córners</div><span class="b ok">✓ Confiable</span></div>
  <div class="t"><div class="e">Tarjetas</div><div class="nu">{pc(t45['prob'])}</div><div class="d">más de 4,5 tarjetas</div><span class="b or">≈ Orientativo</span></div>
  <div class="t"><div class="e">Goles</div><div class="nu">{pc(g25['prob'])}</div><div class="d">más de 2,5 goles</div><span class="b or">≈ Orientativo</span></div>
 </div>
 <div class="pie"><b>{URL_SITIO}</b><span>+18 · Estimaciones, no recomendaciones</span></div>
</div>"""
    html = (f'<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=1200">'
            f'<title>Imagen para compartir · {h(L)} vs {h(V)}</title><style>{css}</style>@@ESC@@</head><body>{cuerpo}</body></html>')
    return html.replace("@@ESC@@", f"<style>.esc{{display:inline-block;width:var(--s);height:var(--s);background:center/contain no-repeat;flex:none}}{css_escudos(html)}</style>")


# ------------------------------------------------------------------ 03 inicio
def tarjeta_partido(p, completo=False):
    k = clave(p)
    ml, mv = mercado(p, "corners_local_mas_4.5"), mercado(p, "corners_visita_mas_4.5")
    base = f"""<a class="mc" href="01-previa.html">
 <div class="mc-eq"><span>{escudo(p['local'], 30)}{h(p['local'])}</span><em>vs</em><span>{h(p['visita'])}{escudo(p['visita'], 30)}</span></div>
 <p class="mc-m">{p['hora']} h · {h(p['estadio'])}</p>
 <div class="mc-k"><div class="xs mu" style="display:flex;justify-content:space-between;align-items:center"><span>Córners · más de 4,5</span>{insignia(True)}</div>
  {mbar(corto(p['local']).replace(" Italiano", ""), ml['prob'], 'var(--loc)')}{mbar(corto(p['visita']).replace(" Italiano", ""), mv['prob'], 'var(--vis)')}"""
    if completo:
        t, g = mercado(p, "tarjetas_mas_4.5"), mercado(p, "goles_mas_2.5")
        base += (f'<div><span class="chip">Tarjetas +4,5 <b>{pc(t["prob"])}</b> ≈</span>'
                 f'<span class="chip">Goles +2,5 <b>{pc(g["prob"])}</b> ≈</span></div>')
    return base + "</div></a>"


def grupos_por_dia(completo=False):
    out, dias = [], []
    for p in PART:
        if p["dia"] not in dias:
            dias.append(p["dia"])
    for dia in dias:
        ps = [p for p in PART if p["dia"] == dia]
        out.append(f'<h3 class="dia">{fecha_larga(dia)}</h3><div class="pl c3">' + "".join(tarjeta_partido(p, completo) for p in ps) + "</div>")
    return "".join(out)


def construir_inicio():
    mas = max(PART, key=total_corners)
    mejor = max(((p, m) for p in PART for m in p["mercados"] if m["confiable"]), key=lambda x: x[1]["prob"])
    arb = max((a for a in D["ranking_arbitros"] if not a["muestra_baja"]), key=lambda a: a["tarjetas_pp"])
    p_m, m_m = mejor
    eq_m = p_m["local"] if m_m["lado"] == "local" else p_m["visita"]
    linea = re.search(r"más de ([\d,]+)", m_m["etiqueta"]).group(1)
    destacados = f"""
<div class="cajas">
 <div class="caja"><span class="e">Más córners esperados</span><div class="nu">{n(total_corners(mas))}</div>
  <p><a href="01-previa.html">{h(mas['local'])} vs {h(mas['visita'])}</a> · promedio de la liga {n(D['liga_kpis']['corners_pp'])}</p></div>
 <div class="caja"><span class="e">Señal confiable más alta</span><div class="nu" style="color:var(--ok)">{pc(m_m['prob'])}</div>
  <p>{h(eq_m)} supera {linea} córners ({h(p_m['local'])} vs {h(p_m['visita'])}) {insignia(True)}</p></div>
 <div class="caja"><span class="e">Árbitro más estricto de 2026</span><div class="nu">{n(arb['tarjetas_pp'])}</div>
  <p><a href="04-rankings.html#arbitros">{h(arb['arbitro'])}</a>: tarjetas por partido en {arb['partidos']} partidos. Designaciones de la fecha por confirmar.</p></div>
</div>"""
    equipos = "".join(f'<a href="#equipos">{escudo(r["equipo"], 24)}{h(r["equipo"])}</a>' for r in sorted(D["posiciones"], key=lambda r: r["equipo"]))
    ok_n = len(CONF)
    cuerpo = f"""{cabecera(None, True)}
<main id="main" class="w">
 <section style="padding-top:16px" aria-labelledby="h1">
  <p class="xs mu" style="text-transform:uppercase;letter-spacing:.06em;margin:0 0 4px">Primera División de Chile · Fecha 30</p>
  <h1 id="h1">Pronósticos de córners, tarjetas y goles de la próxima fecha</h1>
  <p class="lead" style="margin-bottom:8px">8 partidos entre el sáb 5 y el dom 6 de diciembre. Un modelo estadístico validado: {ok_n} de sus 24 mercados son <a href="06-historial.html">confiables</a>, todos de córners por equipo.</p>
 </section>
 <section class="sec" aria-labelledby="h-d" style="padding-top:8px"><h2 id="h-d">Lo más destacado de la fecha</h2>{destacados}</section>
 <section class="sec" id="fecha" aria-labelledby="h-p"><h2 id="h-p">Partidos de la fecha 30</h2>
  <p class="lead">Probabilidad de que cada equipo supere 4,5 córners. Árbitros por confirmar. <a href="05-posiciones-y-fecha.html#fecha">Ver la fecha completa →</a></p>
  {grupos_por_dia()}</section>
 <section class="sec" id="explora" aria-labelledby="h-e"><h2 id="h-e">Explora</h2>
  <div class="hub"><a class="t" href="04-rankings.html"><strong>Rankings</strong> córners, tarjetas, árbitros</a><a class="t" href="05-posiciones-y-fecha.html"><strong>Posiciones</strong> tabla 2026</a><a class="t" href="06-historial.html"><strong>Historial</strong> ¿qué tan bueno es el modelo?</a></div></section>
 <section class="sec" id="equipos" aria-labelledby="h-eq"><h2 id="h-eq">Equipos</h2><div class="hub">{equipos}</div></section>
 <section class="sec" aria-labelledby="h-l"><h2 id="h-l">¿Quieres probar tus propias líneas?</h2>
  <p class="lead">El laboratorio interactivo permite elegir partido, mercado y línea.</p><a class="cta" href="{URL_LAB}" rel="noopener">Abrir el laboratorio ↗</a></section>
</main>{pie()}"""
    return pagina("Pronósticos Primera División de Chile: córners, tarjetas y goles · Modelo xG Chile",
                  "Previas de la fecha 30 de la Primera División de Chile con córners, tarjetas y goles; señales confiables a la vista.", cuerpo)


# ------------------------------------------------------------------ 04 rankings
def svg_mancuerna():
    rows = sorted(D["ranking_equipos"], key=lambda r: -r["c_favor"])
    W, x0, rh = 342, 100, 22
    vmin, vmax = 3, 7
    sx = lambda v: x0 + (v - vmin) / (vmax - vmin) * (W - x0 - 8)  # noqa: E731
    out = []
    for t in (3, 4, 5, 6, 7):
        out.append(f'<line class="gr" x1="{sx(t):.1f}" x2="{sx(t):.1f}" y1="14" y2="{14 + rh * len(rows)}"/><text class="mu" x="{sx(t):.1f}" y="9" text-anchor="middle" style="font-size:10px">{t}</text>')
    lg = D["liga_kpis"]["corners_pp"] / 2
    out.append(f'<line class="ref" x1="{sx(lg):.1f}" x2="{sx(lg):.1f}" y1="14" y2="{14 + rh * len(rows)}"/>')
    for i, r in enumerate(rows):
        y = 14 + i * rh + rh / 2
        a, b = sx(r["c_favor"]), sx(r["c_contra"])
        out.append(f'<g><title>{h(r["equipo"])}: {n(r["c_favor"], 2)} a favor, {n(r["c_contra"], 2)} en contra</title>'
                   f'<text x="0" y="{y + 4}" style="font-size:12px">{h(corto(r["equipo"]))}</text>'
                   f'<line x1="{a:.1f}" x2="{b:.1f}" y1="{y}" y2="{y}" stroke="var(--ctl)" stroke-width="2"/>'
                   f'<circle cx="{a:.1f}" cy="{y}" r="5" fill="var(--loc)" stroke="var(--wh)" stroke-width="2"/>'
                   f'<circle cx="{b:.1f}" cy="{y}" r="5" fill="var(--vis)" stroke="var(--wh)" stroke-width="2"/></g>')
    H = 14 + rh * len(rows) + 4
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Córners a favor y en contra por partido de cada equipo">' + "".join(out) + '</svg>'
            '<div class="lg"><span><i style="background:var(--loc);border-radius:50%"></i>A favor</span><span><i style="background:var(--vis);border-radius:50%"></i>En contra</span>'
            '<span><u style="border-top:2px dashed var(--mu);width:12px"></u>Promedio liga por equipo</span></div>')


def construir_rankings():
    R = D["ranking_equipos"]
    top = R[0]
    liga = D["liga_kpis"]["corners_pp"] / 2
    maxf = max(r["c_favor"] for r in R)
    filas = []
    for i, r in enumerate(R, 1):
        loc, vis = r["c_local"], r["c_visita"]
        filas.append(f'<tr data-f="{r["c_favor"]}" data-c="{r["c_contra"]}" data-l="{loc["favor"]}" data-v="{vis["favor"]}" data-p="{r["pct_propio_4_5"]}" data-n="{h(r["equipo"])}">'
                     f'<td class="pos">{i}</td><td class="eqc"><div class="eqw">{escudo(r["equipo"], 24)}<span>{h(corto(r["equipo"]))}'
                     f'<span class="bar"><i style="width:{r["c_favor"] / maxf * 100:.0f}%;background:var(--loc)"></i></span></span></div></td>'
                     f'<td><strong>{n(r["c_favor"], 2)}</strong></td><td>{n(r["c_contra"], 2)}</td>'
                     f'<td class="hm">{n(loc["favor"], 2)}</td><td class="hm">{n(vis["favor"], 2)}</td>'
                     f'<td>{pp(r["pct_propio_4_5"], 0)}</td><td class="hm">{pp(r["pct_total_9_5"], 0)}</td></tr>')

    def th(txt, k, cls="", activo=False):
        return f'<th class="{cls}" scope="col"{" aria-sort=\"descending\"" if activo else ""}><button type="button" data-k="{k}">{txt}{" ▼" if activo else ""}</button></th>'

    tabla = (f'<div class="tw"><table class="tb" id="rk"><thead><tr><th class="l pos" scope="col">#</th><th class="l" scope="col">Equipo</th>'
             f'{th("A favor", "f", "", True)}{th("En contra", "c")}{th("Local", "l", "hm")}{th("Visita", "v", "hm")}{th("% +4,5", "p")}<th class="hm" scope="col">% total +9,5</th></tr></thead>'
             f'<tbody>{"".join(filas)}</tbody></table></div>')
    # bosquejos de las otras dos páginas
    tj = sorted(R, key=lambda r: -r["t_pp"])[:5]
    ab = [a for a in D["ranking_arbitros"] if not a["muestra_baja"]][:5]
    t_rows = "".join(f'<tr><td class="pos">{i}</td><td class="eqc"><div class="eqw">{escudo(r["equipo"], 22)}{h(corto(r["equipo"]))}</div></td><td><strong>{n(r["t_pp"], 2)}</strong></td><td>{pp(r["pct_t_4_5"], 0)}</td></tr>' for i, r in enumerate(tj, 1))
    a_rows = "".join(f'<tr><td class="pos">{i}</td><td class="l">{h(a["arbitro"])}{" <span class=\"b re mini-b\">muestra baja</span>" if a["muestra_baja"] else ""}</td><td>{a["partidos"]}</td><td><strong>{n(a["tarjetas_pp"], 2)}</strong></td><td class="hm">{pp(a["pct_4_5"], 0)}</td></tr>' for i, a in enumerate(ab, 1))
    js = """<script>
// Orden de la tabla al pulsar el encabezado (la tabla ya viene ordenada por «A favor» sin JS).
document.querySelectorAll('#rk th button').forEach(function(b){b.addEventListener('click',function(){
 var k=b.dataset.k,tb=document.querySelector('#rk tbody'),rows=[].slice.call(tb.rows);
 rows.sort(function(a,c){return parseFloat(c.dataset[k])-parseFloat(a.dataset[k]);}).forEach(function(r,i){r.cells[0].textContent=i+1;tb.appendChild(r);});
 document.querySelectorAll('#rk th').forEach(function(t){t.removeAttribute('aria-sort');var x=t.querySelector('button');if(x)x.textContent=x.textContent.replace(' ▼','');});
 b.parentNode.setAttribute('aria-sort','descending');b.textContent+=' ▼';});});
</script>"""
    cuerpo = f"""{cabecera('Rankings')}
<main id="main" class="w">
 <p class="crumb"><a href="03-inicio-y-navegacion.html">Inicio</a> › Rankings › Córners</p>
 <nav class="hub" aria-label="Rankings" style="margin-bottom:10px"><a class="t" href="#corners" aria-current="page"><strong>Córners</strong></a><a class="t" href="#tarjetas">Tarjetas</a><a class="t" href="#arbitros">Árbitros</a></nav>
 <section class="sec" id="corners" style="padding-top:4px" aria-labelledby="h1">
  <h1 id="h1">Equipos con más córners · Primera División {D['temporada']}</h1>
  <p class="lead"><strong>¿Qué equipo saca más córners en Chile?</strong> {h(top['equipo'])}: {n(top['c_favor'])} córners a favor por partido ({top['pj']} partidos), frente a {n(liga)} del promedio de la liga. Es también el que menos concede ({n(top['c_contra'])}).</p>
  <figure class="fig" style="margin:8px 0"><p class="fig-t">Córners a favor y en contra por partido</p>{svg_mancuerna()}</figure>
  {tabla}
  <p class="leyenda">«% +4,5»: partidos en que el equipo sacó más de 4,5 córners. «% total +9,5»: partidos con más de 9,5 córners entre ambos. Temporada {D['temporada']}, {top['pj']} partidos jugados. Fuente: FBref y ESPN. <a href="{URL_LAB}" rel="noopener">Filtrar en el laboratorio ↗</a></p>
 </section>
 <section class="sec" id="tarjetas" aria-labelledby="h-t"><div class="boceto-sec">
  <p class="xs"><span class="url">/rankings/tarjetas/</span> · bosquejo de sección</p>
  <h2 id="h-t">Equipos con más tarjetas · Primera División {D['temporada']}</h2>
  <p class="lead">¿Qué equipo recibe más tarjetas? Mismas columnas que córners: por partido, de local y de visita, % de partidos con más de 1,5 y 2,5.</p>
  <div class="tw"><table class="tb"><thead><tr><th class="l pos">#</th><th class="l">Equipo</th><th>Tarj. por partido</th><th>% +4,5</th></tr></thead><tbody>{t_rows}</tbody></table></div>
 </div></section>
 <section class="sec" id="arbitros" aria-labelledby="h-a"><div class="boceto-sec">
  <p class="xs"><span class="url">/rankings/arbitros/</span> · bosquejo de sección</p>
  <h2 id="h-a">Árbitros con más tarjetas por partido · {D['temporada']}</h2>
  <p class="lead">Con menos de 8 partidos la muestra es baja y se marca. Cada fila enlaza a <span class="url">/arbitro/&lt;slug&gt;/</span>.</p>
  <div class="tw"><table class="tb"><thead><tr><th class="l pos">#</th><th class="l">Árbitro</th><th>Partidos</th><th>Tarj. por partido</th><th class="hm">% +4,5</th></tr></thead><tbody>{a_rows}</tbody></table></div>
 </div></section>
</main>{pie()}"""
    return pagina(f"Equipos con más córners · Primera División {D['temporada']}",
                  f"Ranking de córners a favor y en contra por partido de los 16 equipos de la Primera División {D['temporada']}, de local y de visita.",
                  cuerpo, extra_js=js)


# ------------------------------------------------------------------ 05 posiciones y fecha
def construir_posiciones():
    P = D["posiciones"]
    filas = []
    for r in P:
        dots = "".join(f'<i class="{x}" title="{x}"></i>' for x in r["forma"])
        chips = "".join(f'<span class="ch {x}" style="width:20px;height:20px">{x}</span>' for x in r["forma"])
        filas.append(f'<tr><td class="pos">{r["pos"]}</td><td class="eqc"><div class="eqw">{escudo(r["equipo"], 24)}<span>{h(corto(r["equipo"]))}<span class="dots sm" role="img" aria-label="Últimos 5: {" ".join(r["forma"])}">{dots}</span></span></div></td>'
                     f'<td>{r["pj"]}</td><td>{r["g"]}</td><td>{r["e"]}</td><td>{r["p"]}</td><td class="hm">{r["gf"]}</td><td class="hm">{r["gc"]}</td>'
                     f'<td>{"+" if r["dg"] > 0 else ("−" if r["dg"] < 0 else "")}{abs(r["dg"])}</td><td class="pts">{r["pts"]}</td><td class="hm"><span class="chips" style="justify-content:flex-end">{chips}</span></td></tr>')
    tabla = ('<div class="tw"><table class="tb"><thead><tr><th class="l pos" scope="col">#</th><th class="l" scope="col">Equipo</th><th scope="col">PJ</th><th scope="col">G</th><th scope="col">E</th><th scope="col">P</th>'
             '<th class="hm" scope="col">GF</th><th class="hm" scope="col">GC</th><th scope="col">DG</th><th scope="col">Pts</th><th class="hm" scope="col">Últimos 5</th></tr></thead>'
             f'<tbody>{"".join(filas)}</tbody></table></div>')
    cuerpo = f"""{cabecera('Posiciones')}
<main id="main" class="w">
 <p class="crumb"><a href="03-inicio-y-navegacion.html">Inicio</a> › Posiciones</p>
 <section aria-labelledby="h1"><h1 id="h1">Tabla de posiciones Primera División {D['temporada']}</h1>
  <p class="lead">Colo-Colo lidera con {P[0]['pts']} puntos tras {P[0]['pj']} partidos. Se actualiza al terminar cada fecha. Los puntos no incluyen sanciones ni partidos adjudicados en mesa.</p>
  {tabla}
  <p class="leyenda">PJ jugados · G ganados · E empatados · P perdidos · GF/GC goles a favor y en contra · DG diferencia · Pts puntos (3 por victoria, 1 por empate). Últimos 5: de izquierda a derecha, del más antiguo al más reciente. Fuente: FBref y ESPN.</p>
 </section>
 <section class="sec" id="fecha" aria-labelledby="h-f"><h2 id="h-f" style="font-size:1.5rem">Fecha 30 · Primera División {D['temporada']}</h2>
  <p class="crumb" style="margin-top:0"><span class="url">/fecha/30/</span> · página hub de la jornada</p>
  <p class="lead">Los 8 partidos de la fecha, con lo que dice el modelo. El número fuerte es el de córners (confiable); tarjetas y goles son orientativos.</p>
  {grupos_por_dia(True)}
  <div class="hub" style="margin-top:14px"><a class="t" href="#">← Fecha 29</a><a class="t" href="#">Fecha 31 →</a></div>
 </section>
</main>{pie()}"""
    return pagina(f"Tabla de posiciones Primera División {D['temporada']} y fecha 30", "Tabla de posiciones actualizada y los partidos de la fecha 30 con pronóstico de córners, tarjetas y goles.", cuerpo)


# ------------------------------------------------------------------ 06 historial
def construir_historial():
    V = D["validacion"]
    ord_obj = {"corners": 0, "tarjetas": 1, "goles": 2}
    def razon(v):
        a, b = v["veredicto_liga"].startswith("mejora"), v["veredicto_cond"].startswith("mejora")
        return ("Superó a las dos referencias" if a and b else "Superó a una referencia, no a las dos" if a or b else "No superó a ninguna referencia")
    filas = []
    for v in sorted(V, key=lambda v: (not v["confiable"], ord_obj[v["objetivo"]], D["confiables"].count(v["mercado"]) == 0 and 0, [m["slug"] for m in PART[0]["mercados"]].index(v["mercado"]))):
        def cel(d, ci):
            if d is None:
                return '<span class="mu">sin mejora</span>'
            return f'<strong>{sg(d)}</strong><br><span class="xs mu">[{sg(ci[0])} a {sg(ci[1])}]</span>'
        filas.append(f'<tr class="{"cf" if v["confiable"] else ""}"><td class="l">{h(v["etiqueta"])}<br><span class="sm">{insignia(v["confiable"])}</span><br><span class="xs mu">{h(razon(v))}</span></td>'
                     f'<td class="l hm">{insignia(v["confiable"])}</td><td>{cel(v["delta_liga"], v["ci_liga"])}</td><td class="hm">{cel(v["delta_cond"], v["ci_cond"])}</td><td class="hm">{v["n"]}</td></tr>')
    tabla = ('<div class="tw"><table class="tb tm"><thead><tr><th class="l" scope="col">Mercado</th><th class="l hm" scope="col">Veredicto</th><th scope="col">Ventaja vs liga</th>'
             '<th class="hm" scope="col">Ventaja vs liga + condición</th><th class="hm" scope="col">Partidos</th></tr></thead>'
             f'<tbody>{"".join(filas)}</tbody></table></div>')
    cal = D["calibracion"]
    figs = ""
    for s, tit, nota, conf in (("corners_local_mas_4.5", "Córners del local, más de 4,5", "Confiable: los puntos siguen la diagonal. Ojo con el tramo 7: dijo 61 % y pasó 43 %; con ~47 partidos por tramo el azar mueve ±14 puntos.", True),
                               ("corners_visita_mas_4.5", "Córners de la visita, más de 4,5", "Confiable, pero con el mismo ruido: la tendencia sube con la probabilidad, no cada punto.", True),
                               ("goles_mas_2.5", "Goles, más de 2,5", "Orientativo: en la validación el modelo elegido para este mercado (liga + condición) dijo siempre cerca de 49 %, y lo que pasó varió entre 36 % y 64 %. Sin variación no hay señal.", False)):
        figs += (f'<figure class="fig" style="margin:0"><p class="fig-t">{tit} {insignia(conf)}</p>{svg_calibracion(cal[s], tit)}<p class="cap">{nota}</p></figure>')
    n_ok = len(CONF)
    per = V[0]["periodo"].replace(" a ", " a ")
    cuerpo = f"""{cabecera('Historial')}
<main id="main" class="w">
 <p class="crumb"><a href="03-inicio-y-navegacion.html">Inicio</a> › Historial</p>
 <section aria-labelledby="h1"><h1 id="h1">¿Qué tan bueno es el modelo?</h1>
  <p class="lead" style="font-size:1rem">Antes de cada fecha, el modelo estima la probabilidad de 24 cosas (córners, tarjetas, goles). Para saber si sirve, lo probamos como si estuviéramos en el pasado: con los datos que había en cada fecha, sin mirar el futuro. Es la validación <em>walk-forward</em>.</p>
  <div class="cajas">
   <div class="caja"><span class="e">Mercados confiables</span><div class="nu" style="color:var(--ok)">{n_ok} de 24</div><p>Solo córners por equipo: local +3,5/+4,5/+5,5 y visita +3,5/+4,5.</p></div>
   <div class="caja"><span class="e">Partidos probados</span><div class="nu">{V[0]['n']}</div><p>Periodo {h(per)}.</p></div>
   <div class="caja"><span class="e">Regla</span><div class="nu" style="font-size:1.125rem;line-height:1.3">Confiable = mejor que dos referencias simples</div><p>La liga (frecuencia general) y la liga según local o visita.</p></div>
  </div></section>
 <section class="sec" aria-labelledby="h-70"><h2 id="h-70">Si dijimos 70 %, falla 3 de cada 10</h2>
  <p>Una probabilidad no es una promesa. Un mercado al 70 % debería no cumplirse en 3 de cada 10 partidos, y eso no lo hace un mal pronóstico. Lo que sí podemos medir es si, entre los partidos en que dijimos 70 %, se cumplió cerca del 70 %. Eso es calibración, y es lo que muestran los gráficos de abajo. <strong>Mostramos también los fallos</strong>: las tablas de «Dijimos / pasó» incluirán cada pronóstico, haya salido bien o mal.</p></section>
 <section class="sec" id="validacion" aria-labelledby="h-v"><h2 id="h-v">Veredicto por mercado</h2>
  <p class="lead">«Ventaja» es cuánto mejor predice el modelo que la referencia, en log-verosimilitud por partido (mayor es mejor). Entre corchetes, el intervalo de confianza: si incluye el 0, la ventaja podría ser azar. Confiables primero.</p>
  {tabla}
  <p class="leyenda">Fuente: tabla <span class="url">validacion_ml</span> (generada el 30 nov 2026). «Sin mejora» = la referencia lo hizo igual o mejor.</p></section>
 <section class="sec" id="calibracion" aria-labelledby="h-cal"><h2 id="h-cal">Calibración: lo que dijo frente a lo que pasó</h2>
  <p class="lead">Cada punto agrupa unos 47 partidos con probabilidades parecidas. Sobre la diagonal, pasó más de lo dicho; bajo ella, menos. Fuente: <span class="url">calibracion_ml</span>, con el modelo elegido en cada mercado (Poisson en córners; liga + condición en goles +2,5).</p>
  <div class="pl c3">{figs}</div></section>
 <section class="sec" id="dijimos" aria-labelledby="h-dj"><h2 id="h-dj">Dijimos / pasó, fecha a fecha</h2>
  <div class="vacio"><strong>Aún no hay partidos archivados.</strong><p class="s mu" style="margin:4px 0 0">El primer registro se guarda con los pronósticos de la fecha 30 y se completa cuando terminen los partidos. Desde entonces, cada fecha tendrá su tabla, con los aciertos y los fallos.</p></div>
  <div class="ejemplo"><span class="b ej rib">EJEMPLO · datos inventados</span>
   <p class="s mu" style="margin:6px 0 6px">Así se verá cuando haya datos (<span class="url">pronosticos_archivo</span>). Los equipos y números son ficticios.</p>
   <div class="tw"><table class="tb"><thead><tr><th class="l">Partido</th><th class="l">Mercado</th><th>Dijimos</th><th class="l">Pasó</th></tr></thead><tbody>
    <tr><td class="l">Equipo A vs Equipo B</td><td class="l">B: más de 4,5 córners {ic(True)}</td><td><strong>66 %</strong></td><td class="l"><span class="b ok">✓ Se dio</span> <span class="xs mu">7 córners</span></td></tr>
    <tr><td class="l">Equipo C vs Equipo D</td><td class="l">C: más de 3,5 córners {ic(True)}</td><td><strong>70 %</strong></td><td class="l"><span class="b ej">✗ No se dio</span> <span class="xs mu">2 córners</span></td></tr>
   </tbody></table></div>
   <p class="s" style="margin:8px 0 0"><strong>Resumen de la fecha (ejemplo):</strong> en los pronósticos de 60–70 % se cumplió 1 de 2. Con tan pocos partidos no se concluye nada: por eso mostramos el acumulado de la temporada.</p></div>
 </section>
</main>{pie()}"""
    return pagina("¿Qué tan bueno es el modelo? Historial y validación · Modelo xG Chile",
                  "Validación walk-forward del modelo: qué mercados son confiables, cuánto mejoran a las referencias y qué tan calibradas están sus probabilidades.", cuerpo)


# ------------------------------------------------------------------ main
def main():
    salidas = {"01-previa.html": construir_previa(), "02-imagen-compartir.html": construir_imagen(),
               "03-inicio-y-navegacion.html": construir_inicio(), "04-rankings.html": construir_rankings(),
               "05-posiciones-y-fecha.html": construir_posiciones(), "06-historial.html": construir_historial()}
    for nombre, html in salidas.items():
        (AQUI / nombre).write_text(html, encoding="utf-8")
        print(nombre, f"{len(html) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
