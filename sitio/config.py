"""Constantes del sitio. Los valores que cambian según el despliegue se leen del entorno."""
from __future__ import annotations

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

LIGA = "CHI"
NOMBRE_LIGA = "Primera División de Chile"
NOMBRE_SITIO = "Modelo XG Chile"
BASE_URL_DEFECTO = "https://velezcanizares.github.io/modelo-xg"
# App pública de Streamlit (README de app/LEEME.md). Se puede cambiar con la variable de entorno URL_APP.
URL_APP_DEFECTO = "https://modelo-xg-chile.streamlit.app"
URL_REPO = "https://github.com/velezcanizares/modelo-xg"
ZONA = "America/Santiago"
# Partidos ya jugados que también tienen previa (últimas jornadas), para que los links no mueran el día del partido.
JORNADAS_JUGADAS = 2
DIAS_SIN_JORNADA_JUGADOS = 14
LINEA_TARJETAS_ARBITRO = 4.5
CARPETA_ESTATICA = Path(__file__).resolve().parent / "estatico"
CARPETA_PLANTILLAS = Path(__file__).resolve().parent / "plantillas"
LADO_ESCUDO_PX = 64  # los escudos se reducen a 64×64 (se muestran a 28–44 px)


def url_app() -> str:
    """URL pública de la app de Streamlit, sin barra final."""
    return (os.environ.get("URL_APP") or URL_APP_DEFECTO).rstrip("/")
