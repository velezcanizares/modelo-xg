"""Arma la base de resultados de la Primera División de Chile desde 2020.

Fuente: schochastics/football-data (data/results/games.parquet), licencia ODC-By.
Uso: python3 armar_base_chile.py <ruta a games.parquet>
"""
import sys
from pathlib import Path

import pandas as pd

SALIDA = Path(__file__).parent
FEC_INI = "2020-01-01"

# Equivalencia de nombres (como EQUIVALENCIA_SOCIOS en 0.VARIABLES.SAS)
EQUIVALENCIA = {
    "Antofagasta": "Antofagasta",
    "Audax Italiano": "Audax Italiano",
    "CD Huachipato": "Huachipato",
    "CD Magallanes": "Magallanes",
    "CD Palestino": "Palestino",
    "CD Universidad De Concepcion": "U. de Concepción",
    "Cd Cobreloa": "Cobreloa",
    "Club De Deportes Nublense": "Ñublense",
    "Cobresal": "Cobresal",
    "Colo Colo": "Colo-Colo",
    "Coquimbo Unido": "Coquimbo Unido",
    "Deportes Copiapo Sa": "Deportes Copiapó",
    "Deportes Iquique": "Deportes Iquique",
    "Deportes Limache": "Deportes Limache",
    "Deportes Melipilla": "Deportes Melipilla",
    "Everton": "Everton",
    "La Serena": "Deportes La Serena",
    "Ohiggins": "O'Higgins",
    "Provincial Curico Unido": "Curicó Unido",
    "Santiago Wanderers": "Santiago Wanderers",
    "Union Espanola": "Unión Española",
    "Union La Calera": "Unión La Calera",
    "Universidad Católica": "U. Católica",
    "Universidad de Chile": "U. de Chile",
}

# Partido de definición en cancha neutral (descenso 2020, jugado en Talca)
NEUTRALES = {("Colo Colo", "CD Universidad De Concepcion", "2021-02-17")}


def temporada(fecha):
    # La temporada 2020 se extendió hasta febrero de 2021 por la pandemia
    if fecha < pd.Timestamp("2021-03-15"):
        return 2020
    return fecha.year


def main(ruta_parquet):
    d = pd.read_parquet(ruta_parquet)
    c = d[d.competition == "chile"].copy()
    c["date"] = pd.to_datetime(c["date"])
    c = c[c["date"] >= FEC_INI]
    c = c.drop_duplicates(["home", "away", "date", "gh", "ga"])

    faltan = (set(c.home) | set(c.away)) - set(EQUIVALENCIA)
    if faltan:
        sys.exit(f"Equipos sin equivalencia: {sorted(faltan)}")

    c["neutral"] = [
        int((h, a, f.strftime("%Y-%m-%d")) in NEUTRALES)
        for h, a, f in zip(c.home, c.away, c.date)
    ]
    base = pd.DataFrame({
        "temporada": c["date"].map(temporada),
        "fecha": c["date"].dt.strftime("%Y-%m-%d"),
        "local": c["home"].map(EQUIVALENCIA),
        "visita": c["away"].map(EQUIVALENCIA),
        "goles_local": c["gh"].astype(int),
        "goles_visita": c["ga"].astype(int),
        "neutral": c["neutral"],
        "fin_partido": c["full_time"],
    }).sort_values(["fecha", "local"])
    base["total_goles"] = base.goles_local + base.goles_visita

    base.to_csv(SALIDA / "resultados_chile_2020_2025.csv", index=False)
    pd.DataFrame(sorted(EQUIVALENCIA.items()), columns=["nombre_fuente", "nombre"]).to_csv(
        SALIDA / "equivalencia_equipos.csv", index=False)

    resumen = base.groupby("temporada").agg(
        partidos=("fecha", "size"),
        equipos=("local", "nunique"),
        desde=("fecha", "min"),
        hasta=("fecha", "max"),
        goles_por_partido=("total_goles", "mean"),
    )
    resumen["pct_local_gana"] = (base.goles_local > base.goles_visita).groupby(base.temporada).mean()
    resumen["pct_empate"] = (base.goles_local == base.goles_visita).groupby(base.temporada).mean()
    print(resumen.round(3).to_string())


if __name__ == "__main__":
    main(sys.argv[1])
