"""Gráficos Plotly de Tendencias de la liga (puros: sin Streamlit).

Paleta del boceto 03. Decimales con coma (``separators=",."``). Ningún dato se
distingue solo por color: hay marcadores, trazos y tramas distintos.
"""
from __future__ import annotations

import plotly.graph_objects as go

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
                    etiqueta_ref: str = "Liga") -> go.Figure:
    """Barras horizontales por equipo (``columna`` en %), marcadores secundarios.

    ``marcadores``: lista de (columna, símbolo plotly, nombre en leyenda).
    El equipo resaltado usa el acento y el prefijo "★".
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
    _base(fig, max(360, 26 * n + 110))
    fig.update_layout(margin=dict(l=10, r=70, t=10, b=10), bargap=0.35)
    for p, v, s_ in zip(pos, rank[columna], es_sel):  # columna "Total %" en el margen derecho
        fig.add_annotation(x=1.0, xref="paper", xanchor="left", xshift=8, y=p, yref="y",
                           text=f"<b>{_num(v)}</b>" if s_ else _num(v), showarrow=False,
                           font=dict(color=TINTA, size=12))
    fig.update_xaxes(range=[0, 100], ticksuffix=" %", dtick=20)
    fig.update_yaxes(tickvals=pos, ticktext=etiquetas, range=[n - 0.5, -0.5], gridcolor="rgba(0,0,0,0)")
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
    """Barras agrupadas: temporada (sólida) frente al histórico (rayada)."""
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=sel["goles"], y=sel["pct"], name=etiqueta_sel, marker=dict(color=ACENTO),
        text=[_num(v) for v in sel["pct"]], textposition="outside",
        hovertemplate=f"<b>%{{x}} goles</b><br>{etiqueta_sel}: %{{y:.1f}} %<extra></extra>"))
    if historico is not None:
        fig.add_trace(go.Bar(
            x=historico["goles"], y=historico["pct"], name="Histórico (rayado)",
            marker=dict(color="#ffffff", line=dict(color=GRIS, width=1.5),
                        pattern=dict(shape="/", fgcolor=GRIS, bgcolor="#ffffff", size=7)),
            text=[_num(v) for v in historico["pct"]], textposition="outside",
            hovertemplate="<b>%{x} goles</b><br>Histórico: %{y:.1f} %<extra></extra>"))
    top = max(list(sel["pct"]) + (list(historico["pct"]) if historico is not None else []))
    _base(fig, 320)
    fig.update_layout(barmode="group", bargap=0.25)
    fig.update_xaxes(title="Goles totales del partido", type="category")
    fig.update_yaxes(title="% de partidos", ticksuffix=" %", range=[0, top * 1.2 + 2])
    return fig
