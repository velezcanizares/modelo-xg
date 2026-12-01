"""Links a las redes del autor (X y LinkedIn), arriba de cada página y al centro, con ícono y texto."""

REDES = [
    ("X", "https://x.com/sense_char",
     '<path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835'
     'L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/>'),
    ("LinkedIn", "https://www.linkedin.com/in/mariovelez1995/",
     '<path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939'
     'v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286z'
     'M5.337 7.433a2.062 2.062 0 1 1 0-4.124 2.062 2.062 0 0 1 0 4.124zM7.119 20.452H3.555V9h3.564z'
     'M22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 '
     '22.271V1.729C24 .774 23.2 0 22.222 0z"/>'),
]


def html_redes() -> str:
    """HTML centrado con un link por red (ícono SVG + nombre), que abre en una pestaña nueva."""
    links = "".join(
        f'<a href="{url}" target="_blank" rel="noopener noreferrer" '
        'style="display:inline-flex;align-items:center;gap:6px;color:#1d5fa8;text-decoration:none;'
        'font-size:0.9rem;font-weight:600">'
        f'<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">{icono}</svg>'
        f'<span>{nombre}</span></a>'
        for nombre, url, icono in REDES)
    return f'<div style="display:flex;justify-content:center;gap:24px;margin:-0.5rem 0 0.5rem">{links}</div>'
