"""Aviso de juego responsable: texto único y función que lo muestra (usada por app/app.py y las páginas).

Las pruebas comparan contra ``TEXTO``; cambiar el aviso se hace aquí y en un solo lugar.
Streamlit se importa recién al mostrar el aviso, así que ``TEXTO`` se puede leer sin tenerlo instalado
(lo usa el generador del sitio estático, ``sitio/``).
"""
TEXTO = ("**Juego responsable.** Esto es solo un modelo estadístico: estima probabilidades con datos de partidos "
         "pasados, no refleja con certeza la realidad ni predice el futuro. No son garantías ni recomendaciones de "
         "apuesta. Si apuestas, hazlo solo si eres mayor de 18 años, con dinero que puedas perder, y pide ayuda si "
         "deja de ser solo entretenimiento.")
TEXTO_CORTO = "Solo un modelo estadístico: no predice el futuro. Juega responsablemente · +18"
# Para el sitio, que ya muestra la insignia «+18» al lado del texto.
TEXTO_CORTO_SITIO = "Solo un modelo estadístico: no predice el futuro. Juega responsablemente."


def aviso(destino=None) -> None:
    """Muestra el aviso en pantalla (``st.caption``, discreto) o en el ``destino`` indicado (p. ej. la barra lateral)."""
    import streamlit as st  # noqa: PLC0415 - perezoso: el generador del sitio (sitio/) importa TEXTO sin Streamlit
    (destino or st).caption(TEXTO)
