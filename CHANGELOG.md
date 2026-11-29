# Changelog

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Sin publicar]

### Agregado
- Repositorio git en `main` (T0).
- `.gitignore` con entorno virtual, cachés, credenciales (`.env`, `.streamlit/secrets.toml`) y respaldos locales (T0).
- `requirements.txt` con las dependencias de los scripts y de las pruebas (T0).
- Agentes del equipo en `.pi/agents/`: `implementador` (Sonnet 5.5) y `explorador` (Haiku 5.5) (T0).
- Suite de pruebas con pytest en `tests/` (T0).
- `equipos.py`: único módulo que normaliza nombres de equipos, con `cargar_equivalencias`, `normalizar`, `homologar` y la excepción `EquipoSinEquivalencia` (T1).

### Cambiado
- `equivalencia_equipos.csv` es la semilla completa del catálogo: 53 filas, con todas las variantes de `armar_base_chile.py` y `completar_base_chile.py` y una fila por cada nombre canónico que apunta a sí mismo (T1).
- `homologar` lanza `EquipoSinEquivalencia` con el mensaje `Equipos sin equivalencia: [...]` y no modifica el DataFrame de entrada. `completar_base_chile.py` imprime ese mensaje y sale con código 1 (T1).
- `armar_base_chile.py` lee el catálogo desde `equipos.py` y ya no sobrescribe `equivalencia_equipos.csv` con una lista parcial (T1).
- `supabase/cargar_supabase.py` sube primero la semilla completa a `equivalencia_equipos` y homologa `partidos`, `fbref_calendario` y `jugadores_partido` (`local`, `visita` y `equipo`) antes de subir (T2).
- `bajar_soccerdata.py` lee el catálogo desde la base (`cargar_catalogo`) y homologa calendarios y jugadores antes de escribir (T2).
- Si un equipo no tiene equivalencia, `cargar_supabase.py` y `bajar_soccerdata.py` imprimen `Equipos sin equivalencia: [...]`, salen con código 1 y no escriben nada en Supabase. Se valida todo antes de la primera escritura (T2).

### Eliminado
- Diccionarios duplicados `EQUIVALENCIA` (en `armar_base_chile.py`) y `EQUIVALENCIA_EXTRA` (en `completar_base_chile.py`), junto con las funciones `sin_tildes` y `normalizar` de `completar_base_chile.py` (T1).

### Pendiente
- Migración `supabase/homologar_supabase.py` sobre las tablas existentes en Supabase (T3).
