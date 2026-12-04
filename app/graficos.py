"""Gráficos Plotly de Tendencias de la liga (puros: sin Streamlit).

Paleta del boceto 03. Decimales con coma (``separators=",."``). Ningún dato se
distingue solo por color: hay marcadores, trazos y tramas distintos.
"""
from __future__ import annotations

import plotly.graph_objects as go
from plotly.subplots import make_subplots

ACENTO, TINTA, SEC = "#1d5fa8", "#1b2430", "#556070"
GRIS, GRIS_SUAVE, LINEA = "#7d8aa0", "#c9d1dc", "#dde2ea"
OSCURO = "#3b4656"


def _num(v, d=1):
    return "—" if v is None or v != v else f"{v:.{d}f}".replace(".", ",")


def _base(fig: go.Figure, alto: int = 320, **extra) -> go.Figure:
    fig.update_layout(
        separators=",.", height=alto, margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#ffffff",
        font=dict(color=TINTA, size=13),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hoverlabel=dict(bgcolor=TINTA, font=dict(color="#ffffff", size=13)),
        **extra)
    fig.update_xaxes(gridcolor=LINEA, linecolor=GRIS, tickfont=dict(color=SEC), zeroline=False)
    fig.update_yaxes(gridcolor=LINEA, linecolor=GRIS, tickfont=dict(color=SEC), zeroline=False)
    return fig


def _con_escudos(fig: go.Figure, equipos: list[str], escudos: dict | None,
                 sizex: float = 0.04, standoff: int = 34) -> None:
    """Pone el escudo (data URI) junto a la etiqueta de cada equipo que lo tenga.

    Las imágenes van en ``layout.images`` (x en papel, y en las posiciones de las filas) y las
    etiquetas se corren a la izquierda para dejarles lugar. Sin escudo, solo queda el nombre.
    """
    if not escudos or not any(escudos.get(e) for e in equipos):
        return
    for p, e in enumerate(equipos):
        uri = escudos.get(e)
        if not uri:
            continue
        fig.add_layout_image(dict(
            source=uri, xref="paper", yref="y", x=0, y=p, sizex=sizex, sizey=0.85,
            xanchor="right", yanchor="middle", sizing="contain", layer="above"))
    fig.update_yaxes(ticklabelstandoff=standoff)


def _rango(valores, relleno):
    v = [x for x in valores if x is not None and x == x]
    return [min(v) - relleno, max(v) + relleno]


def evolucion_temporada(tab, columna: str, historico: float | None, etiqueta: str,
                        sufijo: str = " %", decimales: int = 1) -> go.Figure:
    """Línea por temporada con la referencia punteada del histórico."""
    x = [str(int(t)) for t in tab["temporada"]]
    y = [float(v) for v in tab[columna]]
    n = list(tab["partidos"])
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=x, y=y, mode="lines+markers+text", name="Temporada",
        line=dict(color=TINTA, width=2),
        marker=dict(symbol="circle", size=[11 if i == len(x) - 1 else 8 for i in range(len(x))],
                    color=[ACENTO if i == len(x) - 1 else "#ffffff" for i in range(len(x))],
                    line=dict(color=TINTA, width=2)),
        text=[_num(v, decimales) for v in y], textposition="top center",
        customdata=n,
        hovertemplate=f"<b>%{{x}}</b><br>{etiqueta}: %{{y:.{decimales}f}}{sufijo}<br>"
                      "%{customdata} partidos<extra></extra>"))
    if historico is not None:
        fig.add_trace(go.Scatter(
            x=x, y=[historico] * len(x), mode="lines",
            name=f"Histórico ({_num(historico, decimales)}{sufijo})",
            line=dict(color=GRIS, width=2, dash="dash"),
            hovertemplate=f"Histórico: {_num(historico, decimales)}{sufijo}<extra></extra>"))
    ys = y + ([historico] if historico is not None else [])
    _base(fig, 300)
    fig.update_yaxes(range=_rango(ys, (max(ys) - min(ys)) * 0.25 + 0.5), ticksuffix=sufijo, title=None)
    fig.update_xaxes(type="category", title=None)
    return fig


def goles_jornada(jor, historico: float | None, ventana: str) -> go.Figure:
    """Barras de goles por partido de cada jornada + línea de forma + histórico."""
    x = [int(j) for j in jor["jornada"]]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=x, y=jor["goles_pp"], name="Goles por partido",
        marker=dict(color=GRIS_SUAVE, line=dict(color=GRIS, width=1)),
        customdata=jor["partidos"],
        hovertemplate="<b>Jornada %{x}</b><br>%{y:.2f} goles por partido<br>"
                      "%{customdata} partidos<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=x, y=jor["forma"], mode="lines+markers", name=f"Forma ({ventana})",
        line=dict(color=ACENTO, width=3), marker=dict(size=5, color=ACENTO),
        hovertemplate="<b>Jornada %{x}</b><br>Forma: %{y:.2f}<extra></extra>"))
    if historico is not None and x:
        fig.add_trace(go.Scatter(
            x=[min(x), max(x)], y=[historico] * 2, mode="lines",
            name=f"Histórico ({_num(historico, 2)})",
            line=dict(color=GRIS, width=2, dash="dash"),
            hovertemplate=f"Histórico: {_num(historico, 2)}<extra></extra>"))
    _base(fig, 320)
    fig.update_xaxes(title="Jornada", tickmode="linear", tick0=min(x) if x else 1,
                     dtick=1 if len(x) <= 15 else 2, tickformat="d",
                     range=[min(x) - 0.5, max(x) + 0.5] if x else None)
    fig.update_yaxes(title="Goles por partido", rangemode="tozero")
    return fig


def ranking_equipos(rank, columna: str, referencia: float | None, etiqueta: str,
                    marcadores: list[tuple[str, str, str]], resaltado: str | None = None,
                    etiqueta_ref: str = "Liga", escudos: dict | None = None) -> go.Figure:
    """Barras horizontales por equipo (``columna`` en %), marcadores secundarios.

    ``marcadores``: lista de (columna, símbolo plotly, nombre en leyenda).
    El equipo resaltado usa el acento y el prefijo "★". ``escudos``: equipo -> data URI.
    """
    n = len(rank)
    pos = list(range(n))
    equipos = list(rank["equipo"])
    es_sel = [e == resaltado for e in equipos]
    etiquetas = [f"<b>★ {e}</b>" if s else e for e, s in zip(equipos, es_sel)]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=rank[columna], y=pos, orientation="h", name=etiqueta,
        marker=dict(color=[ACENTO if s else GRIS for s in es_sel]),
        customdata=[[e, p] for e, p in zip(equipos, rank["pj"])],
        hovertemplate=f"<b>%{{customdata[0]}}</b><br>{etiqueta}: %{{x:.1f}} %<br>"
                      "%{customdata[1]} partidos<extra></extra>"))
    for col, simbolo, nombre in marcadores:
        fig.add_trace(go.Scatter(
            x=rank[col], y=pos, mode="markers", name=nombre,
            marker=dict(symbol=simbolo, size=10, color="#ffffff", line=dict(color=TINTA, width=2)),
            customdata=equipos,
            hovertemplate=f"<b>%{{customdata}}</b><br>{nombre}: %{{x:.1f}} %<extra></extra>"))
    if resaltado in equipos:
        fig.add_trace(go.Bar(x=[None], y=[None], orientation="h", name=f"Equipo resaltado (★ {resaltado})",
                             marker=dict(color=ACENTO)))
    if referencia is not None:
        fig.add_trace(go.Scatter(
            x=[referencia, referencia], y=[-0.5, n - 0.5], mode="lines",
            name=f"{etiqueta_ref} ({_num(referencia)} %)",
            line=dict(color=TINTA, width=1.5, dash="dash"),
            hovertemplate=f"{etiqueta_ref}: {_num(referencia)} %<extra></extra>"))
    _base(fig, max(360, 34 * n + 110))
    fig.update_layout(margin=dict(l=10, r=70, t=10, b=10), bargap=0.35)
    for p, v, s_ in zip(pos, rank[columna], es_sel):  # columna "Total %" en el margen derecho
        fig.add_annotation(x=1.0, xref="paper", xanchor="left", xshift=8, y=p, yref="y",
                           text=f"<b>{_num(v)}</b>" if s_ else _num(v), showarrow=False,
                           font=dict(color=TINTA, size=12))
    fig.update_xaxes(range=[0, 100], ticksuffix=" %", dtick=20)
    fig.update_yaxes(tickvals=pos, ticktext=etiquetas, range=[n - 0.5, -0.5], gridcolor="rgba(0,0,0,0)")
    _con_escudos(fig, equipos, escudos, sizex=0.075, standoff=44)
    return fig


def localia_apilada(tab, historico: dict | None) -> go.Figure:
    """Barras apiladas local/empate/visita por temporada (+ fila histórica)."""
    filas = [(str(int(t)), l, e, v, p) for t, l, e, v, p in
             zip(tab["temporada"], tab["pct_local"], tab["pct_empate"], tab["pct_visita"], tab["partidos"])]
    if historico is not None:
        filas.append(("Histórico", historico["L"], historico["E"], historico["V"], None))
    y = [f[0] for f in filas]
    fig = go.Figure()
    for i, (nombre, ab, color, patron) in enumerate(
            [("Local", "L", ACENTO, ""), ("Empate", "E", GRIS_SUAVE, "/"), ("Visita", "V", OSCURO, "")]):
        vals = [f[1 + i] for f in filas]
        marker = dict(color=color, line=dict(color="#ffffff", width=1.5))
        if patron:
            marker["pattern"] = dict(shape=patron, fgcolor=GRIS, bgcolor=GRIS_SUAVE, size=7)
        fig.add_trace(go.Bar(
            y=y, x=vals, orientation="h", name=f"{ab} · {nombre}", marker=marker,
            text=[f"{ab} {_num(v)}" for v in vals], textposition="inside",
            insidetextanchor="middle",
            textfont=dict(color=TINTA if ab == "E" else "#ffffff", size=12),
            hovertemplate=f"<b>%{{y}}</b><br>{nombre}: %{{x:.1f}} %<extra></extra>"))
    _base(fig, 60 + 36 * len(filas))
    fig.update_layout(barmode="stack", bargap=0.2)
    fig.update_xaxes(range=[0, 100], ticksuffix=" %", dtick=20)
    fig.update_yaxes(autorange="reversed", type="category")
    return fig


def goles_local_visita(tab) -> go.Figure:
    """Goles por partido de local (círculo, línea continua) y visita (cuadrado, punteada)."""
    x = [str(int(t)) for t in tab["temporada"]]
    fig = go.Figure()
    for col, nombre, simbolo, dash, pos in [
            ("goles_local_pp", "Goles de local", "circle", "solid", "top center"),
            ("goles_visita_pp", "Goles de visita", "square", "dash", "bottom center")]:
        fig.add_trace(go.Scatter(
            x=x, y=tab[col], mode="lines+markers+text", name=nombre,
            line=dict(color=TINTA, width=2, dash=dash),
            marker=dict(symbol=simbolo, size=9, color="#ffffff", line=dict(color=TINTA, width=2)),
            text=[_num(v, 2) for v in tab[col]], textposition=pos,
            hovertemplate=f"<b>%{{x}}</b><br>{nombre}: %{{y:.2f}} por partido<extra></extra>"))
    _base(fig, 300)
    fig.update_xaxes(type="category")
    fig.update_yaxes(title="Goles por partido", range=_rango(
        list(tab["goles_local_pp"]) + list(tab["goles_visita_pp"]), 0.25))
    return fig


def distribucion_goles(sel, historico, etiqueta_sel: str) -> go.Figure:
    """Barras de la temporada; el histórico es una línea punteada con marcadores."""
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=sel["goles"], y=sel["pct"], name=etiqueta_sel, marker=dict(color=ACENTO),
        text=[_num(v) for v in sel["pct"]], textposition="inside", insidetextanchor="start",
        textfont=dict(color="#ffffff", size=12),
        hovertemplate=f"<b>%{{x}} goles</b><br>{etiqueta_sel}: %{{y:.1f}} %<extra></extra>"))
    if historico is not None:
        fig.add_trace(go.Scatter(
            x=historico["goles"], y=historico["pct"], mode="lines+markers", name="Histórico",
            line=dict(color=GRIS, width=2, dash="dash"),
            marker=dict(symbol="diamond", size=9, color="#ffffff", line=dict(color=TINTA, width=2)),
            hovertemplate="<b>%{x} goles</b><br>Histórico: %{y:.1f} %<extra></extra>"))
    top = max(list(sel["pct"]) + (list(historico["pct"]) if historico is not None else []))
    _base(fig, 320)
    fig.update_layout(bargap=0.25)
    fig.update_xaxes(title="Goles totales del partido", type="category")
    fig.update_yaxes(title="% de partidos", ticksuffix=" %", range=[0, top * 1.2 + 2])
    return fig


def mapa_calor_minutos(mapa, pct, titulo: str) -> go.Figure:
    """Mapa de calor de goles: tramos (filas, 0-15 arriba) por jornada, y % por tramo al costado."""
    tramos = list(mapa.index)
    jornadas = [int(j) for j in mapa.columns]
    fig = make_subplots(rows=1, cols=2, shared_yaxes=True, column_widths=[0.86, 0.14],
                        horizontal_spacing=0.02)
    fig.add_trace(go.Heatmap(
        z=mapa.to_numpy(), x=[str(j) for j in jornadas], y=tramos, showscale=False,
        colorscale=[[0, "#f1f6fc"], [1, "#5b8fcc"]], zmin=0, xgap=2, ygap=2,
        texttemplate="%{z}", textfont=dict(color=TINTA, size=12),
        hovertemplate="<b>Jornada %{x}</b><br>Tramo %{y}: %{z} goles<extra></extra>"), row=1, col=1)
    valores = [None if v != v else float(v) for v in pct]
    fig.add_trace(go.Bar(
        x=valores, y=tramos, orientation="h", marker=dict(color=ACENTO), showlegend=False,
        text=[_num(v) + " %" for v in valores], textposition="outside", cliponaxis=False,
        hovertemplate="Tramo %{y}: %{x:.1f} % de los goles<extra></extra>"), row=1, col=2)
    _base(fig, 320)
    fig.update_layout(title=dict(text=titulo, x=0, font=dict(size=14, color=TINTA)),
                      margin=dict(l=10, r=60, t=40, b=10), bargap=0.3)
    fig.update_yaxes(autorange="reversed", type="category", gridcolor="rgba(0,0,0,0)")
    fig.update_xaxes(type="category", title="Jornada", row=1, col=1)
    top = max([v for v in valores if v is not None] or [0])
    fig.update_xaxes(range=[0, top * 1.3 + 1], visible=False, row=1, col=2)
    return fig


def localia_equipos(tab, escudos: dict | None = None) -> go.Figure:
    """Barras horizontales agrupadas por equipo: goles a favor (izq.) y en contra (der.) por
    partido, de local (acento) y de visita (gris)."""
    t = tab.assign(_o=tab[["gf_local_pp", "gf_visita_pp"]].mean(axis=1)).sort_values(
        ["_o", "equipo"], ascending=[False, True]).reset_index(drop=True)
    equipos = list(t["equipo"])
    fig = make_subplots(rows=1, cols=2, shared_yaxes=True, horizontal_spacing=0.04,
                        subplot_titles=("Goles a favor por partido", "Goles en contra por partido"))
    for col_n, (cl, cv) in enumerate([("gf_local_pp", "gf_visita_pp"), ("gc_local_pp", "gc_visita_pp")], 1):
        for c, nombre, color in [(cl, "De local", ACENTO), (cv, "De visita", GRIS)]:
            vals = [None if v != v else float(v) for v in t[c]]
            fig.add_trace(go.Bar(
                x=vals, y=equipos, orientation="h", name=nombre, legendgroup=nombre,
                showlegend=col_n == 1, marker=dict(color=color),
                text=[_num(v, 2) for v in vals], textposition="outside", cliponaxis=False,
                hovertemplate=f"<b>%{{y}}</b><br>{nombre}: %{{x:.2f}} por partido<extra></extra>"),
                row=1, col=col_n)
    _base(fig, max(360, 34 * len(equipos) + 110))
    fig.update_layout(barmode="group", bargap=0.25, margin=dict(l=10, r=40, t=50, b=10))
    top = max([v for c in ("gf_local_pp", "gf_visita_pp", "gc_local_pp", "gc_visita_pp")
               for v in t[c] if v == v] or [1])
    fig.update_xaxes(range=[0, top * 1.25 + 0.1], title="Goles por partido")
    fig.update_yaxes(autorange="reversed", type="category", gridcolor="rgba(0,0,0,0)")
    fig.update_annotations(font=dict(size=13, color=SEC))
    # make_subplots usa ejes y1/y2; las imágenes se anclan al primero (y compartido).
    _con_escudos(fig, equipos, escudos)
    return fig


# ---------------------------------------------------------------- E10 (S21): página Equipos
def arbitros_barras(arb, referencia: float | None, linea_txt: str = "") -> go.Figure:
    """Barras horizontales de tarjetas por partido de cada árbitro, del que más al que menos.

    Los de muestra baja van en gris, con «(muestra baja)» en la etiqueta (no solo por color).
    ``referencia``: promedio histórico de la liga, línea punteada vertical.
    """
    n = len(arb)
    pos = list(range(n))
    bajos = [bool(b) for b in arb["muestra_baja"]]
    etiquetas = [f"{a} (muestra baja)" if b else str(a) for a, b in zip(arb["arbitro"], bajos)]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=arb["tarjetas_pp"], y=pos, orientation="h", name="Tarjetas por partido",
        marker=dict(color=[GRIS_SUAVE if b else ACENTO for b in bajos],
                    line=dict(color=[GRIS if b else ACENTO for b in bajos], width=1)),
        text=[_num(v, 2) for v in arb["tarjetas_pp"]], textposition="inside", insidetextanchor="end",
        textfont=dict(color=[TINTA if b else "#ffffff" for b in bajos], size=12),
        customdata=[[a, p, s] for a, p, s in zip(arb["arbitro"], arb["partidos"], arb["pct_sobre_linea"])],
        hovertemplate="<b>%{customdata[0]}</b><br>%{x:.2f} tarjetas por partido<br>"
                      f"%{{customdata[2]:.1f}} % sobre {linea_txt}<br>%{{customdata[1]}} partidos"
                      "<extra></extra>"))
    top = max([v for v in arb["tarjetas_pp"] if v == v] + ([referencia] if referencia else []) or [1])
    if referencia is not None and n:
        fig.add_trace(go.Scatter(
            x=[referencia, referencia], y=[-0.5, n - 0.5], mode="lines",
            name=f"Histórico de la liga ({_num(referencia, 2)})",
            line=dict(color=TINTA, width=1.5, dash="dash"),
            hovertemplate=f"Histórico de la liga: {_num(referencia, 2)}<extra></extra>"))
    _base(fig, max(300, 30 * n + 90))
    fig.update_layout(bargap=0.3, margin=dict(l=10, r=40, t=10, b=10))
    fig.update_xaxes(range=[0, top * 1.2 + 0.2], title="Tarjetas por partido")
    fig.update_yaxes(tickvals=pos, ticktext=etiquetas, range=[n - 0.5, -0.5], gridcolor="rgba(0,0,0,0)")
    return fig


def minutos_tarjetas_barras(pct, historico, etiqueta: str, nombre_ref: str = "Histórico") -> go.Figure:
    """Barras del % de tarjetas por tramo de minutos; la referencia (``nombre_ref``) es un trazo punteado."""
    tramos = list(pct.index)
    pos = list(range(len(tramos)))
    vals = [None if v != v else float(v) for v in pct]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=pos, y=vals, name=etiqueta, marker=dict(color=ACENTO),
        text=[_num(v) + " %" for v in vals], textposition="inside", insidetextanchor="start",
        textfont=dict(color="#ffffff", size=12), customdata=tramos,
        hovertemplate=f"<b>Minutos %{{customdata}}'</b><br>{etiqueta}: %{{y:.1f}} % de las tarjetas"
                      "<extra></extra>"))
    hv = []
    if historico is not None:
        hv = [None if v != v else float(v) for v in historico]
        xs, ys = [], []
        for p, v in zip(pos, hv):
            if v is not None:
                xs += [p - 0.4, p + 0.4, None]
                ys += [v, v, None]
        fig.add_trace(go.Scatter(
            x=xs, y=ys, mode="lines", name=nombre_ref, line=dict(color=TINTA, width=2.5, dash="dash"),
            hoverinfo="skip"))
        fig.add_trace(go.Scatter(
            x=pos, y=hv, mode="markers", name=f"{nombre_ref} (valor)", showlegend=False,
            marker=dict(size=14, color="rgba(0,0,0,0)"), customdata=tramos,
            hovertemplate=f"<b>Minutos %{{customdata}}'</b><br>{nombre_ref}: %{{y:.1f}} %<extra></extra>"))
    top = max([v for v in vals + hv if v is not None] or [10])
    _base(fig, 320)
    fig.update_layout(bargap=0.3, margin=dict(l=10, r=10, t=30, b=10))
    fig.update_xaxes(tickvals=pos, ticktext=[f"{t}'" for t in tramos], title="Tramo del partido (minutos)",
                     range=[-0.6, len(pos) - 0.4])
    fig.update_yaxes(title="% de las tarjetas", ticksuffix=" %", range=[0, top * 1.25 + 2])
    return fig


# ---------------------------------------------------------------- S23: ficha de equipo
def _trazos_punteados(fig, xs, pos, nombre, color, ancho, medio=0.36):
    """Un trazo vertical punteado por barra (marca de referencia); salta los valores vacíos."""
    x, y = [], []
    for v, p in zip(xs, pos):
        if v is not None and v == v:
            x += [v, v, None]
            y += [p - medio, p + medio, None]
    if x:
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines", name=nombre, hoverinfo="skip",
                                 line=dict(color=color, width=ancho, dash="dash")))


def ficha_barras(etiquetas, equipo, liga, historico, nombre_equipo: str, sufijo: str = "",
                 decimales: int = 1, rango_max: float | None = None) -> go.Figure:
    """Barras horizontales del equipo (acento, valor dentro del extremo), la liga como trazo punteado
    oscuro y el histórico como trazo punteado fino gris. ``sufijo``: ``" %"`` o ``""``."""
    n = len(etiquetas)
    pos = list(range(n))
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=equipo, y=pos, orientation="h", name=nombre_equipo, marker=dict(color=ACENTO),
        text=[_num(v, decimales) + sufijo for v in equipo], textposition="inside",
        insidetextanchor="end", textfont=dict(color="#ffffff", size=12),
        customdata=[[e, _num(l, decimales), _num(h, decimales)] for e, l, h in zip(etiquetas, liga, historico)],
        hovertemplate=f"<b>%{{customdata[0]}}</b><br>{nombre_equipo}: %{{x:.{decimales}f}}{sufijo}<br>"
                      f"Liga: %{{customdata[1]}}{sufijo}<br>Histórico: %{{customdata[2]}}{sufijo}"
                      "<extra></extra>"))
    _trazos_punteados(fig, liga, pos, "Liga", TINTA, 2.5)
    tiene_hist = any(h is not None and h == h for h in historico)
    if tiene_hist:
        _trazos_punteados(fig, historico, pos, "Histórico", GRIS, 1.5)
    todos = [v for v in list(equipo) + list(liga) + list(historico) if v is not None and v == v]
    tope = rango_max if rango_max is not None else (max(todos) if todos else 1) * 1.15
    _base(fig, max(150, 46 * n + 70))
    fig.update_layout(bargap=0.35, margin=dict(l=10, r=10, t=30, b=10))
    fig.update_xaxes(range=[0, tope], ticksuffix=sufijo)
    fig.update_yaxes(tickvals=pos, ticktext=list(etiquetas), range=[n - 0.5, -0.5],
                     gridcolor="rgba(0,0,0,0)")
    return fig


def ranking_jugadores_barras(df, columna: str, etiqueta: str, escudos: dict | None = None,
                             decimales: int = 0) -> go.Figure:
    """Barras horizontales de un ranking de jugadores (del mayor al menor), con «Jugador · Equipo».

    ``escudos``: equipo -> data URI; se dibuja junto a la etiqueta de cada jugador (con ``_con_escudos``).
    """
    n = len(df)
    pos = list(range(n))
    etiquetas = [f"{j} · {e}" for j, e in zip(df["jugador"], df["equipo"])]
    vals = [float(v) for v in df[columna]]
    fig = go.Figure(go.Bar(
        x=vals, y=pos, orientation="h", name=etiqueta, marker=dict(color=ACENTO),
        text=[_num(v, decimales) for v in vals], textposition="inside", insidetextanchor="end",
        textfont=dict(color="#ffffff", size=12), customdata=etiquetas,
        hovertemplate=f"<b>%{{customdata}}</b><br>%{{x:.{decimales}f}} {etiqueta.lower()}<extra></extra>"))
    _base(fig, max(260, 28 * n + 70))
    fig.update_layout(bargap=0.3, margin=dict(l=10, r=30, t=10, b=10), showlegend=False)
    entero = decimales == 0 and vals and max(vals) <= 12
    fig.update_xaxes(range=[0, (max(vals) if vals else 1) * 1.15], title=etiqueta, dtick=1 if entero else None)
    fig.update_yaxes(tickvals=pos, ticktext=etiquetas, range=[n - 0.5, -0.5], gridcolor="rgba(0,0,0,0)")
    _con_escudos(fig, list(df["equipo"]), escudos, sizex=0.05, standoff=34)
    return fig


def dependencia_barras(dep, total: int, equipo: str) -> go.Figure:
    """% de los goles del equipo que hace cada jugador (barras ordenadas, goles entre paréntesis)."""
    n = len(dep)
    pos = list(range(n))
    vals = [float(v) for v in dep["pct_goles"]]
    fig = go.Figure(go.Bar(
        x=vals, y=pos, orientation="h", marker=dict(color=ACENTO),
        text=[f"{_num(v)} % ({int(g)})" for v, g in zip(vals, dep["goles"])], textposition="inside",
        insidetextanchor="end", textfont=dict(color="#ffffff", size=12), customdata=dep["jugador"],
        hovertemplate=f"<b>%{{customdata}}</b><br>%{{x:.1f}} % de los {total} goles de {equipo}<extra></extra>"))
    _base(fig, max(220, 30 * n + 70))
    fig.update_layout(bargap=0.3, margin=dict(l=10, r=30, t=10, b=10), showlegend=False)
    fig.update_xaxes(range=[0, 100], ticksuffix=" %", dtick=20)
    fig.update_yaxes(tickvals=pos, ticktext=list(dep["jugador"]), range=[n - 0.5, -0.5],
                     gridcolor="rgba(0,0,0,0)")
    return fig


# ---------------------------------------------------------------- S24: Equipos · por mercado
def mercado_jornada_barras(jor, historico: float | None, etiqueta: str, decimales: int = 1) -> go.Figure:
    """Barras del promedio por partido de cada jornada y el histórico como línea punteada."""
    x = [int(j) for j in jor["jornada"]]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=x, y=jor["valor_pp"], name=etiqueta, marker=dict(color=ACENTO), customdata=jor["partidos"],
        hovertemplate=f"<b>Jornada %{{x}}</b><br>%{{y:.{decimales}f}} {etiqueta.lower()}<br>"
                      "%{customdata} partidos<extra></extra>"))
    if historico is not None and x:
        fig.add_trace(go.Scatter(
            x=[min(x) - 0.5, max(x) + 0.5], y=[historico] * 2, mode="lines",
            name=f"Histórico ({_num(historico, decimales)})", line=dict(color=TINTA, width=2, dash="dash"),
            hovertemplate=f"Histórico: {_num(historico, decimales)}<extra></extra>"))
    _base(fig, 320)
    fig.update_layout(bargap=0.25)
    fig.update_xaxes(title="Jornada", tickmode="linear", tick0=min(x) if x else 1,
                     dtick=1 if len(x) <= 15 else 2, tickformat="d",
                     range=[min(x) - 0.5, max(x) + 0.5] if x else None)
    fig.update_yaxes(title=etiqueta, rangemode="tozero")
    return fig


def ranking_mercado_barras(rank, resaltado: str | None, nombre_favor: str, nombre_contra: str,
                           nombre_pct: str, escudos: dict | None = None, decimales: int = 2) -> go.Figure:
    """Barras horizontales por equipo (propio por partido), marcador del rival, promedio de la liga
    punteado y, a la derecha, favor · contra · % sobre la línea. El equipo resaltado usa ★ y el acento."""
    n = len(rank)
    pos = list(range(n))
    equipos = list(rank["equipo"])
    es_sel = [e == resaltado for e in equipos]
    liga = float(rank["favor_pp"].mean()) if n else None
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=rank["favor_pp"], y=pos, orientation="h", name=nombre_favor,
        marker=dict(color=[ACENTO if s else GRIS for s in es_sel]),
        customdata=[[e, _num(c, decimales), _num(p)] for e, c, p in
                    zip(equipos, rank["contra_pp"], rank["pct_linea"])],
        hovertemplate=f"<b>%{{customdata[0]}}</b><br>{nombre_favor}: %{{x:.{decimales}f}}<br>"
                      f"{nombre_contra}: %{{customdata[1]}}<br>{nombre_pct}: %{{customdata[2]}} %"
                      "<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=rank["contra_pp"], y=pos, mode="markers", name=nombre_contra,
        marker=dict(symbol="diamond", size=10, color="#ffffff", line=dict(color=TINTA, width=2)),
        hovertemplate=f"<b>%{{text}}</b><br>{nombre_contra}: %{{x:.{decimales}f}}<extra></extra>",
        text=equipos))
    if liga is not None:
        fig.add_trace(go.Scatter(
            x=[liga, liga], y=[-0.5, n - 0.5], mode="lines",
            name=f"Promedio de la liga ({_num(liga, decimales)})",
            line=dict(color=TINTA, width=1.5, dash="dash"),
            hovertemplate=f"Promedio de la liga: {_num(liga, decimales)}<extra></extra>"))
    _base(fig, max(360, 30 * n + 110))
    fig.update_layout(margin=dict(l=10, r=150, t=40, b=10), bargap=0.35)
    fig.add_annotation(x=1.0, xref="paper", xanchor="left", xshift=8, y=1.0, yref="paper", yanchor="bottom",
                       text=f"<b>{nombre_favor.split(' ')[0]} · contra · %</b>", showarrow=False,
                       font=dict(color=SEC, size=11))
    for p, f_, c_, v_, s_ in zip(pos, rank["favor_pp"], rank["contra_pp"], rank["pct_linea"], es_sel):
        txt = f"{_num(f_, decimales)} · {_num(c_, decimales)} · {_num(v_)} %"
        fig.add_annotation(x=1.0, xref="paper", xanchor="left", xshift=8, y=p, yref="y",
                           text=f"<b>{txt}</b>" if s_ else txt, showarrow=False,
                           font=dict(color=TINTA, size=12))
    top = max([v for v in list(rank["favor_pp"]) + list(rank["contra_pp"]) if v == v] or [1])
    fig.update_xaxes(range=[0, top * 1.15 + 0.1])
    fig.update_yaxes(tickvals=pos, ticktext=[f"<b>★ {e}</b>" if s else e for e, s in zip(equipos, es_sel)],
                     range=[n - 0.5, -0.5], gridcolor="rgba(0,0,0,0)")
    _con_escudos(fig, equipos, escudos, sizex=0.06, standoff=40)
    return fig


def eficacia_dispersion(ef, liga: dict, resaltado: str | None, lado_txt: str,
                        escudos: dict | None = None) -> go.Figure:
    """Un punto por equipo: tiros al arco por partido (x) y goles por tiro al arco (y), con el escudo
    como punto (``layout.images`` en coordenadas de datos) y las líneas del promedio de la liga."""
    d = ef.dropna(subset=["arco_pp", "goles_por_tiro_arco"])
    xs, ys, equipos = list(d["arco_pp"]), list(d["goles_por_tiro_arco"]), list(d["equipo"])
    valores_x = xs + ([liga["arco_pp"]] if liga.get("arco_pp") is not None else [])
    valores_y = ys + ([liga["goles_por_tiro_arco"]] if liga.get("goles_por_tiro_arco") is not None else [])
    x0, x1 = (min(valores_x), max(valores_x)) if valores_x else (0, 1)
    y0, y1 = (min(valores_y), max(valores_y)) if valores_y else (0, 1)
    px, py = (x1 - x0) * 0.1 + 0.2, (y1 - y0) * 0.12 + 0.01
    rx, ry = [x0 - px, x1 + px], [max(0, y0 - py), y1 + py]
    con_escudo = [bool(escudos and escudos.get(e)) for e in equipos]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=xs, y=ys, mode="markers+text", name="Equipos", showlegend=False,
        marker=dict(size=[28 if c else 12 for c in con_escudo],
                    color=["rgba(0,0,0,0)" if c else ACENTO for c in con_escudo],
                    line=dict(color=[ACENTO if e == resaltado else "rgba(0,0,0,0)" for e in equipos],
                              width=3)),
        text=["" if c else e for e, c in zip(equipos, con_escudo)], textposition="top center",
        customdata=equipos,
        hovertemplate=f"<b>%{{customdata}}</b><br>Tiros al arco {lado_txt}: %{{x:.2f}} por partido<br>"
                      "Goles por tiro al arco: %{y:.3f}<extra></extra>"))
    sx, sy = (rx[1] - rx[0]) * 0.055, (ry[1] - ry[0]) * 0.09
    for x, y, e, c in zip(xs, ys, equipos, con_escudo):
        if c:
            fig.add_layout_image(dict(source=escudos[e], xref="x", yref="y", x=x, y=y, sizex=sx, sizey=sy,
                                      xanchor="center", yanchor="middle", sizing="contain", layer="above"))
    if resaltado in equipos:
        i = equipos.index(resaltado)
        fig.add_annotation(x=xs[i], y=ys[i], text=f"<b>★ {resaltado}</b>", showarrow=False, yshift=26,
                           font=dict(color=ACENTO, size=12))
    if liga.get("arco_pp") is not None:
        fig.add_vline(x=liga["arco_pp"], line=dict(color=TINTA, width=1.5, dash="dash"),
                      annotation_text=f"Liga {_num(liga['arco_pp'], 2)}", annotation_position="top",
                      annotation_font=dict(color=SEC, size=11))
    if liga.get("goles_por_tiro_arco") is not None:
        fig.add_hline(y=liga["goles_por_tiro_arco"], line=dict(color=TINTA, width=1.5, dash="dash"),
                      annotation_text=f"Liga {_num(liga['goles_por_tiro_arco'], 3)}",
                      annotation_position="top right", annotation_font=dict(color=SEC, size=11))
    _base(fig, 480)
    fig.update_layout(margin=dict(l=10, r=10, t=30, b=10))
    fig.update_xaxes(range=rx, title=f"Tiros al arco {lado_txt} por partido")
    fig.update_yaxes(range=ry, title="Goles por tiro al arco", tickformat=".2f")
    return fig


def faltas_mancuerna(f, resaltado: str | None, escudos: dict | None = None) -> go.Figure:
    """Mancuerna por equipo: faltas cometidas (círculo) y recibidas (cuadrado) por partido, ordenado por
    cometidas, con el promedio de la liga punteado."""
    n = len(f)
    pos = list(range(n))
    equipos = list(f["equipo"])
    es_sel = [e == resaltado for e in equipos]
    fig = go.Figure()
    x, y = [], []
    for p, a, b in zip(pos, f["cometidas_pp"], f["recibidas_pp"]):
        x += [a, b, None]
        y += [p, p, None]
    fig.add_trace(go.Scatter(x=x, y=y, mode="lines", showlegend=False, hoverinfo="skip",
                             line=dict(color=GRIS_SUAVE, width=3)))
    fig.add_trace(go.Scatter(
        x=f["cometidas_pp"], y=pos, mode="markers", name="Cometidas",
        marker=dict(symbol="circle", size=[14 if s else 11 for s in es_sel], color=ACENTO,
                    line=dict(color=TINTA, width=1.5)),
        customdata=equipos, hovertemplate="<b>%{customdata}</b><br>Cometidas: %{x:.2f} por partido"
                                          "<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=f["recibidas_pp"], y=pos, mode="markers", name="Recibidas",
        marker=dict(symbol="square", size=[13 if s else 10 for s in es_sel], color="#ffffff",
                    line=dict(color=TINTA, width=2)),
        customdata=equipos, hovertemplate="<b>%{customdata}</b><br>Recibidas: %{x:.2f} por partido"
                                          "<extra></extra>"))
    liga = float(f["cometidas_pp"].mean()) if n else None
    if liga is not None:
        fig.add_trace(go.Scatter(
            x=[liga, liga], y=[-0.5, n - 0.5], mode="lines", name=f"Promedio de la liga ({_num(liga, 2)})",
            line=dict(color=TINTA, width=1.5, dash="dash"),
            hovertemplate=f"Promedio de la liga: {_num(liga, 2)}<extra></extra>"))
    _base(fig, max(360, 30 * n + 110))
    fig.update_layout(margin=dict(l=10, r=20, t=40, b=10))
    valores = [v for v in list(f["cometidas_pp"]) + list(f["recibidas_pp"]) if v == v] or [1]
    fig.update_xaxes(range=[min(valores) * 0.9, max(valores) * 1.05], title="Faltas por partido")
    fig.update_yaxes(tickvals=pos, ticktext=[f"<b>★ {e}</b>" if s else e for e, s in zip(equipos, es_sel)],
                     range=[n - 0.5, -0.5], gridcolor="rgba(0,0,0,0)")
    _con_escudos(fig, equipos, escudos, sizex=0.06, standoff=40)
    return fig


def calibracion_curva(cal, elegido: str | None = None) -> go.Figure:
    """Curva de calibración de un mercado: p media predicha frente a frecuencia observada.

    ``cal``: filas de ``calibracion_ml`` de UN mercado (``modelo, bin, p_media, frecuencia, n``).
    Una línea con marcadores por modelo (``liga`` en gris con rombos, el resto en el acento con
    círculos) y la diagonal ideal punteada.
    """
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Calibración ideal",
                             line=dict(color=GRIS_SUAVE, dash="dash", width=1.5), hoverinfo="skip"))
    for modelo, g in cal.sort_values("bin").groupby("modelo", sort=False):
        es_liga = modelo == "liga"
        nombre = "Liga (referencia)" if es_liga else f"Modelo ({modelo})"
        fig.add_trace(go.Scatter(
            x=g["p_media"], y=g["frecuencia"], mode="lines+markers", name=nombre,
            line=dict(color=GRIS if es_liga else ACENTO, width=2),
            marker=dict(symbol="diamond" if es_liga else "circle", size=8,
                        color=GRIS if es_liga else ACENTO),
            customdata=g["n"],
            hovertemplate="p media %{x:.1%}<br>frecuencia %{y:.1%}<br>n = %{customdata}<extra>"
                          + nombre + "</extra>"))
    _base(fig, alto=380)
    fig.update_xaxes(title_text="Probabilidad predicha (media del bin)", range=[0, 1], tickformat=".0%")
    fig.update_yaxes(title_text="Frecuencia observada", range=[0, 1], tickformat=".0%")
    return fig


# ---------------------------------------------------------------- E7 (S28): previa del partido
_ESTILOS_PREVIA = {  # relleno, borde, trama y color del texto de cada serie
    "modelo": (ACENTO, ACENTO, "", "#ffffff"),
    "local": (SEC, SEC, "", "#ffffff"),
    "visita": ("#ffffff", TINTA, "", TINTA),
    "h2h": ("#ffffff", ACENTO, "/", TINTA),
    "mercado": ("#f3e3c3", "#a86a12", "", TINTA),  # probabilidad de la casa de apuestas, sin margen
}


def previa_barras(etiquetas, series, referencia=None, nombre_ref: str = "Liga") -> go.Figure:
    """Barras horizontales agrupadas en % (una fila por mercado): ``series`` es una lista de
    ``(nombre, valores, estilo)`` con estilo ``modelo`` (acento), ``local`` (gris), ``visita`` (blanco con
    borde), ``h2h`` (trama) o ``mercado`` (ocre: casa de apuestas, sin margen). ``referencia`` (uno por fila o vacío) va como trazo punteado oscuro."""
    n = len(etiquetas)
    pos = list(range(n))
    fig = go.Figure()
    for nombre, valores, estilo in series:
        relleno, borde, trama, texto = _ESTILOS_PREVIA[estilo]
        vals = [None if v is None or v != v else float(v) for v in valores]
        fig.add_trace(go.Bar(
            x=vals, y=pos, orientation="h", name=nombre,
            marker=dict(color=relleno, line=dict(color=borde, width=1.5),
                        pattern=dict(shape=trama, fgcolor=ACENTO, size=6) if trama else None),
            text=["" if v is None else _num(v) + " %" for v in vals], textposition="outside",
            textfont=dict(color=TINTA, size=12), cliponaxis=False,
            customdata=list(etiquetas),
            hovertemplate=f"<b>%{{customdata}}</b><br>{nombre}: %{{x:.1f}} %<extra></extra>"))
    if referencia is not None:
        _trazos_punteados(fig, referencia, pos, nombre_ref, TINTA, 2.5, medio=0.45)
    _base(fig, max(170, (22 * max(len(series), 1) + 26) * n + 70))
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.08, margin=dict(l=10, r=50, t=30, b=10))
    fig.update_xaxes(range=[0, 112], ticksuffix=" %", tickvals=[0, 25, 50, 75, 100])
    fig.update_yaxes(tickvals=pos, ticktext=list(etiquetas), range=[n - 0.5, -0.5],
                     gridcolor="rgba(0,0,0,0)")
    return fig


def previa_minutos(tramos, favor, contra, liga, nombre_favor: str, nombre_contra: str) -> go.Figure:
    """% de los goles por tramo: a favor del atacante (acento) y en contra del defensor (blanco con borde),
    con el % de la liga como trazo punteado en cada tramo."""
    pos = list(range(len(tramos)))
    fig = go.Figure()
    for nombre, valores, estilo in ((nombre_favor, favor, "modelo"), (nombre_contra, contra, "visita")):
        relleno, borde, _, _ = _ESTILOS_PREVIA[estilo]
        vals = [None if v is None or v != v else float(v) for v in valores]
        fig.add_trace(go.Bar(
            x=pos, y=vals, name=nombre, marker=dict(color=relleno, line=dict(color=borde, width=1.5)),
            text=["" if v is None else _num(v) for v in vals], textposition="outside",
            textfont=dict(color=TINTA, size=12), cliponaxis=False, customdata=list(tramos),
            hovertemplate=f"<b>Minutos %{{customdata}}'</b><br>{nombre}: %{{y:.1f}} %<extra></extra>"))
    lg = [None if v is None or v != v else float(v) for v in liga]
    xs, ys = [], []
    for p, v in zip(pos, lg):
        if v is not None:
            xs += [p - 0.45, p + 0.45, None]
            ys += [v, v, None]
    if xs:
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="Liga: % de goles del tramo",
                                 line=dict(color=TINTA, width=2.5, dash="dash"), hoverinfo="skip"))
    todos = [v for v in list(favor) + list(contra) + lg if v is not None and v == v]
    _base(fig, 320)
    fig.update_layout(barmode="group", bargap=0.3, margin=dict(l=10, r=10, t=30, b=10))
    fig.update_xaxes(tickvals=pos, ticktext=[f"{t}'" for t in tramos], title="Tramo del partido (minutos)")
    fig.update_yaxes(title="% de los goles", ticksuffix=" %", range=[0, (max(todos) if todos else 10) * 1.25 + 2])
    return fig


def previa_cara_a_cara(tabla) -> go.Figure:
    """Goles de cada partido del cara a cara (más reciente arriba) con la línea de 2,5 goles punteada."""
    n = len(tabla)
    pos = list(range(n))
    etiquetas = [f"{f:%d-%m-%Y} · {l} {m.replace('-', '–')} {v}"
                 for f, l, m, v in zip(tabla["fecha"], tabla["local"], tabla["marcador"], tabla["visita"])]
    goles = [int(g) for g in tabla["goles_total"]]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=goles, y=pos, orientation="h", name="Goles del partido", marker=dict(color=ACENTO),
        text=[str(g) for g in goles], textposition="outside", textfont=dict(color=TINTA, size=12),
        cliponaxis=False, customdata=etiquetas,
        hovertemplate="<b>%{customdata}</b><br>%{x} goles<extra></extra>"))
    fig.add_trace(go.Scatter(x=[2.5, 2.5], y=[-0.5, n - 0.5], mode="lines", name="Línea de 2,5 goles",
                             line=dict(color=TINTA, width=2, dash="dash"), hoverinfo="skip"))
    _base(fig, max(170, 34 * n + 70))
    fig.update_layout(margin=dict(l=10, r=30, t=30, b=10))
    fig.update_xaxes(range=[0, max(goles + [6]) + 0.8], dtick=1, title="Goles del partido")
    fig.update_yaxes(tickvals=pos, ticktext=etiquetas, range=[n - 0.5, -0.5], gridcolor="rgba(0,0,0,0)")
    return fig
