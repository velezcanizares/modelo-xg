"""Cálculos del panel «Rendimiento en X» (E14). Módulo puro: solo pandas, sin Streamlit ni red.

Definiciones:
- Interacciones = respuestas + reposts + Me gusta + guardados. Tasa de interacción = interacciones ÷ vistas.
- Cada post se mide una vez por día (cifras acumuladas). «Última medición» = la del día más reciente de cada post.
- Vistas nuevas de un día = vistas acumuladas ese día menos las del día anterior medido (por post).
- Las comparaciones (serie, tipo, imagen, hora) usan la última medición. Con menos de 5 posts por grupo se marcan
  como muestra chica: son pistas, no conclusiones.
"""
from __future__ import annotations

import pandas as pd

METRICAS = ["vistas", "respuestas", "reposts", "likes", "guardados"]
MUESTRA_MINIMA = 5
TIPOS = {"post": "Primer post del hilo", "hilo": "Resto del hilo", "comentario": "Comentario en otra cuenta",
         "otro": "Otro"}
SERIES = {"chile": "Chile (10:00)", "ligas": "Otras ligas (20:00)", "comentario": "Comentarios"}


def preparar(posts: pd.DataFrame, metricas: pd.DataFrame, zona: str = "America/Santiago") -> pd.DataFrame:
    """Una fila por post y medición, con la clasificación del post y la hora local de publicación."""
    if len(posts) == 0 or len(metricas) == 0:
        return pd.DataFrame(columns=["post_id", "medido", *METRICAS, "tipo", "serie", "tema", "posicion",
                                     "imagenes", "publicado", "hora", "url", "texto", "interacciones", "tasa"])
    m = metricas.copy()
    for c in METRICAS:
        m[c] = pd.to_numeric(m[c], errors="coerce").fillna(0).astype("int64")
    m["medido"] = pd.to_datetime(m["medido"]).dt.date
    p = posts.copy()
    p["publicado"] = pd.to_datetime(p["publicado"], utc=True).dt.tz_convert(zona)
    p["hora"] = p["publicado"].dt.hour
    p["imagenes"] = pd.to_numeric(p.get("imagenes", 0), errors="coerce").fillna(0).astype("int64")
    df = m.merge(p, on="post_id", how="inner")
    df["interacciones"] = df[["respuestas", "reposts", "likes", "guardados"]].sum(axis=1)
    df["tasa"] = [i / v if v > 0 else None for i, v in zip(df["interacciones"], df["vistas"])]
    return df.sort_values(["publicado", "post_id", "medido"]).reset_index(drop=True)


def ultima(df: pd.DataFrame) -> pd.DataFrame:
    """La medición más reciente de cada post."""
    if len(df) == 0:
        return df
    return df.sort_values("medido").groupby("post_id", as_index=False).tail(1).sort_values(
        "publicado", ascending=False).reset_index(drop=True)


def kpis(df: pd.DataFrame, cuenta: pd.DataFrame) -> dict:
    u = ultima(df)
    vistas, inter = int(u["vistas"].sum()) if len(u) else 0, int(u["interacciones"].sum()) if len(u) else 0
    c = cuenta.sort_values("medido") if len(cuenta) else cuenta
    seg = int(c["seguidores"].iloc[-1]) if len(c) and pd.notna(c["seguidores"].iloc[-1]) else None
    seg_ini = int(c["seguidores"].iloc[0]) if len(c) and pd.notna(c["seguidores"].iloc[0]) else None
    propios = u[u["tipo"].isin(["post", "hilo"])] if len(u) else u
    return {"seguidores": seg, "seguidores_delta": None if seg is None or seg_ini is None else seg - seg_ini,
            "posts": int(len(u)), "hilos": int((u["tipo"] == "post").sum()) if len(u) else 0,
            "comentarios": int((u["tipo"] == "comentario").sum()) if len(u) else 0,
            "vistas": vistas, "interacciones": inter, "tasa": inter / vistas if vistas else None,
            "vistas_por_hilo": float(propios.groupby("tema")["vistas"].sum().mean()) if len(propios) else None}


def comparar(df: pd.DataFrame, columna: str) -> pd.DataFrame:
    """Por grupo de ``columna``: n, vistas promedio, mediana, tasa (interacciones ÷ vistas del grupo) y muestra chica."""
    u = ultima(df)
    if len(u) == 0:
        return pd.DataFrame(columns=[columna, "n", "vistas_prom", "vistas_mediana", "tasa", "muestra_chica"])
    g = u.groupby(columna, dropna=False).agg(n=("post_id", "size"), vistas_prom=("vistas", "mean"),
                                             vistas_mediana=("vistas", "median"), vistas=("vistas", "sum"),
                                             inter=("interacciones", "sum")).reset_index()
    g["tasa"] = [i / v if v else None for i, v in zip(g["inter"], g["vistas"])]
    g["muestra_chica"] = g["n"] < MUESTRA_MINIMA
    return g.drop(columns=["vistas", "inter"]).sort_values("vistas_prom", ascending=False).reset_index(drop=True)


def caida_en_hilo(df: pd.DataFrame) -> pd.DataFrame:
    """Vistas promedio por posición dentro del hilo (0 = primer post) y % frente al primer post."""
    u = ultima(df)
    u = u[u["tipo"].isin(["post", "hilo"]) & u["posicion"].notna()]
    if len(u) == 0:
        return pd.DataFrame(columns=["posicion", "n", "vistas_prom", "pct_del_primero"])
    g = u.groupby("posicion").agg(n=("post_id", "size"), vistas_prom=("vistas", "mean")).reset_index()
    g["posicion"] = g["posicion"].astype(int)
    primero = g.loc[g["posicion"] == 0, "vistas_prom"]
    base = float(primero.iloc[0]) if len(primero) and primero.iloc[0] else None
    g["pct_del_primero"] = [v / base * 100 if base else None for v in g["vistas_prom"]]
    return g


def vistas_por_dia(df: pd.DataFrame) -> pd.DataFrame:
    """Vistas nuevas por día de medición (suma de las diferencias por post)."""
    if len(df) == 0:
        return pd.DataFrame(columns=["medido", "vistas_nuevas"])
    d = df.sort_values(["post_id", "medido"]).copy()
    d["vistas_nuevas"] = d.groupby("post_id")["vistas"].diff().fillna(d["vistas"]).clip(lower=0)
    return d.groupby("medido", as_index=False)["vistas_nuevas"].sum()


def _pct(x: float) -> str:
    return f"{x * 100:.1f}".replace(".", ",") + " %"


def aprendizajes(df: pd.DataFrame) -> list[str]:
    """Frases cortas con lo que muestran los datos; cada una dice su muestra."""
    u = ultima(df)
    if len(u) == 0:
        return ["Todavía no hay mediciones."]
    out = []
    caida = caida_en_hilo(df)
    if len(caida) > 1 and pd.notna(caida["pct_del_primero"].iloc[-1]):
        resto = caida[caida["posicion"] > 0]
        prom = (resto["vistas_prom"] * resto["n"]).sum() / resto["n"].sum()
        primero = caida.loc[caida["posicion"] == 0, "vistas_prom"].iloc[0]
        n_hilos = int(caida.loc[caida["posicion"] == 0, "n"].iloc[0])
        if primero:
            out.append(f"El primer post de cada hilo se ve {primero / prom:.1f}".replace(".", ",")
                       + f" veces más que el resto del hilo ({primero:.0f} contra {prom:.0f} vistas promedio; "
                       f"{n_hilos} {'hilo' if n_hilos == 1 else 'hilos'}, {int(caida['n'].sum())} posts). "
                       "Lo importante tiene que ir en el primero."
                       + (" Muestra chica." if n_hilos < MUESTRA_MINIMA else ""))
    img = comparar(u[u["tipo"].isin(["post", "hilo"])], "imagenes")
    con, sin = img[img["imagenes"] > 0], img[img["imagenes"] == 0]
    if len(con) and len(sin):
        out.append(f"Posts con imagen: {con['vistas_prom'].mean():.0f} vistas promedio; sin imagen: "
                   f"{sin['vistas_prom'].mean():.0f} ({int(con['n'].sum())} y {int(sin['n'].sum())} posts)."
                   + (" Muestra chica." if (con["n"].sum() < MUESTRA_MINIMA or sin["n"].sum() < MUESTRA_MINIMA) else ""))
    ser = comparar(u[u["tipo"] == "post"], "serie")
    if len(ser) > 1:
        a, b = ser.iloc[0], ser.iloc[-1]
        out.append(f"Entre los primeros posts de cada hilo, «{SERIES.get(a['serie'], a['serie'])}» promedia "
                   f"{a['vistas_prom']:.0f} vistas y «{SERIES.get(b['serie'], b['serie'])}», {b['vistas_prom']:.0f}"
                   f" ({int(a['n'])} y {int(b['n'])} hilos)." + (" Muestra chica." if ser["muestra_chica"].any() else ""))
    com = u[u["tipo"] == "comentario"]
    if len(com):
        out.append(f"Comentarios en otras cuentas: {len(com)}, con {int(com['vistas'].sum())} vistas en total "
                   f"({com['vistas'].mean():.0f} por comentario).")
    top = u.sort_values("vistas", ascending=False).iloc[0]
    n_int = int(top["interacciones"])
    out.append(f"El post con más vistas: «{str(top['texto'])[:70]}…» ({int(top['vistas'])} vistas, "
               f"{n_int} {'interacción' if n_int == 1 else 'interacciones'}).")
    return out
