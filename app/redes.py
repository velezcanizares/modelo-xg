"""Links a las redes del autor (X y LinkedIn), arriba de cada página y al centro.

Un título minimalista ("Visita mis redes sociales") y debajo los logos en negro; X va solo con su logo y
LinkedIn con logo y nombre.
"""

REDES = [
    ("X", "https://x.com/sense_char", False,
     '<path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835'
     'L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/>'),
    ("LinkedIn", "https://www.linkedin.com/in/mariovelez1995/", True,
     '<path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939'
     'v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286z'
     'M5.337 7.433a2.062 2.062 0 1 1 0-4.124 2.062 2.062 0 0 1 0 4.124zM7.119 20.452H3.555V9h3.564z'
     'M22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 '
     '22.271V1.729C24 .774 23.2 0 22.222 0z"/>'),
]


def html_redes() -> str:
    """HTML centrado: título y un link por red (logo SVG negro, más el nombre si corresponde)."""
    links = "".join(
        f'<a href="{url}" target="_blank" rel="noopener noreferrer" aria-label="{nombre}" title="{nombre}" '
        'style="display:inline-flex;align-items:center;gap:8px;color:#000;text-decoration:none;'
        'font-size:1rem;font-weight:600">'
        f'<svg width="28" height="28" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">{icono}</svg>'
        + (f'<span>{nombre}</span>' if con_texto else "") + '</a>'
        for nombre, url, con_texto, icono in REDES)
    titulo = ('<div style="font-size:0.72rem;font-weight:300;letter-spacing:0.25em;text-transform:uppercase;'
              'color:#556070">Visita mis redes sociales</div>')
    return ('<div style="display:flex;flex-direction:column;align-items:center;gap:8px;margin:-3.5rem 0 1rem">'
            f'{titulo}<div style="display:flex;justify-content:center;align-items:center;gap:28px">{links}</div>'
            '</div>')
