"""Página Equipos (E10, S20-S21): tablero comparativo de córners, tarjetas, tiros y faltas.

Sigue el boceto ``design/equipos/03-tablero-comparativo.html`` con componentes de Streamlit y Plotly.
La carga ``app/app.py`` con ``st.navigation``.
"""
import html
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datos  # noqa: E402
import equipos_stats as eqs  # noqa: E402
import escudos  # noqa: E402
import estadisticas as est  # noqa: E402
import graficos as gr  # noqa: E402
import posiciones as pos  # noqa: E402

LINEAS_CORNERS = {"8,5": 8.5, "9,5": 9.5, "10,5": 10.5}
LINEAS_TARJETAS = {"3,5": 3.5, "4,5": 4.5, "5,5": 5.5}
CONDICIONES = {"Todos": None, "Local": "local", "Visita": "visita"}
ALCANCE_TABLERO = ("Todos", f"{pos.TOP_POR_DEFECTO} primeros")
AVISO_JORNADAS = "Jornadas disponibles desde 2024"
PROMEDIO = "Promedio de los {n} equipos"
# PNG transparente de 1x1: ImageColumn muestra "None" si la celda no trae imagen.
MARCA_RESALTADO = "◆"
AZUL_CLARO, AZUL_FUERTE = (243, 247, 252), (116, 163, 214)  # escala de un solo tono, base #1d5fa8
FUENTE = ("**Fuente:** base Supabase del proyecto (páginas de partido de FBref, cargadas con "
          "`extraer_eventos_fbref.py`; marcadores de football-data).")
DEFINICIONES = ("**Definiciones:** tarjetas = amarilla + segunda amarilla + roja. Los partidos adjudicados en "
                "mesa (ADJ) se excluyen. «Propio» = lo que hace el equipo; «rival» o «en contra» = lo que "
                "recibe. Goles por tiro al arco = goles ÷ tiros al arco del equipo. Histórico = temporadas "
                "anteriores a la elegida con datos (desde 2024), solo como referencia. Árbitros con menos "
                f"de {eqs.MUESTRA_MINIMA_ARBITRO} partidos = muestra baja. La condición Local/Visita no "
                "aplica a los árbitros ni a los minutos.")


# ---------- utilidades ----------
def segmentado(etiqueta, opciones, defecto, key):
    """Control segmentado que nunca queda vacío."""
    v = st.segmented_control(etiqueta, list(opciones), default=defecto, key=key)
    return v if v is not None else defecto


def uris(equipos) -> dict:
    return {e: escudos.data_uri(e) for e in set(equipos)}


def signo(v, d):
    return f"{'+' if round(v, d) > 0 else ('-' if round(v, d) < 0 else '')}{est.fmt_num(abs(v), d)}"


def rango_hist(hist: pd.DataFrame) -> str:
    a, b = int(hist["temporada"].min()), int(hist["temporada"].max())
    a, b = datos.etiqueta_temporada(a), datos.etiqueta_temporada(b)
    return f"{a}" if a == b else f"{a}–{b}"


# ---------- carga y filtros ----------
def cargar_filas() -> pd.DataFrame:
    try:
        with st.spinner("Cargando datos de Supabase…"):
            return datos.cargar_equipos()
    except Exception as e:  # noqa: BLE001 - se muestra explicado, sin traceback
        st.error(f"No se pudieron leer los datos de Supabase: {e}")
        st.info("Revisa que SUPABASE_URL y SUPABASE_KEY (la clave publishable) estén en "
                "`.streamlit/secrets.toml` o en las variables de entorno, y que la base responda.")
        st.stop()


def filtros(filas: pd.DataFrame):
    temporadas = sorted(int(t) for t in filas["temporada"].unique())
    c1, c2, c3, c4 = st.columns([1, 1.6, 1.8, 2])
    temp = c1.selectbox("Temporada", temporadas, index=datos.indice_temporada(temporadas), format_func=datos.etiqueta_temporada, key="eq_temporada")
    de_temp = filas[filas["temporada"] == temp]
    jornadas = sorted(int(j) for j in de_temp["jornada"].dropna().unique())
    with c2:
        st.markdown("**Jornadas**")
        a, b = st.columns(2)
        if jornadas:
            desde = a.number_input("Desde", min_value=jornadas[0], max_value=jornadas[-1],
                                   value=jornadas[0], step=1, key=f"eq_desde_{temp}")
            hasta = b.number_input("Hasta", min_value=jornadas[0], max_value=jornadas[-1],
                                   value=jornadas[-1], step=1, key=f"eq_hasta_{temp}")
        else:
            a.number_input("Desde", value=0, disabled=True, key=f"eq_desde_{temp}")
            b.number_input("Hasta", value=0, disabled=True, key=f"eq_hasta_{temp}")
            st.info(AVISO_JORNADAS)
    if jornadas:  # rango completo = sin filtro (conserva partidos sin jornada)
        desde = None if desde == jornadas[0] else int(desde)
        hasta = None if hasta == jornadas[-1] else int(hasta)
    else:
        desde = hasta = None
    eq = c3.selectbox("Equipo a resaltar", ["Ninguno"] + sorted(de_temp["equipo"].unique()),
                      key="eq_resaltado")
    with c4:
        cond = segmentado("Condición", CONDICIONES, "Todos", "eq_condicion")
    return temp, desde, hasta, (None if eq == "Ninguno" else eq), CONDICIONES[cond]


def encabezado(sel_todos: pd.DataFrame):
    izq, der = st.columns([3, 2])
    with izq:
        st.title("Equipos")
        st.caption(f"{datos.nombre_liga()} · córners, tarjetas, tiros y faltas")
    with der:
        u = eqs.partidos_unicos(sel_todos)
        fecha = u["fecha"].max() if len(u) else pd.NaT
        txt = fecha.strftime("%d-%m-%Y") if pd.notna(fecha) else "—"
        n = f"{len(u):,}".replace(",", ".")
        st.markdown(f"<p style='text-align:right;color:#556070;margin-top:2.2rem'>"
                    f"Datos hasta el {txt} · {n} partidos</p>", unsafe_allow_html=True)


# ---------- indicadores ----------
def indicadores(caja, sel, hist, temp, lc, lt, lc_txt, lt_txt):
    k = eqs.kpis_liga(sel, lc, lt)
    h = eqs.kpis_liga(hist, lc, lt) if len(hist) else None
    n = len(eqs.partidos_unicos(sel))
    defs = [
        ("Córners por partido", "corners_pp", 2, ""),
        (f"% sobre línea de córners ({lc_txt})", "pct_corners", 1, "%"),
        ("Tarjetas por partido", "tarjetas_pp", 2, ""),
        (f"% sobre línea de tarjetas ({lt_txt})", "pct_tarjetas", 1, "%"),
        ("Goles por tiro al arco", "goles_por_tiro_arco", 3, ""),
    ]
    with caja:
        cols = st.columns(5)
        for c, (etiqueta, clave, d, suf) in zip(cols, defs):
            v = k[clave]
            ref = h[clave] if h else None
            delta = None if v is None or ref is None else \
                f"{signo(v - ref, d)}{' pp' if suf else ''}"
            with c:
                st.metric(etiqueta, "—" if v is None else f"{est.fmt_num(v, d)}{suf}", delta=delta,
                          delta_color="off")
                st.caption(f"frente al histórico {rango_hist(hist)} ({est.fmt_num(ref, d)}{suf})"
                           if ref is not None else "sin histórico para comparar")
        st.caption(f"{datos.etiqueta_temporada(temp)} · n = {n} partidos")


# ---------- ficha de equipo (S23) ----------
def delta_ficha(k, d=2):
    """Texto «+x (+y %)» con signo ASCII (Streamlit no reconoce el menos tipográfico)."""
    txt = ("+" if round(k["dif"], d) > 0 else "") + est.fmt_num(k["dif"], d)
    if k["dif_pct"] is not None:
        txt += f" ({'+' if round(k['dif_pct'], 1) > 0 else ''}{est.fmt_num(k['dif_pct'], 1)} %)"
    return txt


def _linea_txt(v, suf="", d=1):
    return "—" if v is None or v != v else f"{est.fmt_num(v, d)}{suf}"


def ficha_equipo(sel, hist, resaltado, temp, lc_txt, lt_txt):
    if resaltado is None:
        st.caption("Elige un equipo en «Equipo a resaltar» para ver su ficha.")
        return
    mios = sel[sel["equipo"] == resaltado]
    if len(mios) == 0:
        st.caption(f"{resaltado} no tiene partidos en esta selección.")
        return
    c_img, c_tit = st.columns([1, 12], vertical_alignment="center")
    ruta = escudos.ruta(resaltado)
    if ruta is not None:
        c_img.image(str(ruta), width=72)
    with c_tit:
        st.subheader(f"Ficha de {resaltado}")
        pos = mios["posesion"].mean()
        st.caption(f"PJ {len(mios)} · Temporada {datos.etiqueta_temporada(temp)} · Posesión media "
                   f"{'—' if pos != pos else est.fmt_num(pos, 1) + ' %'}")
    etiquetas = {"corners_favor_pp": "Córners a favor / partido", "tarjetas_pp": "Tarjetas propias / partido",
                 "arco_favor_pp": "Tiros al arco / partido", "faltas_pp": "Faltas / partido"}
    kpis = eqs.ficha_kpis(sel, resaltado)
    for c, k in zip(st.columns(4), kpis):
        with c:
            st.metric(etiquetas[k["clave"]], est.fmt_num(k["valor"], 2), delta=delta_ficha(k),
                      delta_color="off")
            st.caption(f"Liga: {est.fmt_num(k['liga'], 2)} · N.º {k['puesto']} de {k['total']} "
                       "(de más a menos)")
    lineas = eqs.ficha_lineas(sel, resaltado, hist if len(hist) else None)
    valores = eqs.ficha_valores(sel, resaltado, hist if len(hist) else None)
    hay_hist = len(hist) > 0

    def tabla_lineas(sec):
        t = lineas[lineas["seccion"].str.startswith(sec)]
        return pd.DataFrame({
            "Línea": [f"{s.split(' · ')[1].capitalize()} >{l}" for s, l in zip(t["seccion"], t["linea_txt"])],
            resaltado + " %": [_linea_txt(v) for v in t["equipo_pct"]],
            "Liga %": [_linea_txt(v) for v in t["liga_pct"]],
            "Histórico %": [_linea_txt(v) for v in t["historico_pct"]]}), t

    def seccion_lineas(sec_base, titulo, subtitulo, frase, clave_chart):
        st.markdown(f"##### {titulo}")
        st.caption(subtitulo)
        tab, t = tabla_lineas(sec_base)
        etq = [f"{s.split(' · ')[1].capitalize()} >{l}" for s, l in zip(t["seccion"], t["linea_txt"])]
        st.plotly_chart(gr.ficha_barras(etq, list(t["equipo_pct"]), list(t["liga_pct"]),
                                        list(t["historico_pct"]), resaltado, " %", 1, 100),
                        width="stretch", key=clave_chart)
        st.caption(frase)
        with st.expander("Ver los datos como tabla"):
            st.dataframe(tab, hide_index=True, width="stretch")

    def seccion_valores(sec, titulo, subtitulo, frase, clave_chart, grupos):
        st.markdown(f"##### {titulo}")
        st.caption(subtitulo)
        t = valores[valores["seccion"] == sec]
        for i, claves in enumerate(grupos):
            g = t[t["clave"].isin(claves)]
            dec = 3 if claves == ["goles_por_tiro_arco"] else 2
            st.plotly_chart(gr.ficha_barras(list(g["etiqueta"]), list(g["equipo"]), list(g["liga"]),
                                            list(g["historico"]), resaltado, "", dec),
                            width="stretch", key=f"{clave_chart}_{i}")
        st.caption(frase)
        with st.expander("Ver los datos como tabla"):
            st.dataframe(pd.DataFrame({
                "Indicador": t["etiqueta"],
                resaltado: [est.fmt_num(v, 3 if k == "goles_por_tiro_arco" else 2)
                            for v, k in zip(t["equipo"], t["clave"])],
                "Liga": [est.fmt_num(v, 3 if k == "goles_por_tiro_arco" else 2)
                         for v, k in zip(t["liga"], t["clave"])],
                "Histórico": [est.fmt_num(v, 3 if k == "goles_por_tiro_arco" else 2)
                              for v, k in zip(t["historico"], t["clave"])]}),
                hide_index=True, width="stretch")

    def lv(sec, txt):
        r = lineas[(lineas["seccion"] == sec) & (lineas["linea_txt"] == txt)].iloc[0]
        return r["equipo_pct"], r["liga_pct"]

    def val(clave):
        r = valores[valores["clave"] == clave].iloc[0]
        return r["equipo"], r["liga"]

    ce, cl = lv("Córners · partido", lc_txt)
    te, tl = lv("Tarjetas · partido", lt_txt)
    af, al = val("arco_favor_pp")
    ac, _ = val("arco_contra_pp")
    ef, el = val("goles_por_tiro_arco")
    fc, fl = val("faltas_pp")
    fr, _ = val("faltas_recibidas_pp")
    sufijo_hist = " Las marcas grises son el histórico de la liga." if hay_hist else ""
    izq1, der1 = st.columns(2)
    with izq1:
        seccion_lineas("Córners", "Córners", "% de los partidos del equipo sobre cada línea",
                       f"En {_linea_txt(ce, ' %')} de sus partidos hay más de {lc_txt} córners "
                       f"(liga {_linea_txt(cl, ' %')}).{sufijo_hist}", "ficha_corners")
    with der1:
        seccion_lineas("Tarjetas", "Tarjetas", "% de los partidos del equipo sobre cada línea "
                       "(amarillas + rojas)",
                       f"En {_linea_txt(te, ' %')} de sus partidos hay más de {lt_txt} tarjetas "
                       f"(liga {_linea_txt(tl, ' %')}).{sufijo_hist}", "ficha_tarjetas")
    izq2, der2 = st.columns(2)
    with izq2:
        seccion_valores("Tiros y eficacia", "Tiros y eficacia", "Por partido, a favor y en contra del equipo",
                        f"Tira al arco {est.fmt_num(af, 2)} veces por partido (liga {est.fmt_num(al, 2)}) y "
                        f"recibe {est.fmt_num(ac, 2)}; convierte {est.fmt_num(ef, 3)} goles por tiro al arco "
                        f"(liga {est.fmt_num(el, 3)}).{sufijo_hist}", "ficha_tiros",
                        [["tiros_pp", "tiros_contra_pp", "arco_favor_pp", "arco_contra_pp"],
                         ["goles_por_tiro_arco"]])
    with der2:
        seccion_valores("Faltas", "Faltas", "Por partido: cometidas frente a recibidas",
                        f"Comete {est.fmt_num(fc, 2)} faltas por partido (liga {est.fmt_num(fl, 2)}) y "
                        f"recibe {est.fmt_num(fr, 2)}.{sufijo_hist}", "ficha_faltas",
                        [["faltas_pp", "faltas_recibidas_pp"]])
    izq3, der3 = st.columns(2)  # S26: fila 3, Goles | Forma reciente
    with izq3:
        seccion_goles(sel, hist, resaltado, sufijo_hist)
    with der3:
        seccion_forma(sel, resaltado)


# ---------- ficha: goles y forma reciente (S26) ----------
VENTANAS_FORMA = {"Últimos 5": 5, "Últimos 10": 10}


def _goles_txt(v, es_pct):
    return _linea_txt(v, " %", 1) if es_pct else _linea_txt(v, "", 2)


def _dif_txt(v, liga, es_pct):
    if v is None or liga is None or v != v or liga != liga:
        return "—"
    return signo(v - liga, 1 if es_pct else 2) + (" pp" if es_pct else "")


def seccion_goles(sel, hist, resaltado, sufijo_hist):
    st.markdown("##### Goles")
    st.caption("% de los partidos del equipo sobre cada línea y goles por partido (del marcador)")
    g = eqs.ficha_goles(sel, resaltado, hist if len(hist) else None)
    pct = g[g["seccion"] == "Goles %"]
    pp = g[g["seccion"] == "Goles por partido"]
    st.plotly_chart(gr.ficha_barras(list(pct["etiqueta"]), list(pct["equipo"]), list(pct["liga"]),
                                    list(pct["historico"]), resaltado, " %", 1, 100),
                    width="stretch", key="ficha_goles_pct")
    st.plotly_chart(gr.ficha_barras(list(pp["etiqueta"]), list(pp["equipo"]), list(pp["liga"]),
                                    list(pp["historico"]), resaltado, "", 2),
                    width="stretch", key="ficha_goles_pp")
    f = g.set_index("clave")
    s25, gf, gc = f.loc["partido_2,5"], f.loc["goles_favor_pp"], f.loc["goles_contra_pp"]
    st.caption(f"En {_linea_txt(s25['equipo'], ' %')} de sus partidos hay más de 2,5 goles "
               f"(liga {_linea_txt(s25['liga'], ' %')}); marca {est.fmt_num(gf['equipo'], 2)} goles por "
               f"partido (liga {est.fmt_num(gf['liga'], 2)}) y recibe {est.fmt_num(gc['equipo'], 2)} "
               f"(liga {est.fmt_num(gc['liga'], 2)}).{sufijo_hist}")
    es_pct = [s == "Goles %" for s in g["seccion"]]
    with st.expander("Ver los datos como tabla"):
        st.dataframe(pd.DataFrame({
            "Indicador": g["etiqueta"],
            resaltado: [_goles_txt(v, p) for v, p in zip(g["equipo"], es_pct)],
            "Liga": [_goles_txt(v, p) for v, p in zip(g["liga"], es_pct)],
            "Diferencia": [_dif_txt(v, l, p) for v, l, p in zip(g["equipo"], g["liga"], es_pct)],
            "Histórico": [_goles_txt(v, p) for v, p in zip(g["historico"], es_pct)]}),
            hide_index=True, width="stretch")


def _entero_o_vacio(v):
    return "" if v is None or v != v else str(int(v))


def seccion_forma(sel, resaltado):
    st.markdown("##### Forma reciente")
    ventana = segmentado("Partidos", VENTANAS_FORMA, "Últimos 5", "ficha_forma_ventana")
    f = eqs.forma_reciente(sel, resaltado, VENTANAS_FORMA[ventana])
    st.caption("Del más reciente al más antiguo, dentro de la selección")
    u = uris(f["rival"])
    tab = pd.DataFrame({
        "": [u[r] for r in f["rival"]],
        "Fecha": [d.strftime("%d-%m") if pd.notna(d) else "—" for d in f["fecha"]],
        "Rival": f["rival"],
        "L/V": f["condicion"],
        "Marcador": f["marcador"],
        "Resultado": f["resultado"],
        "Goles": f["goles_total"],
        "Más de 2,5": ["✓" if v else "✗" for v in f["mas_2_5"]],
        "Ambos marcan": ["✓" if v else "✗" for v in f["ambos_marcan"]],
        "Córners": [_entero_o_vacio(v) for v in f["corners_total"]],
        "Tarjetas": [_entero_o_vacio(v) for v in f["tarjetas_total"]],
    })
    if not any(u.values()):
        tab = tab.drop(columns=[""])
        config = {}
    else:
        config = {"": st.column_config.ImageColumn("", width="small")}
    st.dataframe(tab, hide_index=True, width="stretch", column_config=config)
    st.caption(eqs.frase_forma(f))


# ---------- tablero ----------
def columnas_tablero(lc_txt, lt_txt):
    """(clave, columna en pantalla, decimales, es %, ayuda)."""
    return [
        ("corners_favor_pp", "C. a favor", 2, False, "Córners a favor por partido"),
        ("corners_contra_pp", "C. en contra", 2, False, "Córners en contra por partido"),
        ("pct_corners_partido", f"C. % >{lc_txt}", 1, True,
         f"Córners: % de partidos con más de {lc_txt} córners en total"),
        ("pct_corners_propio", "C. % propio >4,5", 1, True,
         "Córners: % de partidos con más de 4,5 córners propios"),
        ("tarjetas_pp", "T. propias", 2, False, "Tarjetas propias por partido"),
        ("tarjetas_rival_pp", "T. rival", 2, False, "Tarjetas del rival por partido"),
        ("pct_tarjetas_partido", f"T. % >{lt_txt}", 1, True,
         f"Tarjetas: % de partidos con más de {lt_txt} tarjetas en total"),
        ("pct_tarjetas_propio", "T. % propio >1,5", 1, True,
         "Tarjetas: % de partidos con más de 1,5 tarjetas propias"),
        ("arco_favor_pp", "Arco a favor", 2, False, "Tiros al arco a favor por partido"),
        ("arco_contra_pp", "Arco en contra", 2, False, "Tiros al arco en contra por partido"),
        ("goles_por_tiro_arco", "Gol/arco", 3, False, "Goles por tiro al arco (goles ÷ tiros al arco)"),
        ("faltas_pp", "F. cometidas", 2, False, "Faltas cometidas por partido"),
        ("faltas_recibidas_pp", "F. recibidas", 2, False, "Faltas recibidas por partido"),
    ]


def _mezcla(t: float) -> str:
    c = [round(a + (b - a) * t) for a, b in zip(AZUL_CLARO, AZUL_FUERTE)]
    return f"rgb({c[0]},{c[1]},{c[2]})"


def _percentil(serie: pd.Series) -> pd.Series:
    """Posición 0-1 en la columna (empates promedian); 0,5 si hay un solo equipo."""
    n = serie.notna().sum()
    if n < 2:
        return serie.where(serie.isna(), 0.5)
    return (serie.rank(method="average") - 1) / (n - 1)


GRUPOS = [("Córners", 4), ("Tarjetas", 4), ("Tiros", 3), ("Faltas", 2)]
CSS_TABLERO = """
<style>
.eqt-wrap{overflow-x:auto;border:1px solid #dde2ea;border-radius:8px;background:#fff}
.eqt{border-collapse:separate;border-spacing:0;table-layout:fixed;width:100%;min-width:900px;
 font:13px/1.3 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:#1b2430;
 font-variant-numeric:tabular-nums}
.eqt th,.eqt td{padding:5px 4px;border-bottom:1px solid #dde2ea;text-align:right;background:#fff;
 white-space:nowrap;overflow:hidden}
.eqt thead th{font-size:12px;font-weight:600;vertical-align:bottom;white-space:normal;line-height:1.2}
.eqt thead tr.g th{text-align:center;font-weight:700;color:#1d5fa8;background:#e6eef8;
 border-bottom:2px solid #1d5fa8;border-left:2px solid #fff;padding:6px 2px}
.eqt thead tr.g th.blank{background:#fff;border-bottom-color:#dde2ea}
.eqt th.eq{width:150px;text-align:left;padding-left:10px;position:sticky;left:0;z-index:2;
 box-shadow:1px 0 0 #dde2ea}
.eqt th.pj,.eqt td.pj{width:36px;color:#556070}
.eqt tbody th.eq{font-weight:600;white-space:normal;line-height:1.15}
.eqt .team{display:flex;align-items:center;gap:7px}
.eqt .team img{width:20px;height:20px;object-fit:contain;flex:none}
.eqt .mk{display:inline-block;width:11px;text-align:left;font-size:10px;margin-right:1px}
.eqt td.g0,.eqt th.g0{border-left:2px solid #dde2ea}
.eqt tr.sel th.eq,.eqt tr.sel td.pj{background:#fff3c4}
.eqt tr.sel th,.eqt tr.sel td{font-weight:700;box-shadow:inset 0 2px 0 #1b2430,inset 0 -2px 0 #1b2430}
.eqt tr.prom th,.eqt tr.prom td{background:#f0f3f8;font-weight:700;border-top:2px solid #98a3b3;
 border-bottom:0}
.eqt-hint{display:none;margin:4px 0 0;font-size:12.5px;font-weight:600;color:#1b2430}
.eqt-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
@media (max-width:900px){.eqt-hint{display:block}}
</style>
"""


def opciones_orden(lc_txt, lt_txt):
    """(clave, columna en pantalla) por las que se puede ordenar el tablero."""
    return [("equipo", "Equipo"), ("pj", "PJ")] + [(c[0], c[1]) for c in columnas_tablero(lc_txt, lt_txt)]


def _celda(v, dec, es_pct, marca):
    if v is None or v != v:
        return "—"
    mk = f'<span class="mk" aria-hidden="true">{marca}</span>' if marca is not None else ""
    nota = ('<span class="eqt-sr">' + ("entre los 3 más altos: " if marca == "▲" else "entre los 3 más bajos: ")
            + "</span>") if marca else ""
    return f"{mk}{nota}{est.fmt_num(v, dec)}{'%' if es_pct else ''}"


def tablero_html(tab, prom, resaltado, lc_txt, lt_txt, clave_orden="corners_favor_pp",
                 ascendente=False, temp="") -> str:
    """Tablero como tabla HTML accesible: encabezados en dos niveles, escudo, calor por percentil,
    ▲/▼, equipo resaltado (negrita, ◆ y borde) y fila de promedio siempre al final."""
    cols = columnas_tablero(lc_txt, lt_txt)
    marcas = {c[0]: eqs.marcas_extremos(tab[c[0]]) for c in cols}
    percentil = {c[0]: _percentil(tab[c[0]].astype(float)) for c in cols}
    orden = eqs.ordenar_tablero(tab, clave_orden, ascendente)
    inicio = {0, 4, 8, 11}  # primera columna de cada grupo (borde izquierdo)
    h = [CSS_TABLERO, '<div class="eqt-wrap" tabindex="0" role="region" '
         'aria-label="Tablero comparativo por equipo; se desplaza horizontalmente en pantallas angostas">'
         '<table class="eqt">',
         f'<caption class="eqt-sr">Tablero por equipo, {html.escape(str(temp))}: córners, tarjetas, tiros '
         'y faltas por partido. Cada celda se pinta según su percentil en la columna.</caption>',
         '<thead><tr class="g"><th class="blank eq" scope="col"><span class="eqt-sr">Equipo</span></th>'
         '<th class="blank pj" scope="col"><span class="eqt-sr">Partidos</span></th>']
    for nombre, n in GRUPOS:
        h.append(f'<th scope="colgroup" colspan="{n}">{nombre}</th>')
    h.append('</tr><tr><th class="eq" scope="col" title="Equipo">Equipo</th>'
             '<th class="pj" scope="col" title="Partidos jugados en la selección">PJ</th>')
    for i, (_, nombre, _, _, ayuda) in enumerate(cols):
        g = ' class="g0"' if i in inicio else ""
        h.append(f'<th scope="col"{g} title="{html.escape(ayuda)}">{html.escape(nombre)}</th>')
    h.append("</tr></thead><tbody>")
    u = uris(tab["equipo"])
    for _, f in orden.iterrows():
        e = f["equipo"]
        sel = e == resaltado
        img = f'<img src="{u[e]}" alt="" width="20" height="20">' if u.get(e) else ""
        nombre = f"{MARCA_RESALTADO} {html.escape(e)}" if sel else html.escape(e)
        actual = ' aria-current="true"' if sel else ""
        h.append(f'<tr class="{"sel" if sel else ""}"{actual}>'
                 f'<th scope="row" class="eq"><span class="team">{img}{nombre}</span></th>'
                 f'<td class="pj">{int(f["pj"])}</td>')
        for i, (clave, _, dec, es_pct, _) in enumerate(cols):
            idx = tab.index[tab["equipo"] == e][0]
            p = percentil[clave].loc[idx]
            v = f[clave]
            bg = f' style="background:{_mezcla(p)}"' if p == p else ""
            g = " g0" if i in inicio else ""
            mk = marcas[clave].loc[idx] or None
            h.append(f'<td class="{g.strip()}"{bg}>{_celda(v, dec, es_pct, mk)}</td>')
        h.append("</tr>")
    h.append(f'<tr class="prom"><th scope="row" class="eq">{PROMEDIO.format(n=len(tab))}</th>'
             f'<td class="pj">{est.fmt_num(prom["pj"], 0 if float(prom["pj"]).is_integer() else 1)}</td>')
    for i, (clave, _, dec, es_pct, _) in enumerate(cols):
        h.append(f'<td class="{"g0" if i in inicio else ""}">{_celda(prom[clave], dec, es_pct, None)}</td>')
    h.append("</tr></tbody></table></div>")
    h.append('<p class="eqt-hint" aria-hidden="true">← Desliza la tabla hacia el costado →</p>')
    return "".join(h)


def tabla_datos(tab, prom, lc_txt, lt_txt) -> pd.DataFrame:
    """Tabla plana (sin estilos ni escudos) para copiar o exportar, con la fila de promedio al final."""
    cols = columnas_tablero(lc_txt, lt_txt)
    df = pd.DataFrame({"Equipo": list(tab["equipo"]) + [PROMEDIO.format(n=len(tab))],
                       "PJ": list(tab["pj"].astype(float)) + [float(prom["pj"])]})
    for clave, nombre, _, _, _ in cols:
        df[nombre] = list(tab[clave].astype(float)) + [float(prom[clave])]
    return df


def tablero_seccion(sel, temp, lc_txt, lt_txt, lc, lt, resaltado):
    tab = eqs.tablero(sel, lc, lt)
    prom = eqs.promedio_equipos(tab)
    opciones = opciones_orden(lc_txt, lt_txt)
    nombres = dict(opciones)
    c1, c2, _ = st.columns([2, 2, 3], vertical_alignment="bottom")
    clave = c1.selectbox("Ordenar por", [k for k, _ in opciones], index=2,
                         format_func=lambda k: nombres[k], key="eq_orden")
    with c2:
        sentido = segmentado("Sentido", ["Mayor a menor", "Menor a mayor"], "Mayor a menor", "eq_sentido")
    st.html(tablero_html(tab, prom, resaltado, lc_txt, lt_txt, clave, sentido == "Menor a mayor", temp))
    barra = (f"background:linear-gradient(90deg,{_mezcla(0)},{_mezcla(1)});display:inline-block;"
             "width:130px;height:12px;border-radius:3px;border:1px solid #dde2ea;vertical-align:middle")
    st.markdown(f"<p style='font-size:13px;color:#1b2430'>Percentil en la columna: bajo "
                f"<span style='{barra}'></span> alto · Ordena con «Ordenar por» · «/pp» = por partido · "
                f"% sobre la línea = partidos de {datos.etiqueta_temporada(temp)} que la superan · el nombre completo de cada "
                f"columna aparece al pasar el cursor por el encabezado</p>", unsafe_allow_html=True)
    with st.expander("Ver tabla de datos"):
        st.dataframe(tabla_datos(tab, prom, lc_txt, lt_txt), hide_index=True, width="stretch")


# ---------- árbitros y minutos ----------
def tabla_en_expander(df, titulo="Ver tabla de datos"):
    with st.expander(titulo):
        st.dataframe(df, hide_index=True, width="stretch")


def seccion_arbitros(sel_todos, hist, temp, lt, lt_txt, clave="arbitros"):
    st.subheader("Árbitros")
    arb = eqs.arbitros(sel_todos, lt)
    if len(arb) == 0:
        st.info("Esta selección no tiene árbitros registrados.")
        return
    ref = eqs.kpis_liga(hist, 9.5, lt)["tarjetas_pp"] if len(hist) else None
    st.caption(f"Ranking {datos.etiqueta_temporada(temp)} por tarjetas por partido. La línea punteada es el promedio de la liga "
               f"en {rango_hist(hist) if len(hist) else 'el histórico'}"
               + (f" ({est.fmt_num(ref, 2)})" if ref is not None else "")
               + f". En gris, árbitros con menos de {eqs.MUESTRA_MINIMA_ARBITRO} partidos: muestra baja.")
    st.plotly_chart(gr.arbitros_barras(arb, ref, lt_txt), width="stretch", key=clave)
    t = pd.DataFrame({
        "Árbitro": arb["arbitro"],
        "Tarjetas /pp": [est.fmt_num(v, 2) for v in arb["tarjetas_pp"]],
        f"% sobre {lt_txt}": [est.fmt_num(v, 1) + "%" for v in arb["pct_sobre_linea"]],
        "n": arb["partidos"],
        "Muestra": ["muestra baja" if b else "" for b in arb["muestra_baja"]],
    })
    tabla_en_expander(t)


def seccion_minutos(sel_todos, hist, eventos, temp, clave="minutos"):
    st.subheader("¿En qué minuto salen las tarjetas?")
    pct = eqs.minutos_tarjetas(eqs.eventos_de(eventos, sel_todos))
    if pct.isna().all():
        st.info("No hay tarjetas con minuto en esta selección.")
        return
    ph = eqs.minutos_tarjetas(eqs.eventos_de(eventos, hist)) if len(hist) else None
    if ph is not None and ph.isna().all():
        ph = None
    st.caption(f"% de las tarjetas de {datos.etiqueta_temporada(temp)} por tramo del partido. El trazo punteado indica el histórico"
               + (f" {rango_hist(hist)}." if ph is not None else ": no hay histórico para comparar."))
    st.plotly_chart(gr.minutos_tarjetas_barras(pct, ph, str(temp)), width="stretch", key=clave)
    top = pct.idxmax()
    st.caption(f"El tramo {top}' concentra el {est.fmt_num(pct.max())} % de las tarjetas de {datos.etiqueta_temporada(temp)}.")
    t = pd.DataFrame({"Tramo": [f"{x}'" for x in pct.index],
                      f"{datos.etiqueta_temporada(temp)} %": [est.fmt_num(v) for v in pct]})
    if ph is not None:
        t["Histórico %"] = [est.fmt_num(v) for v in ph]
    tabla_en_expander(t)


# ---------- por mercado (S24) ----------
LINEAS_CORNERS_PROPIOS = {"3,5": 3.5, "4,5": 4.5, "5,5": 5.5}
LINEAS_TARJETAS_EQUIPO = {"1,5": 1.5, "2,5": 2.5}
MERCADOS_CORNERS = {"Partido": "corners", "Por equipo": "corners_propios"}


def _metrica_pp(etiqueta, valor, ref, d, suf, hist):
    """st.metric con delta frente al histórico (ASCII) y caption; sin histórico no hay delta."""
    delta = None if valor is None or ref is None else f"{signo(valor - ref, d)}{' pp' if suf == '%' else ''}"
    st.metric(etiqueta, "—" if valor is None else f"{est.fmt_num(valor, d)}{suf}", delta=delta,
              delta_color="off")
    st.caption(f"frente al histórico {rango_hist(hist)} ({est.fmt_num(ref, d)}{suf})"
               if ref is not None else "sin histórico para comparar")


def _pct_filas(df, columna, linea):
    return None if len(df) == 0 else float((df[columna] > linea).mean() * 100)


def _tabla_ranking(rank, nombres):
    t = rank.rename(columns=nombres)[list(nombres.values())].copy()
    for c in t.columns[2:]:
        t[c] = [est.fmt_num(v, 1 if "%" in c else 2) for v in t[c]]
    return t


def mercado_corners(sel, hist, temp, resaltado):
    c1, c2 = st.columns(2)
    with c1:
        mercado_txt = segmentado("Mercado", MERCADOS_CORNERS, "Partido", "pm_corners_mercado")
    mercado = MERCADOS_CORNERS[mercado_txt]
    lineas = LINEAS_CORNERS if mercado == "corners" else LINEAS_CORNERS_PROPIOS
    with c2:
        l_txt = segmentado("Línea", lineas, "9,5" if mercado == "corners" else "4,5",
                           f"pm_corners_linea_{mercado}")
    linea = lineas[l_txt]
    k = eqs.kpis_liga(sel, 9.5, 4.5)
    h = eqs.kpis_liga(hist, 9.5, 4.5) if len(hist) else None
    if mercado == "corners":
        valor, ref = eqs.kpis_liga(sel, linea, 4.5)["pct_corners"], \
            (eqs.kpis_liga(hist, linea, 4.5)["pct_corners"] if len(hist) else None)
        etiqueta = f"% de partidos con más de {l_txt} córners"
    else:
        valor, ref = _pct_filas(sel, "corners", linea), (_pct_filas(hist, "corners", linea) if len(hist) else None)
        etiqueta = f"% de partidos con más de {l_txt} córners propios"
    m1, m2 = st.columns(2)
    with m1:
        _metrica_pp(etiqueta, valor, ref, 1, "%", hist)
    with m2:
        _metrica_pp("Córners por partido", k["corners_pp"], h["corners_pp"] if h else None, 2, "", hist)
    st.markdown("##### Córners por jornada")
    jor = eqs.por_jornada_liga(sel, "corners_total")
    if len(jor) == 0:
        st.info(AVISO_JORNADAS)
    else:
        st.caption(f"Córners totales por partido de cada jornada de {datos.etiqueta_temporada(temp)}; la línea punteada es el histórico.")
        st.plotly_chart(gr.mercado_jornada_barras(jor, h["corners_pp"] if h else None, "Córners por partido",
                                                  1), width="stretch", key="pm_corners_jornada")
        tabla_en_expander(pd.DataFrame({"Jornada": jor["jornada"], "Partidos": jor["partidos"],
                                        "Córners por partido": [est.fmt_num(v, 2) for v in jor["valor_pp"]]}))
    st.markdown(f"##### Ranking por equipo · {'córners del partido' if mercado == 'corners' else 'córners propios'}")
    rank = eqs.ranking_mercado(sel, mercado, linea)
    st.caption("Barra: córners a favor por partido · rombo: córners en contra · línea punteada: promedio de "
               f"la liga · a la derecha: favor · contra · % de partidos sobre {l_txt}.")
    st.plotly_chart(gr.ranking_mercado_barras(rank, resaltado, "Córners a favor", "Córners en contra",
                                              f"% sobre {l_txt}", uris(rank["equipo"])),
                    width="stretch", key="pm_corners_ranking")
    tabla_en_expander(_tabla_ranking(rank, {"equipo": "Equipo", "pj": "PJ", "favor_pp": "A favor /pp",
                                            "contra_pp": "En contra /pp", "pct_linea": f"% sobre {l_txt}"}))


def mercado_tarjetas(sel, sel_todos, hist, hist_todos, eventos, temp, resaltado):
    c1, c2 = st.columns(2)
    with c1:
        lt_txt = segmentado("Línea del partido", LINEAS_TARJETAS, "4,5", "pm_tarjetas_linea")
    with c2:
        le_txt = segmentado("Línea por equipo", LINEAS_TARJETAS_EQUIPO, "1,5", "pm_tarjetas_linea_equipo")
    lt, le = LINEAS_TARJETAS[lt_txt], LINEAS_TARJETAS_EQUIPO[le_txt]
    k = eqs.kpis_liga(sel, 9.5, lt)
    h = eqs.kpis_liga(hist, 9.5, lt) if len(hist) else None
    m1, m2 = st.columns(2)
    with m1:
        _metrica_pp(f"% de partidos con más de {lt_txt} tarjetas", k["pct_tarjetas"],
                    h["pct_tarjetas"] if h else None, 1, "%", hist)
    with m2:
        _metrica_pp("Tarjetas por partido", k["tarjetas_pp"], h["tarjetas_pp"] if h else None, 2, "", hist)
    st.markdown("##### Ranking por equipo · tarjetas")
    rank = eqs.ranking_mercado(sel, "tarjetas", le)
    st.caption("Barra: tarjetas propias por partido · rombo: tarjetas del rival · línea punteada: promedio de "
               f"la liga · a la derecha: propias · rival · % de partidos con más de {le_txt} propias.")
    st.plotly_chart(gr.ranking_mercado_barras(rank, resaltado, "Tarjetas propias", "Tarjetas del rival",
                                              f"% propio >{le_txt}", uris(rank["equipo"])),
                    width="stretch", key="pm_tarjetas_ranking")
    tabla_en_expander(_tabla_ranking(rank, {"equipo": "Equipo", "pj": "PJ", "favor_pp": "Propias /pp",
                                            "contra_pp": "Rival /pp", "pct_linea": f"% propio >{le_txt}"}))
    a, b = st.columns(2)
    with a:
        seccion_arbitros(sel_todos, hist_todos, temp, lt, lt_txt, clave="pm_arbitros")
    with b:
        seccion_minutos(sel_todos, hist_todos, eventos, temp, clave="pm_minutos")


def mercado_tiros(sel, resaltado):
    lado_txt = segmentado("Lado", {"A favor": "a_favor", "En contra": "en_contra"}, "A favor", "pm_tiros_lado")
    lado = "a_favor" if lado_txt == "A favor" else "en_contra"
    ef, liga = eqs.eficacia(sel, lado), eqs.eficacia_liga(sel, lado)
    st.markdown("##### Tiros al arco y eficacia")
    st.caption(f"Cada punto es un equipo: tiros al arco {lado_txt.lower()} por partido (eje x) y goles por "
               "tiro al arco (eje y). Las líneas punteadas son el promedio de la liga.")
    st.plotly_chart(gr.eficacia_dispersion(ef, liga, resaltado, lado_txt.lower(), uris(ef["equipo"])),
                    width="stretch", key="pm_tiros_dispersion")
    tabla_en_expander(pd.DataFrame({"Equipo": ef["equipo"], "PJ": ef["pj"],
                                    "Al arco /pp": [est.fmt_num(v, 2) for v in ef["arco_pp"]],
                                    "Goles por tiro al arco": [est.fmt_num(v, 3) for v in ef["goles_por_tiro_arco"]]}))


def mercado_faltas(sel, resaltado):
    f = eqs.faltas_equipos(sel)
    st.markdown("##### Faltas cometidas y recibidas")
    st.caption("Círculo: faltas cometidas por partido · cuadrado: faltas recibidas · ordenado por cometidas · "
               "línea punteada: promedio de la liga.")
    st.plotly_chart(gr.faltas_mancuerna(f, resaltado, uris(f["equipo"])), width="stretch", key="pm_faltas")
    r = eqs.correlacion_faltas_tarjetas(sel)
    if r is None:
        st.caption("No hay equipos suficientes para medir la relación entre faltas y tarjetas.")
    else:
        fuerza = "fuerte" if abs(r) >= 0.7 else ("moderada" if abs(r) >= 0.4 else "débil")
        signo_ = "positiva" if r >= 0 else "negativa"
        st.caption(f"Relación {signo_} {fuerza} entre faltas cometidas y tarjetas propias por partido de "
                   f"los equipos (correlación de Pearson r = {est.fmt_num(r, 2)}).")
    tabla_en_expander(pd.DataFrame({"Equipo": f["equipo"], "PJ": f["pj"],
                                    "Cometidas /pp": [est.fmt_num(v, 2) for v in f["cometidas_pp"]],
                                    "Recibidas /pp": [est.fmt_num(v, 2) for v in f["recibidas_pp"]],
                                    "Tarjetas propias /pp": [est.fmt_num(v, 2) for v in f["tarjetas_pp"]]}))


def por_mercado(sel, sel_todos, hist, hist_todos, eventos, temp, resaltado):
    t1, t2, t3, t4 = st.tabs(["Córners", "Tarjetas", "Tiros y eficacia", "Faltas"])
    with t1:
        mercado_corners(sel, hist, temp, resaltado)
    with t2:
        mercado_tarjetas(sel, sel_todos, hist, hist_todos, eventos, temp, resaltado)
    with t3:
        mercado_tiros(sel, resaltado)
    with t4:
        mercado_faltas(sel, resaltado)


# ---------- página ----------
def main():
    filas = cargar_filas()
    if len(filas) == 0:
        st.warning("No hay partidos jugados en esta selección")
        st.info("Todavía no hay estadísticas por equipo cargadas en Supabase "
                "(tabla estadisticas_equipo_partido).")
        st.stop()
    cab = st.container()
    temp, desde, hasta, resaltado, condicion = filtros(filas)
    sel_todos = eqs.filtrar_equipos(filas, temp, desde, hasta)
    with cab:
        encabezado(sel_todos)
    if len(sel_todos) == 0:
        st.warning("No hay partidos jugados en esta selección")
        st.info("Amplía el rango de jornadas o elige otra temporada.")
        st.stop()
    sel = eqs.filtrar_equipos(filas, temp, desde, hasta, condicion)
    hist_todos = filas[filas["temporada"] < temp]
    hist = hist_todos[hist_todos["condicion"] == condicion] if condicion else hist_todos

    kpi_caja = st.container()  # se llena abajo, cuando se conocen las líneas elegidas
    indicadores_ficha = st.container()  # se llena después de elegir las líneas del tablero
    eventos = datos.cargar_eventos()
    tab_tablero, tab_mercado = st.tabs(["Tablero comparativo", "Por mercado"])
    with tab_tablero:
        with st.container(border=True):
            izq, c0, c1, c2 = st.columns([2, 1.4, 2, 2], vertical_alignment="bottom")
            izq.subheader(f"Tablero por equipo, {datos.etiqueta_temporada(temp)}")
            with c0:
                alcance = segmentado("Equipos", ALCANCE_TABLERO, ALCANCE_TABLERO[0], "eq_alcance")
            with c1:
                lc_txt = segmentado("Línea de córners del partido", LINEAS_CORNERS, "9,5", "eq_linea_corners")
            with c2:
                lt_txt = segmentado("Línea de tarjetas del partido", LINEAS_TARJETAS, "4,5", "eq_linea_tarjetas")
            lc, lt = LINEAS_CORNERS[lc_txt], LINEAS_TARJETAS[lt_txt]
            st.caption("Cada celda se pinta según su percentil dentro de la columna; el número siempre está "
                       "visible. ▲ = 3 valores más altos · ▼ = 3 más bajos. C. = córners · T. = tarjetas · "
                       "Arco = tiros al arco · F. = faltas · /pp = por partido (pasa el cursor por el "
                       "encabezado para ver el nombre completo).")
            sel_tablero = sel
            if alcance != ALCANCE_TABLERO[0]:
                primeros = pos.primeros(pos.tabla(datos.cargar_partidos(), datos.cargar_calendario(), temp, hasta))
                sel_tablero = sel[sel["equipo"].isin(primeros)]
                st.caption(f"Solo los {pos.TOP_POR_DEFECTO} primeros de la tabla al cierre de la selección: "
                           f"{', '.join(primeros)}. Los indicadores de arriba siguen siendo de toda la liga.")
            tablero_seccion(sel_tablero, temp, lc_txt, lt_txt, lc, lt, resaltado)
        c_arb, c_min = st.columns(2)
        with c_arb:
            seccion_arbitros(sel_todos, hist_todos, temp, lt, lt_txt)
        with c_min:
            seccion_minutos(sel_todos, hist_todos, eventos, temp)
    with tab_mercado:
        por_mercado(sel, sel_todos, hist, hist_todos, eventos, temp, resaltado)
    indicadores(kpi_caja, sel, hist, temp, lc, lt, lc_txt, lt_txt)
    with indicadores_ficha:
        ficha_equipo(sel, hist, resaltado, temp, lc_txt, lt_txt)
    st.divider()
    st.caption(datos.fuente(FUENTE))
    st.caption(DEFINICIONES)


main()
