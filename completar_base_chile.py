"""Agrega a la base chilena los partidos de un CSV exportado de FootyStats o FBref.

Uso: python3 completar_base_chile.py <archivo.csv> [<archivo2.csv> ...]
Lee resultados_chile_2020_2025.csv, agrega los partidos jugados que no estén
(misma temporada, local y visita) y guarda resultados_chile.csv.
"""
import io
import sys
from pathlib import Path

import pandas as pd

import equipos
from armar_base_chile import temporada

CARPETA = Path(__file__).parent

# Partidos de la fuente jugados en cancha neutral (local, visita, fecha)
NEUTRALES_EXTRA = {
    ("U. de Chile", "Cobresal", "2024-03-25"),  # jugado en Calama (Estadio Zorros del Desierto)
}


def leer(ruta):
    d = pd.read_csv(ruta)
    if len(d.columns) == 1:  # copiado a una hoja de cálculo: cada fila quedó entre comillas
        d = pd.read_csv(io.StringIO("\n".join(d.iloc[:, 0].astype(str).tolist())
                                    .join([d.columns[0] + "\n", ""])))
    if "home_team_name" in d:  # FootyStats
        d = d[d.get("status", "complete").eq("complete")] if "status" in d else d
        fecha = pd.to_datetime(d["date_GMT"], format="mixed")
        return pd.DataFrame({"fecha": fecha, "local": d.home_team_name, "visita": d.away_team_name,
                             "goles_local": d.home_team_goal_count, "goles_visita": d.away_team_goal_count})
    if "Score" in d:  # FBref "Scores & Fixtures"; adjudicados en mesa (3-0) quedan como ADJ
        return leer_fbref(d)
    sys.exit(f"Formato no reconocido: {ruta}")


def leer_fbref(d):
    """Partidos jugados de un calendario en formato FBref (DataFrame ya leído)."""
    d = d[d.Score.astype(str).str.contains(r"\d\D+\d", regex=True)]
    goles = d.Score.str.extract(r"(\d+)\D+(\d+)").astype(int)
    adjudicado = d.get("Notes", pd.Series("", index=d.index)).fillna("").astype(str).str.contains("awarded")
    return pd.DataFrame({"fecha": pd.to_datetime(d.Date), "local": d.Home, "visita": d.Away,
                         "goles_local": goles[0], "goles_visita": goles[1],
                         "fin_partido": adjudicado.map({True: "ADJ", False: "F"})})


def normalizar_partidos(nuevos, equivalencias=None):
    """Nombres canónicos, temporada, neutral y total_goles; sin duplicados por temporada+local+visita."""
    if equivalencias is None:
        equivalencias = equipos.cargar_equivalencias("csv")
    nuevos = equipos.homologar(nuevos, ["local", "visita"], equivalencias)

    nuevos = pd.DataFrame({
        "temporada": nuevos.fecha.map(temporada),
        "fecha": nuevos.fecha.dt.strftime("%Y-%m-%d"),
        "local": nuevos.local,
        "visita": nuevos.visita,
        "goles_local": nuevos.goles_local.astype(int),
        "goles_visita": nuevos.goles_visita.astype(int),
        "neutral": [int(k in NEUTRALES_EXTRA) for k in zip(
            nuevos.local, nuevos.visita, nuevos.fecha.dt.strftime("%Y-%m-%d"))],
        "fin_partido": nuevos.get("fin_partido", pd.Series("F", index=nuevos.index)).fillna("F"),
    })
    nuevos["total_goles"] = nuevos.goles_local + nuevos.goles_visita
    return nuevos.drop_duplicates(["temporada", "local", "visita"])


def main(rutas):
    base = pd.read_csv(CARPETA / "resultados_chile_2020_2025.csv")
    try:
        nuevos = normalizar_partidos(pd.concat([leer(r) for r in rutas], ignore_index=True))
    except equipos.EquipoSinEquivalencia as e:
        print(e)
        sys.exit(1)

    # Clave temporada+local+visita: cada cruce se juega una vez por temporada como local, y la
    # base original trae fechas en hora UTC (partidos nocturnos quedan un día después que en FBref)
    # Solo se descartan filas nuevas: la base sí puede repetir cruce (definición 2020 en cancha neutral)
    clave = ["temporada", "local", "visita"]
    nuevos = nuevos.drop_duplicates(clave)
    ya_estan = nuevos.set_index(clave).index.isin(base.set_index(clave).index)
    todo = pd.concat([base, nuevos[~ya_estan]])
    todo = todo.sort_values(["fecha", "local"])
    todo.to_csv(CARPETA / "resultados_chile.csv", index=False)
    print(f"Agregados {len(todo) - len(base)} partidos")
    print(todo.groupby("temporada").agg(partidos=("fecha", "size"), desde=("fecha", "min"),
                                        hasta=("fecha", "max"), goles=("total_goles", "mean")).round(3))


if __name__ == "__main__":
    main(sys.argv[1:])
