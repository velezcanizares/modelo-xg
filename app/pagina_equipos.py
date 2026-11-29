"""Página Equipos (E10, S20-S21): tablero comparativo de córners, tarjetas, tiros y faltas.

Sigue el boceto ``design/equipos/03-tablero-comparativo.html`` con componentes de Streamlit y Plotly.
La carga ``app/app.py`` con ``st.navigation``.
"""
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
SIN_ESCUDO = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGBgAAAABQABpfZFQAAAAABJRU5ErkJggg==")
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
    temp = c1.selectbox("Temporada", temporadas, index=len(temporadas) - 1, key="eq_temporada")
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
        st.caption("Primera División de Chile · córners, tarjetas, tiros y faltas")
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
        st.caption(f"{temp} · n = {n} partidos")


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


def tablero_estilado(tab, prom, resaltado, lc_txt, lt_txt):
    """DataFrame + Styler del tablero: escudo, equipo, PJ y 13 columnas, más la fila de promedio."""
    cols = columnas_tablero(lc_txt, lt_txt)
    n = len(tab)
    u = uris(tab["equipo"])
    df = pd.DataFrame({
        "Escudo": [u[e] or SIN_ESCUDO for e in tab["equipo"]] + [SIN_ESCUDO],
        "Equipo": [f"{MARCA_RESALTADO} {e}" if e == resaltado else e for e in tab["equipo"]]
                  + [PROMEDIO.format(n=n)],
        "PJ": list(tab["pj"].astype(float)) + [float(prom["pj"])],
    })
    marcas, colores = {}, {}
    for clave, nombre, _, _, _ in cols:
        df[nombre] = list(tab[clave].astype(float)) + [float(prom[clave])]
        m = eqs.marcas_extremos(tab[clave])
        marcas[nombre] = {v: mk for v, mk in zip(tab[clave], m) if mk and v == v}
        colores[nombre] = _percentil(tab[clave].astype(float))
    nombres = [c[1] for c in cols]
    es_res = [e == resaltado for e in tab["equipo"]]

    def estilos(d):
        css = pd.DataFrame("", index=d.index, columns=d.columns)
        for i in range(n):
            for nom in nombres:
                p = colores[nom].iloc[i]
                if p == p:
                    css.iloc[i, css.columns.get_loc(nom)] = f"background-color: {_mezcla(p)}; color: #1b2430"
            if es_res[i]:
                css.iloc[i, :] = css.iloc[i, :] + "; font-weight: 700"
        css.iloc[n, :] = "background-color: #f0f3f8; color: #1b2430; font-weight: 700"
        return css

    def fmt(v, dec, mk):
        if v is None or v != v:
            return "—"
        marca = mk.get(v, "")
        return (f"{marca} " if marca else "") + est.fmt_num(v, dec)

    sty = df.style.apply(estilos, axis=None)
    sty = sty.format(na_rep="", subset=["Escudo"])
    sty = sty.format(lambda v: "—" if v != v else (str(int(v)) if float(v).is_integer()
                                                    else est.fmt_num(v, 1)), subset=["PJ"])
    for clave, nombre, dec, es_pct, _ in cols:
        sufijo = "%" if es_pct else ""
        sty = sty.format(lambda v, d=dec, m=marcas[nombre], s=sufijo: fmt(v, d, m) + (s if v == v else ""),
                         subset=[nombre])
    return df, sty, cols


def tablero_seccion(sel, temp, lc_txt, lt_txt, lc, lt, resaltado):
    tab = eqs.tablero(sel, lc, lt)
    prom = eqs.promedio_equipos(tab)
    df, sty, cols = tablero_estilado(tab, prom, resaltado, lc_txt, lt_txt)
    config = {
        "Escudo": st.column_config.ImageColumn("", width="small", pinned=True),
        "Equipo": st.column_config.TextColumn("Equipo", width="medium", pinned=True),
        "PJ": st.column_config.NumberColumn("PJ", help="Partidos jugados en la selección", width="small"),
    }
    for _, nombre, _, _, ayuda in cols:
        config[nombre] = st.column_config.NumberColumn(nombre, help=ayuda, width="small")
    if all(x == SIN_ESCUDO for x in df["Escudo"]):  # ningún escudo en la carpeta: se oculta la columna
        sty = sty.hide(axis="columns", subset=["Escudo"])
        config.pop("Escudo")
    st.dataframe(sty, hide_index=True, width="stretch", height=35 * (len(df) + 1) + 3,
                 column_config=config)
    barra = (f"background:linear-gradient(90deg,{_mezcla(0)},{_mezcla(1)});display:inline-block;"
             "width:130px;height:12px;border-radius:3px;border:1px solid #dde2ea;vertical-align:middle")
    st.markdown(f"<p style='font-size:13px;color:#1b2430'>Percentil en la columna: bajo "
                f"<span style='{barra}'></span> alto · Ordena con los encabezados · «/pp» = por partido · "
                f"% sobre la línea = partidos de {temp} que la superan</p>", unsafe_allow_html=True)


# ---------- árbitros y minutos ----------
def tabla_en_expander(df, titulo="Ver tabla de datos"):
    with st.expander(titulo):
        st.dataframe(df, hide_index=True, width="stretch")


def seccion_arbitros(sel_todos, hist, temp, lt, lt_txt):
    st.subheader("Árbitros")
    arb = eqs.arbitros(sel_todos, lt)
    if len(arb) == 0:
        st.info("Esta selección no tiene árbitros registrados.")
        return
    ref = eqs.kpis_liga(hist, 9.5, lt)["tarjetas_pp"] if len(hist) else None
    st.caption(f"Ranking {temp} por tarjetas por partido. La línea punteada es el promedio de la liga "
               f"en {rango_hist(hist) if len(hist) else 'el histórico'}"
               + (f" ({est.fmt_num(ref, 2)})" if ref is not None else "")
               + f". En gris, árbitros con menos de {eqs.MUESTRA_MINIMA_ARBITRO} partidos: muestra baja.")
    st.plotly_chart(gr.arbitros_barras(arb, ref, lt_txt), width="stretch", key="arbitros")
    t = pd.DataFrame({
        "Árbitro": arb["arbitro"],
        "Tarjetas /pp": [est.fmt_num(v, 2) for v in arb["tarjetas_pp"]],
        f"% sobre {lt_txt}": [est.fmt_num(v, 1) + "%" for v in arb["pct_sobre_linea"]],
        "n": arb["partidos"],
        "Muestra": ["muestra baja" if b else "" for b in arb["muestra_baja"]],
    })
    tabla_en_expander(t)


def seccion_minutos(sel_todos, hist, eventos, temp):
    st.subheader("¿En qué minuto salen las tarjetas?")
    pct = eqs.minutos_tarjetas(eqs.eventos_de(eventos, sel_todos))
    if pct.isna().all():
        st.info("No hay tarjetas con minuto en esta selección.")
        return
    ph = eqs.minutos_tarjetas(eqs.eventos_de(eventos, hist)) if len(hist) else None
    if ph is not None and ph.isna().all():
        ph = None
    st.caption(f"% de las tarjetas de {temp} por tramo del partido. El trazo punteado indica el histórico"
               + (f" {rango_hist(hist)}." if ph is not None else ": no hay histórico para comparar."))
    st.plotly_chart(gr.minutos_tarjetas_barras(pct, ph, str(temp)), width="stretch", key="minutos")
    top = pct.idxmax()
    st.caption(f"El tramo {top}' concentra el {est.fmt_num(pct.max())} % de las tarjetas de {temp}.")
    t = pd.DataFrame({"Tramo": [f"{x}'" for x in pct.index],
                      f"{temp} %": [est.fmt_num(v) for v in pct]})
    if ph is not None:
        t["Histórico %"] = [est.fmt_num(v) for v in ph]
    tabla_en_expander(t)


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
    with st.container(border=True):
        izq, c0, c1, c2 = st.columns([2, 1.4, 2, 2], vertical_alignment="bottom")
        izq.subheader(f"Tablero por equipo, {temp}")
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
    indicadores(kpi_caja, sel, hist, temp, lc, lt, lc_txt, lt_txt)

    eventos = datos.cargar_eventos()
    c_arb, c_min = st.columns(2)
    with c_arb:
        seccion_arbitros(sel_todos, hist_todos, temp, lt, lt_txt)
    with c_min:
        seccion_minutos(sel_todos, hist_todos, eventos, temp)
    st.divider()
    st.caption(FUENTE)
    st.caption(DEFINICIONES)


main()
