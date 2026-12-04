"""Página Previa del partido (E7, S28): informe guiado por preguntas de apuesta para un partido por jugar.

Sigue el boceto ``design/previa-partido/03-informe-guiado.html`` con componentes de Streamlit y Plotly.
La carga ``app/app.py`` con ``st.navigation``. Cálculos puros en ``app/previa_stats.py``.
"""
import html
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datos  # noqa: E402
import escudos  # noqa: E402
import estadisticas as est  # noqa: E402
import graficos as gr  # noqa: E402
import equipos_stats as eqs  # noqa: E402
import juego_responsable as jr  # noqa: E402
import modelo_app as ma  # noqa: E402
import previa_stats as ps  # noqa: E402

ACENTO, ACENTO_SUAVE, TINTA, SEC, LINEA = "#1d5fa8", "#e8f0fa", "#1b2430", "#556070", "#dde2ea"
INSIGNIAS = {  # color, fondo, borde
    ps.CONFIABLE: ("#2f5a45", "#f0f5f2", "#c3d6cb"),
    ps.CONFIABLE_EN_PARTE: ("#2f5a45", "#ffffff", "#c3d6cb"),
    ps.ORIENTATIVO: ("#7a4a00", "#fdf2df", "#a86a12"),
    ps.DATOS_REALES: (SEC, "#ffffff", "#8793a1"),
}
FAMILIAS = {"Todos": None, "Goles": "goles", "Ambos marcan": "ambos_marcan", "Córners": "corners",
            "Tarjetas": "tarjetas"}
VER_TABLA = "Ver los datos como tabla"
COMO_LEER = "¿Cómo leer esta sección?"
FUENTE = ("**Fuente:** base Supabase del proyecto: partidos, calendario (fecha, hora, estadio y árbitro), eventos "
          "con minuto, estadísticas por equipo y el modelo (`pronosticos_ml` y `validacion_ml`). Cuotas de referencia "
          "de OddsPapi (`cuotas_ml`), si las hay.")
CUOTAS = ("**Cuota justa** = 1 ÷ probabilidad del modelo. **Cuota de mercado**: Pinnacle o, si Pinnacle no tiene ese "
          "mercado, bet365. **Casa sin margen**: la probabilidad que implica la cuota después de quitarle el margen de "
          "la casa. **Modelo − casa**: diferencia en puntos porcentuales; es solo una comparación entre dos "
          "estimaciones, no una recomendación de apuesta.")


# ---------- piezas ----------
def _insignia(txt: str) -> str:
    color, fondo, borde = INSIGNIAS.get(txt, INSIGNIAS[ps.DATOS_REALES])
    return (f"<span style='display:inline-block;font-size:.78rem;font-weight:700;padding:1px 9px;"
            f"border-radius:999px;border:1px solid {borde};color:{color};background:{fondo};"
            f"white-space:nowrap'>{html.escape(txt)}</span>")


def _conclusion(insignia: str, texto: str, destino=None) -> None:
    caja = destino or st
    caja.markdown(
        f"<div style='border-left:4px solid {ACENTO};background:{ACENTO_SUAVE};border-radius:0 8px 8px 0;"
        f"padding:10px 14px;margin:0 0 12px'>{_insignia(insignia)}"
        f"<p style='margin:6px 0 0;font-size:1.05rem;color:{TINTA}'>{html.escape(texto, quote=False)}</p></div>",
        unsafe_allow_html=True)


def _equipo_html(nombre: str, lado: str, derecha: bool = False) -> str:
    uri = escudos.data_uri(nombre)
    img = f"<img src='{uri}' height='48' style='vertical-align:middle'>" if uri else ""
    texto = (f"<div><small style='color:{SEC};text-transform:uppercase;letter-spacing:.06em'>{lado}</small><br>"
             f"<b style='font-size:1.45rem'>{html.escape(nombre)}</b></div>")
    partes = [texto, img] if derecha else [img, texto]
    alinear = "flex-end;text-align:right" if derecha else "flex-start"
    return f"<div style='display:flex;align-items:center;gap:12px;justify-content:{alinear}'>{''.join(partes)}</div>"


def _num(v, d=2) -> str:
    return est.fmt_num(None if v is None or v != v else v, d)


def _menos(filas: pd.DataFrame) -> None:
    """Pie con «menos de» = 1 − probabilidad del modelo de cada mercado."""
    partes = []
    for f in filas.itertuples():
        if f.prob != f.prob:
            continue
        nombre = "No marcan ambos" if f.mercado == "ambos_marcan" else \
            f.etiqueta.replace("Más de", "Menos de").replace("más de", "menos de")
        partes.append(f"{nombre}: {ps.pct(f.menos * 100)}")
    if partes:
        st.caption(" · ".join(partes) + " (1 − probabilidad del modelo)")


def _barras(m: pd.DataFrame, slugs, etiquetas, L, V, tt, con_pron, extra=None, ref_nombre="Liga"):
    filas = m.loc[slugs]
    series = []
    if con_pron:
        series.append(("Modelo: probabilidad", list(filas["prob"] * 100), "modelo"))
    series += [(f"{L}: % de sus partidos {tt}", list(filas["frec_local"]), "local"),
               (f"{V}: % de sus partidos {tt}", list(filas["frec_visita"]), "visita")]
    if extra:
        series.append(extra)
    if con_pron and "prob_mercado" in filas and filas["prob_mercado"].notna().any():
        series.append(("Casa de apuestas: prob. sin margen", list(filas["prob_mercado"] * 100), "mercado"))
    st.plotly_chart(gr.previa_barras(etiquetas, series, list(filas["liga"]), f"{ref_nombre} {tt}"),
                    width="stretch", key=f"previa_barras_{slugs[0]}")
    _menos(filas)


def _hay_cuotas(m: pd.DataFrame) -> bool:
    return "cuota_mercado" in m and bool(m["cuota_mercado"].notna().any())


def _pp(v) -> str:
    return "—" if v is None or v != v else f"{'+' if v > 0 else ''}{est.fmt_num(v, 1)} pp"


def _tabla_mercados(m: pd.DataFrame, slugs, L, V, tt) -> pd.DataFrame:
    f = m.loc[slugs]
    t = pd.DataFrame({"Mercado": f["etiqueta"], "Modelo: más / sí": [ps.pct(p * 100) for p in f["prob"]],
                      "Menos / no": [ps.pct(p * 100) for p in f["menos"]],
                      f"{L} {tt}": [ps.pct(v) for v in f["frec_local"]],
                      f"{V} {tt}": [ps.pct(v) for v in f["frec_visita"]],
                      f"Liga {tt}": [ps.pct(v) for v in f["liga"]],
                      "Validación": [_validacion(f.loc[s]) for s in slugs]})
    if _hay_cuotas(m):
        t.insert(3, "Cuota justa", [_num(1 / p if p == p and p > 0 else None) for p in f["prob"]])
        t.insert(4, "Cuota de mercado", [_num(c) if c == c else "—" for c in f["cuota_mercado"]])
        t.insert(5, "Casa", [c if isinstance(c, str) else "—" for c in f["casa_cuota"]])
        t.insert(6, "Casa sin margen", [ps.pct(p * 100) for p in f["prob_mercado"]])
        t.insert(7, "Modelo − casa", [_pp(d) for d in f["diferencia_pp"]])
    return t


def _validacion(fila) -> str:
    if fila["prob"] != fila["prob"]:
        return "Sin pronóstico"
    return ps.CONFIABLE if fila["confiable"] else ps.ORIENTATIVO


def _como_leer(texto: str) -> None:
    with st.expander(COMO_LEER):
        st.markdown(texto)


# ---------- carga ----------
def _error(e: Exception) -> None:
    st.error(f"No se pudieron leer los datos de Supabase: {e}")
    st.info("Revisa la conexión y que SUPABASE_URL y SUPABASE_KEY (la clave publishable) estén en "
            "`.streamlit/secrets.toml` o en las variables de entorno, y vuelve a cargar la página.")
    st.stop()


def cargar():
    try:
        with st.spinner("Cargando la previa desde Supabase: partidos, eventos y el pronóstico del modelo…"):
            cal = datos.cargar_calendario_previa()
            partidos = est.preparar(datos.cargar_partidos(), datos.cargar_calendario())
            equipos = datos.cargar_equipos()
            eventos = datos.cargar_eventos()
            pron = datos.cargar_pronosticos()
            chile = datos.liga_actual() == datos.LIGA_POR_DEFECTO
            validacion = datos.cargar_validacion() if chile and len(pron) else pd.DataFrame()
    except Exception as e:  # noqa: BLE001 - se muestra explicado, sin traceback
        _error(e)
    return cal, partidos, equipos, eventos, pron, validacion, _cargar_cuotas() if len(pron) else pd.DataFrame()


def _cargar_cuotas() -> pd.DataFrame:
    """Cuotas de referencia; sin tabla o sin datos la previa sigue igual, y otro error solo se avisa."""
    try:
        return datos.cargar_cuotas()
    except Exception as e:  # noqa: BLE001
        st.warning(f"No se pudieron leer las cuotas de referencia: {e}")
        return pd.DataFrame()


def _hoy() -> pd.Timestamp:
    return pd.Timestamp.now(tz="America/Santiago").tz_localize(None).normalize()


# ---------- vista de la fecha (S29) ----------
CLAVE_ELEGIDO = "previa_partido"
CSS_FECHA = (f"<style>.st-key-previa_tarjeta_elegida{{border:2px solid {ACENTO} !important;"
             f"box-shadow:0 0 0 2px {ACENTO};background:#f7faff}}</style>")


def _elegir(clave: str) -> None:
    st.session_state[CLAVE_ELEGIDO] = clave


def _tarjeta_fecha_html(p: dict, elegido: bool) -> str:
    def equipo(nombre, lado):
        uri = escudos.data_uri(nombre)
        img = f"<img src='{uri}' height='28' width='28' alt=''>" if uri else ""
        return (f"<div style='display:flex;align-items:center;gap:8px;font-weight:700;line-height:1.25'>{img}"
                f"<span>{html.escape(nombre)}</span><span style='margin-left:auto;font-size:.7rem;color:{SEC};"
                f"text-transform:uppercase;letter-spacing:.05em'>{lado}</span></div>")
    arb = html.escape(p["arbitro"])
    if p["arbitro"] == ps.POR_CONFIRMAR:
        arb = f"<span style='font-weight:400;font-size:.8rem;color:#7a4a00'>◷ {arb}</span>"
    estado = (f"<span style='font-size:.78rem;font-weight:700;padding:2px 9px;border-radius:999px;"
              f"background:{ACENTO};color:#fff;white-space:nowrap'>✓ Viendo</span>" if elegido else "")
    return (
        f"<div style='display:flex;justify-content:space-between;align-items:flex-start;gap:8px'>"
        f"<div style='line-height:1.15'><b style='font-size:1.3rem'>{html.escape(p['hora'])} h</b><br>"
        f"<small style='font-size:.72rem;font-weight:700;color:{SEC};text-transform:uppercase;"
        f"letter-spacing:.05em'>Hora de Chile</small></div>{estado}</div>"
        f"<div style='display:flex;flex-direction:column;gap:5px;margin:8px 0'>{equipo(p['local'], 'Local')}"
        f"{equipo(p['visita'], 'Visita')}</div>"
        f"<div style='display:grid;grid-template-columns:auto minmax(0,1fr);gap:3px 10px;font-size:.82rem;"
        f"border-top:1px solid {LINEA};padding-top:8px'><span style='color:{SEC}'>Estadio</span>"
        f"<span style='font-weight:600'>{html.escape(p['estadio'])}</span><span style='color:{SEC}'>Árbitro</span>"
        f"<span style='font-weight:600'>{arb}</span></div>"
        f"<div style='display:flex;justify-content:space-between;align-items:baseline;gap:4px 10px;flex-wrap:wrap;"
        f"margin-top:8px;padding:7px 10px;border-radius:8px;background:#f5f7fa;font-size:.82rem'>"
        f"<span style='color:{SEC}'>Modelo · más de 2,5 goles</span><b style='font-size:1.05rem'>"
        f"{html.escape(p['mas_2_5'])}</b></div>")


def vista_fecha(jornada: pd.DataFrame, pron: pd.DataFrame, zona: str) -> str:
    """Tarjetas de los partidos de la jornada, agrupadas por día en hora de Chile, en una grilla de 4
    columnas. Cada una tiene un botón que elige el partido. Devuelve la clave del partido elegido."""
    grupos = ps.vista_jornada(jornada, pron, zona)
    claves = [p["clave"] for g in grupos for p in g["partidos"]]
    elegido = ps.partido_elegido(claves, st.session_state.get(CLAVE_ELEGIDO))
    st.session_state[CLAVE_ELEGIDO] = elegido
    st.markdown(CSS_FECHA, unsafe_allow_html=True)
    st.subheader(ps.titulo_vista(jornada), anchor="partidos-de-la-fecha")
    st.caption(ps.subtitulo_vista(grupos))
    i = 0
    for g in grupos:
        dia, _, n = g["titulo"].partition(" · ")
        st.markdown(f"<b>{html.escape(dia)}</b> <span style='color:{SEC}'>· {html.escape(n)}</span>",
                    unsafe_allow_html=True)
        for desde in range(0, len(g["partidos"]), 4):
            cols = st.columns(4)
            for col, p in zip(cols, g["partidos"][desde:desde + 4]):
                sel = p["clave"] == elegido
                with col.container(border=True, key="previa_tarjeta_elegida" if sel else f"previa_tarjeta_{i}"):
                    st.markdown(_tarjeta_fecha_html(p, sel), unsafe_allow_html=True)
                    st.button("✓ Viendo" if sel else "Ver previa", key=f"previa_ver_{i}", width="stretch",
                              type="primary" if sel else "secondary", on_click=_elegir, args=(p["clave"],),
                              help=f"Ver la previa de {p['local']} – {p['visita']} más abajo")
                i += 1
    return elegido


# ---------- secciones ----------
def tarjeta_partido(e: dict) -> None:
    with st.container(border=True):
        c1, c2, c3 = st.columns([5, 1, 5], vertical_alignment="center")
        c1.markdown(_equipo_html(e["local"], "Local"), unsafe_allow_html=True)
        c2.markdown(f"<div style='text-align:center;color:{SEC};font-weight:700'>vs</div>", unsafe_allow_html=True)
        c3.markdown(_equipo_html(e["visita"], "Visita", derecha=True), unsafe_allow_html=True)
        arb = html.escape(e["arbitro"])
        if e["arbitro"] == ps.POR_CONFIRMAR:
            arb = (f"<span style='padding:0 8px;border:1px dashed #a86a12;border-radius:999px;background:#fdf2df;"
                   f"color:#7a4a00'>◷ {arb}</span>")
        datos_partido = [("Fecha", html.escape(e["fecha"])), ("Hora de Chile", html.escape(e["hora"])),
                         ("Estadio", html.escape(e["estadio"])), ("Jornada", html.escape(e["jornada"])),
                         ("Árbitro", arb)]
        st.markdown(f"<div style='display:flex;flex-wrap:wrap;gap:6px 22px;border-top:1px solid {LINEA};"
                    f"padding-top:12px;font-size:.92rem'>"
                    + "".join(f"<span><span style='color:{SEC}'>{k}</span> <b>{v}</b></span>"
                              for k, v in datos_partido) + "</div>", unsafe_allow_html=True)


def indice() -> None:
    lineas = ["**Preguntas del informe**", "", "- [En 30 segundos](#en-30-segundos)"]
    lineas += [f"{i}. [{corto}](#{ancla})" for i, (ancla, _, corto) in enumerate(ps.PREGUNTAS, start=1)]
    st.sidebar.divider()
    st.sidebar.markdown("\n".join(lineas))


def resumen(inf: dict, validacion: pd.DataFrame) -> None:
    preguntas = {a: q for a, q, _ in ps.PREGUNTAS}
    with st.container(border=True):
        st.subheader("En 30 segundos", anchor="en-30-segundos")
        st.caption("Cada respuesta lleva a su sección, donde el gráfico muestra de dónde sale.")
        cols = st.columns(2)
        for i, r in enumerate(inf["resumen"]):
            cols[i % 2].markdown(
                f"<div style='padding:8px 0;border-bottom:1px solid {LINEA}'><a href='#{r['id']}' "
                f"style='font-weight:700;text-decoration:none'>{html.escape(preguntas[r['id']])}</a> "
                f"{_insignia(r['insignia'])}<br>{html.escape(r['texto'])}</div>", unsafe_allow_html=True)
        if inf["con_pronostico"]:
            periodo = validacion["periodo"].dropna().iloc[0] if len(validacion) and "periodo" in validacion \
                and validacion["periodo"].notna().any() else "—"
            st.markdown(
                f"{_insignia(ps.CONFIABLE)} en pruebas con partidos pasados ({html.escape(str(periodo))}), el modelo predijo "
                "este mercado algo mejor que el promedio de la liga. No significa que vaya a acertar ni es una "
                f"recomendación de apuesta.<br>{_insignia(ps.ORIENTATIVO)} el modelo no superó a las "
                "referencias: úsalo como contexto, no como señal por sí solo.<br>"
                f"{_insignia(ps.DATOS_REALES)} frecuencias reales de partidos jugados; no dependen del modelo.",
                unsafe_allow_html=True)


def _seccion(n: int):
    ancla, pregunta, _ = ps.PREGUNTAS[n - 1]
    caja = st.container(border=True)
    caja.subheader(f"{n}. {pregunta}", anchor=ancla)
    return caja


def q_goles(inf, m, L, V, tt, insignias):
    with _seccion(1):
        _conclusion(insignias["q-goles"], inf["conclusiones"]["q-goles"])
        if inf["con_pronostico"]:
            lam = ma.resumen_lambdas(inf["pronostico"])["goles"]
            st.caption(f"Goles esperados por el modelo: {L} {_num(lam['local'])} + {V} {_num(lam['visita'])} = "
                       f"{_num(lam['local'] + lam['visita'])} en el partido.")
        h2h = inf["cara_a_cara"]
        slugs = ["goles_mas_1.5", "goles_mas_2.5", "goles_mas_3.5"]
        extra = None
        if h2h["resumen"]["n"]:
            extra = (f"Cara a cara desde {ps.DESDE_CARA_A_CARA} ({h2h['resumen']['n']})",
                     [ps.pct_cara_a_cara(h2h["partidos"], x) for x in (1.5, 2.5, 3.5)], "h2h")
        _barras(m, slugs, ["Más de 1,5", "Más de 2,5", "Más de 3,5"], L, V, tt, inf["con_pronostico"], extra)
        with st.expander(VER_TABLA):
            g = inf["goles"]
            st.dataframe(pd.DataFrame({"Equipo": g["fila"], "PJ": g["pj"],
                                       "Goles a favor / partido": [_num(v) for v in g["gf_pp"]],
                                       "Goles en contra / partido": [_num(v) for v in g["gc_pp"]]}),
                         hide_index=True, width="stretch")
            st.dataframe(_tabla_mercados(m, slugs, L, V, tt), hide_index=True, width="stretch")
        _como_leer("En cada línea, la barra azul es la probabilidad del modelo para este partido; las otras son "
                   f"el % de partidos {tt} de cada equipo que pasaron esa línea (goles totales del partido). La "
                   "rayada es el cara a cara y la línea punteada, el % de la liga. «Menos de» es siempre "
                   "1 − la probabilidad del modelo.")


def q_ambos(inf, m, L, V, tt, insignias):
    with _seccion(2):
        _conclusion(insignias["q-ambos"], inf["conclusiones"]["q-ambos"])
        h2h = inf["cara_a_cara"]
        slugs = ["ambos_marcan", "goles_local_mas_0.5", "goles_visita_mas_0.5", "goles_local_mas_1.5",
                 "goles_visita_mas_1.5"]
        etiquetas = ["Ambos marcan", f"{L} marca", f"{V} marca", f"{L}: más de 1,5", f"{V}: más de 1,5"]
        extra = None
        if h2h["resumen"]["n"]:
            extra = (f"Cara a cara desde {ps.DESDE_CARA_A_CARA} ({h2h['resumen']['n']})",
                     [h2h["resumen"]["pct_ambos_marcan"], None, None, None, None], "h2h")
        _barras(m, slugs, etiquetas, L, V, tt, inf["con_pronostico"], extra)
        st.markdown(f"**Valla invicta en {tt}** (no recibe goles)")
        vi = inf["valla_invicta"]
        st.plotly_chart(gr.previa_barras([L, V], [(f"Valla invicta {tt}", [vi["local"], vi["visita"]], "local")],
                                         [vi["liga"], vi["liga"]], f"Liga {tt} (por equipo)"),
                        width="stretch", key="previa_valla")
        with st.expander(VER_TABLA):
            st.dataframe(_tabla_mercados(m, slugs, L, V, tt), hide_index=True, width="stretch")
            st.dataframe(pd.DataFrame({"Equipo": [L, V, f"Liga {tt}"],
                                       "Valla invicta": [ps.pct(vi["local"]), ps.pct(vi["visita"]),
                                                         ps.pct(vi["liga"])]}), hide_index=True, width="stretch")
        _como_leer("«Ambos marcan» pasa cuando los dos equipos anotan al menos un gol. La valla invicta es el % de "
                   "partidos en que el equipo no recibió goles. El cara a cara es una muestra corta: pesa menos "
                   "que la temporada actual.")


def q_minutos(inf, L, V, tt):
    with _seccion(3):
        caja = st.empty()
        opciones = {f"Goles de {L} y lo que recibe {V}": ("local", L, V),
                    f"Goles de {V} y lo que recibe {L}": ("visita", V, L)}
        elegido = st.segmented_control("Qué goles comparar", list(opciones), default=list(opciones)[0],
                                       key="previa_minutos")
        clave, att, dfn = opciones[elegido or list(opciones)[0]]
        mm = inf["minutos"][clave]
        _conclusion(ps.DATOS_REALES, ps.conclusion_minutos(mm, att, dfn, tt), caja)
        st.plotly_chart(gr.previa_minutos(est.TRAMOS, list(mm["pct_favor"]), list(mm["pct_contra"]),
                                          list(mm["pct_liga"]), f"{att}: % de sus goles a favor",
                                          f"{dfn}: % de sus goles en contra"), width="stretch",
                        key="previa_minutos_chart")
        with st.expander(VER_TABLA):
            st.dataframe(pd.DataFrame({
                "Tramo": [f"{t}'" for t in est.TRAMOS],
                f"{att} a favor": [f"{g} ({ps.pct(p)})" for g, p in zip(mm["goles_favor"], mm["pct_favor"])],
                f"{dfn} en contra": [f"{g} ({ps.pct(p)})" for g, p in zip(mm["goles_contra"], mm["pct_contra"])],
                f"Liga {tt}": [f"{g} ({ps.pct(p)})" for g, p in zip(mm["goles_liga"], mm["pct_liga"])]}),
                hide_index=True, width="stretch")
        _como_leer("Cada par de barras compara, para un tramo, el % de los goles que marca un equipo con el % de "
                   "los goles que recibe su rival en ese mismo tramo. La línea punteada es el % de todos los goles "
                   "de la liga en ese tramo. Los tramos salen de los eventos del partido (gol, penal y gol en "
                   "contra, asignado al equipo que suma). No es un pronóstico del modelo.")


def q_corners(inf, m, L, V, tt, insignias):
    with _seccion(4):
        _conclusion(insignias["q-corners"], inf["conclusiones"]["q-corners"])
        slugs = ["corners_local_mas_3.5", "corners_local_mas_4.5", "corners_local_mas_5.5",
                 "corners_visita_mas_3.5", "corners_visita_mas_4.5", "corners_visita_mas_5.5",
                 "corners_mas_8.5", "corners_mas_9.5", "corners_mas_10.5"]
        etiquetas = [f"{L} >3,5", f"{L} >4,5", f"{L} >5,5", f"{V} >3,5", f"{V} >4,5", f"{V} >5,5",
                     "Partido >8,5", "Partido >9,5", "Partido >10,5"]
        _barras(m, slugs, etiquetas, L, V, tt, inf["con_pronostico"])
        with st.expander(VER_TABLA):
            ct = inf["corners_tarjetas"]
            st.dataframe(pd.DataFrame({"Equipo": ct["fila"], "PJ": ct["pj"],
                                       "Córners a favor / partido": [_num(v) for v in ct["corners_favor_pp"]],
                                       "Córners en contra / partido": [_num(v) for v in ct["corners_contra_pp"]]}),
                         hide_index=True, width="stretch")
            st.dataframe(_tabla_mercados(m, slugs, L, V, tt), hide_index=True, width="stretch")
        _como_leer("Arriba, los córners propios de cada equipo (lo que saca él); abajo, los córners totales del "
                   "partido. La línea punteada es la liga: % por equipo en los mercados propios y % de partidos "
                   "en los del partido. «Mejor que el promedio» = en pruebas con partidos pasados el modelo predijo mejor que las dos "
                   "referencias en ese mercado.")


def q_tarjetas(inf, m, L, V, tt, insignias):
    with _seccion(5):
        _conclusion(insignias["q-tarjetas"], inf["conclusiones"]["q-tarjetas"])
        slugs = ["tarjetas_mas_3.5", "tarjetas_mas_4.5", "tarjetas_mas_5.5", "tarjetas_local_mas_1.5",
                 "tarjetas_local_mas_2.5", "tarjetas_visita_mas_1.5", "tarjetas_visita_mas_2.5"]
        etiquetas = ["Partido >3,5", "Partido >4,5", "Partido >5,5", f"{L} >1,5", f"{L} >2,5", f"{V} >1,5",
                     f"{V} >2,5"]
        _barras(m, slugs, etiquetas, L, V, tt, inf["con_pronostico"])
        st.markdown("**¿Quién arbitra?**")
        arbitro(inf, tt)
        with st.expander(VER_TABLA):
            ct = inf["corners_tarjetas"]
            st.dataframe(pd.DataFrame({"Equipo": ct["fila"], "PJ": ct["pj"],
                                       "Tarjetas propias / partido": [_num(v) for v in ct["tarjetas_pp"]],
                                       "Tarjetas del rival / partido": [_num(v) for v in ct["tarjetas_rival_pp"]],
                                       "Faltas cometidas / partido": [_num(v) for v in ct["faltas_pp"]],
                                       "Faltas recibidas / partido": [_num(v) for v in ct["faltas_recibidas_pp"]]}),
                         hide_index=True, width="stretch")
            st.dataframe(_tabla_mercados(m, slugs, L, V, tt), hide_index=True, width="stretch")
        _como_leer("Tarjetas = amarilla + segunda amarilla + roja. Las barras siguen la misma lógica que en goles. "
                   "El árbitro mueve mucho este mercado: conviene revisar la sección cuando se confirme.")


def arbitro(inf, tt):
    ref = inf["referencia_tarjetas"]
    arb = inf["arbitro"]
    c1, c2 = st.columns(2)
    with c1:
        if arb is None:
            st.markdown(
                "<div style='border:1px dashed #a86a12;background:#fdf2df;border-radius:10px;padding:12px 14px'>"
                "<b style='color:#7a4a00'>◷ Árbitro por confirmar</b><br>Todavía no hay árbitro asignado para "
                "este partido. Cuando se confirme, aquí aparecerán sus tarjetas por partido, el % de sus partidos "
                f"sobre 4,5 y cuántos dirigió (con menos de {ps.MUESTRA_MINIMA_ARBITRO} se marca «muestra baja»)."
                "</div>", unsafe_allow_html=True)
        else:
            filas = []
            for periodo, clave in ((f"Temporada {tt}", "temporada"), (f"Desde {ref['desde']}", "todas")):
                a = arb[clave]
                filas.append({"Periodo": periodo, "Partidos": a["partidos"],
                              "Tarjetas por partido": _num(a["tarjetas_pp"]),
                              "% sobre 4,5": ps.pct(a["pct_mas_4_5"]),
                              "Muestra": "muestra baja" if a["muestra_baja"] else "suficiente"})
            st.markdown(f"**Árbitro: {arb['nombre']}**")
            st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")
    with c2:
        t, todas = ref["temporada"], ref["todas"]
        st.markdown(
            f"**Referencia de la liga**<br>{tt}: <b>{_num(t['tarjetas_pp'])}</b> tarjetas por partido y "
            f"<b>{ps.pct(t['pct_mas_4_5'])}</b> sobre 4,5 ({t['partidos']} partidos).<br>Desde {ref['desde']}: "
            f"{_num(todas['tarjetas_pp'])} tarjetas por partido y {ps.pct(todas['pct_mas_4_5'])} sobre 4,5 "
            f"({todas['partidos']} partidos).", unsafe_allow_html=True)


def _tabla_forma(f: pd.DataFrame, tt) -> pd.DataFrame:
    return pd.DataFrame({
        "Fecha": [x.strftime("%d-%m-%Y") for x in f["fecha"]],
        "Escudo": [escudos.data_uri(r) for r in f["rival"]],
        "Rival": f["rival"], "Cancha": f["condicion"], "Marcador": f["marcador"], "Res.": f["resultado"],
        "Goles": f["goles_total"], "+2,5": ["✓" if b else "✗" for b in f["mas_2_5"]],
        "Ambos": ["✓" if b else "✗" for b in f["ambos_marcan"]],
        "Córners": ["—" if v != v else str(int(v)) for v in f["corners_total"]],
        "Tarjetas": ["—" if v != v else str(int(v)) for v in f["tarjetas_total"]]})


def q_forma(inf, L, V, tt):
    with _seccion(6):
        _conclusion(ps.DATOS_REALES, inf["conclusiones"]["q-forma"])
        opciones = ["Últimos 5", f"{L} de local · {V} de visita"]
        elegido = st.segmented_control("Qué partidos mostrar", opciones, default=opciones[0], key="previa_forma")
        cond = elegido == opciones[1]
        f = inf["forma"]
        for equipo, tabla, nombre in ((L, f["local_cond"] if cond else f["local"], "de local" if cond else ""),
                                      (V, f["visita_cond"] if cond else f["visita"], "de visita" if cond else "")):
            st.markdown(f"**{equipo}** · últimos {len(tabla)} {nombre}".rstrip())
            if len(tabla) == 0:
                st.caption(f"{equipo} no tiene partidos en {tt}.")
                continue
            st.dataframe(_tabla_forma(tabla, tt), hide_index=True, width="stretch",
                         column_config={"Escudo": st.column_config.ImageColumn("", width="small")})
            st.caption(eqs.frase_forma(tabla))
        _como_leer("Marcador con los goles del equipo primero. Res.: G ganó, E empató, P perdió. Cancha: L local, "
                   "V visita. Córners y tarjetas son del partido completo. La forma en la misma condición (local o "
                   "visita) suele pesar más que la forma general.")


def q_cara_a_cara(inf, L, V):
    with _seccion(7):
        _conclusion(ps.DATOS_REALES, inf["conclusiones"]["q-h2h"])
        h = inf["cara_a_cara"]["partidos"]
        if len(h) == 0:
            st.caption(f"{L} y {V} no se enfrentaron en la base desde {ps.DESDE_CARA_A_CARA}.")
            return
        st.plotly_chart(gr.previa_cara_a_cara(h), width="stretch", key="previa_h2h")
        with st.expander(VER_TABLA):
            st.dataframe(pd.DataFrame({"Fecha": [x.strftime("%d-%m-%Y") for x in h["fecha"]],
                                       "Local": h["local"], "Marcador": h["marcador"], "Visita": h["visita"],
                                       "Goles": h["goles_total"],
                                       "Ganó": [g if g else "Empate" for g in h["ganador"]]}),
                         hide_index=True, width="stretch")
        _como_leer("Cada fila es un partido entre los dos equipos, del más reciente al más antiguo; el primer equipo "
                   "es el que jugó de local. Las victorias se cuentan sin importar la cancha. Es una muestra corta "
                   "y con planteles distintos: úsala como contexto.")


def q_mercados(inf, m, L, V, tt, cuotas_partido=None):
    with _seccion(8):
        n_ok = int(m["confiable"].sum())
        insignia = f"● {len(m)} mercados · {n_ok} mejores que el promedio" if inf["con_pronostico"] else ps.DATOS_REALES
        _conclusion(insignia, inf["conclusiones"]["q-mercados"])
        if not inf["con_pronostico"]:
            return
        c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
        with c1:
            fam = st.segmented_control("Familia de mercados", list(FAMILIAS), default="Todos", key="previa_familia")
        solo = c2.toggle(f"Solo los {n_ok} mejores que el promedio", key="previa_solo_confiables")
        sel = m
        obj = FAMILIAS.get(fam or "Todos")
        if obj == "ambos_marcan":
            sel = sel[sel["mercado"] == "ambos_marcan"]
        elif obj is not None:
            sel = sel[(sel["objetivo"] == obj) & (sel["mercado"] != "ambos_marcan")]
        if solo:
            sel = sel[sel["confiable"]]
        if len(sel) == 0:
            st.info("No hay mercados mejores que el promedio en esta familia.")
        else:
            st.dataframe(_tabla_mercados(m, list(sel["mercado"]), L, V, tt), hide_index=True, width="stretch",
                         height=35 * (len(sel) + 1) + 3)
        p = inf["pronostico"]
        version = p["version_modelo"].iloc[0] if "version_modelo" in p and len(p) else "—"
        generado = ma.hora_chile(p["generado"].max()) if "generado" in p and len(p) else "—"
        if _hay_cuotas(m):
            st.caption(ma.texto_cuotas(cuotas_partido))
        _como_leer(f"Modelo {version}, pronóstico generado el {generado} (hora de Chile). La probabilidad es la "
                   "de «más de» (o «sí» en ambos marcan); «menos / no» es 1 − esa probabilidad. Las columnas de "
                   f"cada equipo son el % de sus partidos {tt} que pasaron la línea: del partido completo en los "
                   "mercados del partido y lo propio del equipo en los mercados por equipo."
                   + ("\n\n" + CUOTAS if _hay_cuotas(m) else ""))


# ---------- página ----------
def main():
    izq, der = st.columns([3, 2])
    with izq:
        st.title("Previa del partido")
        st.caption(f"{datos.nombre_liga()} · un informe guiado por las preguntas que te haces antes de apostar")
        st.caption(jr.TEXTO_CORTO)
    cal, partidos, equipos, eventos, pron, validacion, cuotas = cargar()
    por_jugar = ps.proxima_jornada(cal, _hoy())
    if len(por_jugar) == 0:
        st.info(f"{ps.SIN_PARTIDOS}. Aparecerán cuando el calendario tenga partidos sin jugar desde hoy.")
        st.stop()
    zona = ps.zona_liga(datos.liga_actual())
    elegido = vista_fecha(por_jugar, pron, zona)
    fila = por_jugar[por_jugar["etiqueta"] == elegido].iloc[0]
    L, V = fila["local"], fila["visita"]
    temp = int(fila["temporada"])
    tt = datos.etiqueta_temporada(temp)
    inf = ps.informe(fila, partidos, equipos, eventos, pron, validacion, datos.etiqueta_temporada, zona)

    with der:
        hasta = partidos["fecha"].max() if len(partidos) else pd.NaT
        meta = (f"<b>Datos hasta el {hasta:%d-%m-%Y}</b>" if pd.notna(hasta) else "<b>Sin partidos jugados</b>")
        meta += f" · {inf['partidos_liga']} partidos de {tt}"
        if inf["con_pronostico"]:
            meta += f"<br>Pronóstico del modelo del {ma.hora_chile(inf['pronostico']['generado'].max())}"
        st.markdown(f"<p style='text-align:right;color:{SEC};margin-top:2.2rem'>{meta}</p>", unsafe_allow_html=True)

    indice()
    tarjeta_partido(inf["encabezado"])
    if not inf["con_pronostico"]:
        st.info(ps.AVISO_SIN_PRONOSTICO)
    elif len(validacion) == 0:
        st.warning("La validación del modelo aún no está cargada: ningún mercado se marca como «mejor que el promedio».")
    for aviso in ps.avisos_pocos_datos(partidos, temp, [L, V], datos.etiqueta_temporada):
        st.warning(aviso)

    cuotas_partido = ma.cuotas_del_partido(cuotas, fila["fecha"], L, V) if inf["con_pronostico"] else pd.DataFrame()
    m = ma.mercados_con_cuotas(inf["mercados"], cuotas_partido).set_index("mercado", drop=False)
    insignias = {r["id"]: r["insignia"] for r in inf["resumen"]}
    resumen(inf, validacion)
    q_goles(inf, m, L, V, tt, insignias)
    q_ambos(inf, m, L, V, tt, insignias)
    q_minutos(inf, L, V, tt)
    q_corners(inf, m, L, V, tt, insignias)
    q_tarjetas(inf, m, L, V, tt, insignias)
    q_forma(inf, L, V, tt)
    q_cara_a_cara(inf, L, V)
    q_mercados(inf, m, L, V, tt, cuotas_partido)

    st.markdown(datos.fuente(FUENTE))
    st.caption(f"Porcentajes sobre los partidos jugados de {tt}, sin partidos adjudicados (ADJ). Tarjetas = "
               "amarilla + segunda amarilla + roja. «Mejor que el promedio»: mercado que superó a las dos referencias en pruebas con partidos "
               "pasados; «Orientativo»: el resto. Cara a cara desde "
               f"{ps.DESDE_CARA_A_CARA}. Árbitro con menos de {ps.MUESTRA_MINIMA_ARBITRO} partidos = muestra baja.")
    jr.aviso()


main()
