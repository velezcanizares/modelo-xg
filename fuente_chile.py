"""Corte de fuentes de Chile (S3 de odd/tasks/fuente-espn.md): FBref hasta el 2026-11-28, ESPN desde el 2026-11-29.

Único lugar donde vive la fecha de corte; la importan ``actualizar.py`` y ``bajar_espn.py``.
"""
import datetime

FECHA_CORTE_CHI = datetime.date(2026, 11, 29)
# Las planillas (jugadores_partido) de esta temporada de Chile vienen enteras de ESPN, también antes del corte
TEMPORADA_PLANILLAS_ESPN_CHI = 2026
MENSAJE_SOLO_CONSULTA = (f"Chile se carga desde ESPN desde el {FECHA_CORTE_CHI.isoformat()} (FECHA_CORTE_CHI); "
                         "este script quedó solo para consulta.")
