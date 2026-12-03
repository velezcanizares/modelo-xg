"""Gráficos SVG en línea (sin JavaScript ni librerías). Funciones puras: datos simples -> ``Markup``.

Todo texto que viene de los datos se escapa. Los colores son variables CSS (``--loc`` azul local, ``--vis``
naranja visita, ``--liga`` gris, ``--mod`` oscuro) para que sigan el modo oscuro. Los números usan coma decimal.
"""
from __future__ import annotations

from html import escape as h

from markupsafe import Markup

from sitio.formato import num, pct

ANCHO = 342


def _n(v, d=1):
    return num(v, d)


def _p(v):
    """0–1 -> «64 %»."""
    return pct(None if v is None else v * 100, 0)


def corners_ultimos(local: str, visita: str, filas_local: list[dict], filas_visita: list[dict]) -> Markup:
    """Córners a favor (barras) y en contra (marca) de los últimos partidos de cada equipo, con la línea de 4,5.
    Cada fila: ``rival``, ``cond`` («L»/«V»), ``fecha`` (texto), ``favor``, ``contra``."""
    W, x0, ph, gap = ANCHO, 24, 44, 24
    todos = [v for rows in (filas_local, filas_visita) for r in rows for v in (r["favor"], r["contra"]) if v is not None]
    vmax = max([12] + todos)
    out, y = [], 0
    for eq, rows, color in ((local, filas_local, "var(--loc)"), (visita, filas_visita, "var(--vis)")):
        base = y + 20 + ph
        sy = lambda v, base=base: base - v / vmax * ph  # noqa: E731
        con_dato = [r for r in rows if r["favor"] is not None and r["contra"] is not None]
        if con_dato:
            fav = sum(r["favor"] for r in con_dato) / len(con_dato)
            con = sum(r["contra"] for r in con_dato) / len(con_dato)
            resumen = f"prom. {_n(fav)} a favor · {_n(con)} en contra"
        else:
            resumen = "sin datos de córners"
        out.append(f'<text x="0" y="{y + 11}" style="font-weight:700">{h(eq)}</text>'
                   f'<text x="{W}" y="{y + 11}" text-anchor="end" class="mu">{h(resumen)}</text>')
        out.append(f'<line class="gr" x1="{x0}" x2="{W}" y1="{sy(10):.1f}" y2="{sy(10):.1f}"/>'
                   f'<text class="mu" x="{x0 - 4}" y="{sy(10) + 3:.1f}" text-anchor="end">10</text>'
                   f'<line class="gr" x1="{x0}" x2="{W}" y1="{base}" y2="{base}"/>'
                   f'<text class="mu" x="{x0 - 4}" y="{base + 3}" text-anchor="end">0</text>')
        n = max(len(rows), 1)
        step = (W - 20 - x0) / max(n, 10)
        bw = min(15, step - 4)
        for i, r in enumerate(rows):
            if r["favor"] is None or r["contra"] is None:
                continue
            cx = x0 + step * i + step / 2
            top = sy(r["favor"])
            tip = (f'{"vs" if r["cond"] == "L" else "en"} {r["rival"]} ({r["fecha"]}): '
                   f'{_n(r["favor"], 0)} a favor, {_n(r["contra"], 0)} en contra')
            out.append(f'<g><title>{h(tip)}</title><rect x="{cx - bw / 2:.1f}" y="{top:.1f}" width="{bw:.1f}" '
                       f'height="{max(base - top, 1):.1f}" rx="3" fill="{color}" opacity="{1 if r["cond"] == "L" else .62}"/>'
                       f'<line x1="{cx - bw / 2 - 2:.1f}" x2="{cx + bw / 2 + 2:.1f}" y1="{sy(r["contra"]):.1f}" '
                       f'y2="{sy(r["contra"]):.1f}" stroke="var(--tx)" stroke-width="2.5" stroke-linecap="round"/></g>')
        out.append(f'<line class="ref" x1="{x0}" x2="{W - 18}" y1="{sy(4.5):.1f}" y2="{sy(4.5):.1f}"/>'
                   f'<text x="{W}" y="{sy(4.5) + 3:.1f}" text-anchor="end" class="mu" style="font-size:10px">4,5</text>')
        y += 20 + ph + gap - 8
    leg = ('<div class="lg"><span><i style="background:var(--loc)"></i><i style="background:var(--vis);margin-left:-10px"></i>'
           'A favor</span><span><u></u>En contra</span><span>Clara = de visita</span></div>')
    alt = f"Córners a favor y en contra de los últimos partidos de {local} y {visita}"
    return Markup(f'<svg viewBox="0 0 {W} {y}" role="img" aria-label="{h(alt)}">' + "".join(out) + f'</svg>{leg}')


def barras_agrupadas(grupos: list[tuple[str, list[float | None]]], vmax: float, series: list[tuple[str, str]],
                     ref: float | None = None, ref_txt: str = "", alt: str = "") -> Markup:
    """Barras horizontales agrupadas: ``grupos`` = [(etiqueta, [valor de cada serie])]; ``series`` = [(nombre, color)]."""
    W, x0, bh, g = ANCHO, 90, 10, 8
    out, y = [], 4
    sx = lambda v: x0 + v / vmax * (W - x0 - 34)  # noqa: E731
    for etq, vals in grupos:
        out.append(f'<text x="0" y="{y + bh + 3}" style="font-weight:600">{h(etq)}</text>')
        for i, v in enumerate(vals):
            if v is None:
                continue
            yy = y + i * (bh + 2)
            out.append(f'<rect x="{x0}" y="{yy}" width="{max(sx(v) - x0, 1):.1f}" height="{bh}" rx="3" fill="{series[i][1]}"/>'
                       f'<text x="{sx(v) + 5:.1f}" y="{yy + bh - 1}" style="font-weight:700;font-size:10px;paint-order:stroke;'
                       f'stroke:var(--wh);stroke-width:3px">{_n(v, 2)}</text>')
        y += len(series) * bh + (len(series) - 1) * 2 + g
    if ref is not None:
        out.append(f'<line class="ref" x1="{sx(ref):.1f}" x2="{sx(ref):.1f}" y1="0" y2="{y - g + 2}"/>')
    leg = '<div class="lg">' + "".join(f'<span><i style="background:{c}"></i>{h(t)}</span>' for t, c in series)
    if ref is not None:
        leg += f'<span><u class="pu"></u>{h(ref_txt)}</span>'
    leg += "</div>"
    return Markup(f'<svg viewBox="0 0 {W} {y - g + 4}" role="img" aria-label="{h(alt)}">' + "".join(out) + f'</svg>{leg}')


def mancuernas(filas: list[dict], ref: float | None, alt: str, etq_a: str = "A favor", etq_b: str = "En contra",
               etq_ref: str = "Promedio liga por equipo") -> Markup:
    """Gráfico de mancuernas: una fila por equipo con un punto azul (a favor) y uno naranja (en contra).
    Cada fila: ``nombre``, ``a``, ``b`` (números)."""
    W, x0, rh = ANCHO, 100, 22
    vals = [v for r in filas for v in (r["a"], r["b"]) if v is not None]
    if ref is not None:
        vals.append(ref)
    if not vals:
        return Markup("")
    vmin, vmax = int(min(vals)) - 0, int(max(vals)) + 1
    if vmax - vmin < 3:
        vmax = vmin + 3
    sx = lambda v: x0 + (v - vmin) / (vmax - vmin) * (W - x0 - 8)  # noqa: E731
    bajo = 14 + rh * len(filas)
    out = []
    for t in range(vmin, vmax + 1):
        out.append(f'<line class="gr" x1="{sx(t):.1f}" x2="{sx(t):.1f}" y1="14" y2="{bajo}"/>'
                   f'<text class="mu" x="{sx(t):.1f}" y="9" text-anchor="middle" style="font-size:10px">{t}</text>')
    if ref is not None:
        out.append(f'<line class="ref" x1="{sx(ref):.1f}" x2="{sx(ref):.1f}" y1="14" y2="{bajo}"/>')
    for i, r in enumerate(filas):
        y = 14 + i * rh + rh / 2
        a, b = sx(r["a"]), sx(r["b"])
        out.append(f'<g><title>{h(r["nombre"])}: {_n(r["a"], 2)} {h(etq_a.lower())}, {_n(r["b"], 2)} {h(etq_b.lower())}</title>'
                   f'<text x="0" y="{y + 4}" style="font-size:12px">{h(r["nombre"])}</text>'
                   f'<line x1="{a:.1f}" x2="{b:.1f}" y1="{y}" y2="{y}" stroke="var(--ctl)" stroke-width="2"/>'
                   f'<circle cx="{a:.1f}" cy="{y}" r="5" fill="var(--loc)" stroke="var(--wh)" stroke-width="2"/>'
                   f'<circle cx="{b:.1f}" cy="{y}" r="5" fill="var(--vis)" stroke="var(--wh)" stroke-width="2"/></g>')
    leg = (f'<div class="lg"><span><i class="pt" style="background:var(--loc)"></i>{h(etq_a)}</span>'
           f'<span><i class="pt" style="background:var(--vis)"></i>{h(etq_b)}</span>')
    if ref is not None:
        leg += f'<span><u class="pu"></u>{h(etq_ref)}</span>'
    leg += "</div>"
    return Markup(f'<svg viewBox="0 0 {W} {bajo + 4}" role="img" aria-label="{h(alt)}">' + "".join(out) + f'</svg>{leg}')


def _eje(bins: list[dict]) -> tuple[float, float]:
    vals = [v for b in bins for v in (b["p"], b["freq"])]
    lo = max(0.0, int(min(vals) * 10) / 10 - 0.1) if vals else 0.2
    hi = min(1.0, int(max(vals) * 10) / 10 + 0.2) if vals else 0.9
    if hi - lo < 0.4:
        hi = min(1.0, lo + 0.4)
    return lo, hi


def calibracion(modelo: list[dict], referencia: list[dict] | None, titulo: str, nombre_modelo: str = "Modelo",
                nombre_ref: str = "Referencia (liga)") -> Markup:
    """Probabilidad que dijo (x) frente a frecuencia real (y) por tramo. Dibuja la diagonal de calibración perfecta,
    la curva del modelo y, si hay, la de la referencia. Cada tramo: ``p``, ``freq`` (0–1) y ``n``."""
    S, m = 300, 34
    lo, hi = _eje(modelo + (referencia or []))
    sx = lambda v: m + (v - lo) / (hi - lo) * (S - m - 8)  # noqa: E731
    sy = lambda v: S - m - (v - lo) / (hi - lo) * (S - m - 8)  # noqa: E731
    marcas = [round(lo + i * 0.1, 1) for i in range(int(round((hi - lo) / 0.1)) + 1)]
    out = []
    for t in marcas:
        out.append(f'<line class="gr" x1="{sx(t):.1f}" x2="{sx(t):.1f}" y1="{sy(lo):.1f}" y2="{sy(hi):.1f}"/>'
                   f'<line class="gr" x1="{sx(lo):.1f}" x2="{sx(hi):.1f}" y1="{sy(t):.1f}" y2="{sy(t):.1f}"/>'
                   f'<text class="mu" x="{sx(t):.1f}" y="{S - m + 14}" text-anchor="middle" style="font-size:10px">{round(t * 100)}</text>'
                   f'<text class="mu" x="{m - 6}" y="{sy(t) + 3:.1f}" text-anchor="end" style="font-size:10px">{round(t * 100)}</text>')
    out.append(f'<line x1="{sx(lo):.1f}" y1="{sy(lo):.1f}" x2="{sx(hi):.1f}" y2="{sy(hi):.1f}" stroke="var(--mu)" '
               'stroke-width="1.5" stroke-dasharray="5 4"/>')
    if referencia:
        pts = " ".join(f"{sx(b['p']):.1f},{sy(b['freq']):.1f}" for b in sorted(referencia, key=lambda b: b["p"]))
        out.append(f'<polyline fill="none" stroke="var(--liga)" stroke-width="2" stroke-dasharray="2 3" points="{pts}"/>')
        for b in referencia:
            out.append(f'<g><title>{h(nombre_ref)}: dijo {_p(b["p"])}, pasó {_p(b["freq"])} ({b["n"]} partidos)</title>'
                       f'<circle cx="{sx(b["p"]):.1f}" cy="{sy(b["freq"]):.1f}" r="3.5" fill="var(--liga)" stroke="var(--wh)" '
                       'stroke-width="1.5"/></g>')
    ordenado = sorted(modelo, key=lambda b: b["p"])
    pts = " ".join(f"{sx(b['p']):.1f},{sy(b['freq']):.1f}" for b in ordenado)
    out.append(f'<polyline fill="none" stroke="var(--ac)" stroke-width="2" points="{pts}"/>')
    for b in ordenado:
        out.append(f'<g><title>{h(nombre_modelo)}: dijo {_p(b["p"])}, pasó {_p(b["freq"])} ({b["n"]} partidos)</title>'
                   f'<circle cx="{sx(b["p"]):.1f}" cy="{sy(b["freq"]):.1f}" r="5" fill="var(--ac)" stroke="var(--wh)" '
                   'stroke-width="2"/></g>')
    cx = (m + S) / 2
    out.append(f'<text x="{cx:.0f}" y="{S - 2}" text-anchor="middle" class="mu" style="font-size:11px">'
               'Probabilidad que dijo el modelo (%)</text>'
               f'<text transform="translate(10 {S / 2 - 10:.0f}) rotate(-90)" text-anchor="middle" class="mu" '
               'style="font-size:11px">Frecuencia real (%)</text>')
    leg = (f'<div class="lg"><span><i class="pt" style="background:var(--ac)"></i>{h(nombre_modelo)}</span>'
           + (f'<span><i class="pt" style="background:var(--liga)"></i>{h(nombre_ref)}</span>' if referencia else "")
           + '<span><u class="pu"></u>Calibración perfecta</span></div>')
    return Markup(f'<svg viewBox="0 0 {S} {S}" role="img" aria-label="{h(titulo)}">' + "".join(out) + f'</svg>{leg}')


__all__ = ["corners_ultimos", "barras_agrupadas", "mancuernas", "calibracion"]
