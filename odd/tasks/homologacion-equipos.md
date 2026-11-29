# Homologación de nombres de equipos en Supabase

Supabase (proyecto goles-chile) pasa a ser la fuente de verdad. Todas las tablas deben usar el nombre canónico de cada equipo, tomado de un único catálogo (`equivalencia_equipos`).
Equipo: el orquestador (Opus 5.5, sesión principal) dirige y aprueba; `implementador` (Sonnet 5.5) escribe el código de producción; `explorador` (Haiku 5.5) explora, escribe y corre las pruebas y documenta los cambios. Flujo (L8): una rama por unidad → el explorador prueba → el orquestador revisa → merge local a `main` → push a GitHub (`velezcanizares/modelo-xg`, público).

## Specs

- **S1** (usuario, literal): "arreglemos la inconsistencia en supabase, los nombres deben quedar homologados. Desde ahora en adelante utilizaremos la base"
- **S2** (usuario, literal): "el agente orquestador tiene que ser modelo opus 5.5 y será quien dirija el plan de mejoras y aprobaciones, sonnet 5.5 será quien escriba el código que el agente orquestador diga, se encargará de implementar y un último modelo el explorador con haiku 5.5 que será el que realice pruebas y llevé la documentación de los cambios en la rama main"
- **S3** Catálogo único: `equivalencia_equipos.csv` (columnas `nombre_fuente,nombre`) es la semilla completa. Contiene todas las variantes de `EQUIVALENCIA` (armar_base_chile.py) y de `EQUIVALENCIA_EXTRA` (completar_base_chile.py), más una fila por cada nombre canónico que apunta a sí mismo (por ejemplo `U. de Chile,U. de Chile` y `Deportes Concepción,Deportes Concepción`). Un nuevo módulo `equipos.py` es el único lugar que normaliza nombres: `cargar_equivalencias(origen)` con `origen="base"` (lee la tabla `equivalencia_equipos` vía `db_supabase.leer`) o `origen="csv"` (lee la semilla); `normalizar(nombre, equivalencias)`, que ignora tildes, mayúsculas y espacios en los extremos; y `homologar(df, columnas, equivalencias)`, que reemplaza los nombres por el canónico. No quedan diccionarios de equivalencias duplicados en otros scripts, y `armar_base_chile.py` ya no sobrescribe la semilla con una lista parcial.
- **S4** Nombre desconocido: `homologar` lanza `EquipoSinEquivalencia` con el mensaje exacto `Equipos sin equivalencia: [<nombres ordenados>]` (mismo texto que hoy) sin modificar el DataFrame de entrada. Ningún módulo llama a `sys.exit` dentro de funciones reutilizables; solo el `main()` de cada script convierte la excepción en salida con código 1.
- **S5** Homologar al escribir: `bajar_soccerdata.py` y `supabase/cargar_supabase.py` homologan `local`, `visita` (y `equipo` en jugadores) antes de subir a `fbref_calendario`, `jugadores_partido` y `partidos`. Las equivalencias se leen de la base (`origen="base"`); `cargar_supabase.py` sube primero la semilla completa a `equivalencia_equipos`. Antes de cualquier escritura se validan todas las temporadas: si un equipo no tiene equivalencia, el script termina con código 1 sin escribir nada en Supabase.
- **S6** Migración `supabase/homologar_supabase.py`: (a) lee las tablas con nombres de equipo (`partidos`, `fbref_calendario`, `jugadores_partido`, `clima_partidos`, `pronosticos_backtest`: `local`/`visita`; `jugadores_partido` además `equipo`; `estadio_habitual`: `equipo`); (b) antes de escribir, guarda un respaldo CSV de cada tabla en `respaldos/<AAAAMMDD-HHMMSS>/<tabla>.csv`; (c) por defecto (`--simular`) solo muestra cuántas filas cambiarían por tabla, columna y nombre (`crudo -> canónico`) y no escribe nada; (d) con `--aplicar` hace upsert de la semilla completa en `equivalencia_equipos` y actualiza los nombres no canónicos; (e) al final vuelve a leer y verifica que no quede ningún nombre fuera del catálogo; si queda alguno, sale con código 1 y lo lista; (f) si hay nombres sin equivalencia, aborta antes de escribir, con el mensaje de S4 y código 1. Una tabla que no existe se informa y se omite.
- **S7** Pruebas: pytest en `tests/`, sin red ni Supabase (base falsa inyectada). Cubren S3 a S6, incluidos los 11 nombres crudos que hoy hay en la base: `CD Limache`, `D. Concepción`, `Dep. Copiapó`, `Deportes Concepción`, `Iquique`, `La Serena`, `U Concepción`, `Univ. de Chile`, `Universidad Católica`, `Universidad de Chile` y `Universidad de Concepción`. Comando: `.venv/bin/python -m pytest -q`.
- **S8** Documentación: `CHANGELOG.md` (nuevo) registra cada unidad; `supabase/LEEME.md` explica el catálogo, que la base es la fuente de verdad y cómo usar `homologar_supabase.py` (primero `--simular`, después `--aplicar`).
- **S9** La ejecución contra Supabase la hace el usuario con su clave secreta (no está en este entorno y nunca se escribe en el código): primero `--simular`, revisión del resultado y, con su OK, `--aplicar`.

## Tasks

| ID | Specs | Ruta | Estado | Commit |
|---|---|---|---|---|
| T0 | S2 | orquestador: git init, .gitignore, requirements.txt, agentes `.pi/agents/` | hecho | — |
| T1 | S3, S4, S7, S8 | explorador RED → implementador → explorador GREEN + docs | hecho (32 passed; diferencial idéntico) | a8bf0c1 (rama feat/catalogo-equipos, en main) |
| T2 | S5, S7, S8 | explorador RED → implementador → explorador GREEN + docs | hecho (56 passed) | rama feat/homologar-al-escribir |
| T3 | S6, S7, S8 | explorador RED → implementador → explorador GREEN + docs (Risk: item 1) | pendiente | — |
| T4 | S9 | usuario corre `--simular` y luego `--aplicar`; el orquestador verifica | pendiente | — |

## Log

- **L1** (usuario): "Analiza este proyecto y explícame brevemente qué hace, cómo está organizado y qué mejorarías. Antes de modificar o borrar archivos, muéstrame el plan y espera mi aprobación."
- **L2** (usuario): "respecto a las dudas técnicas: 1 arreglemos la inconsistencia en supabase, los nombres deben quedar homologados. Desde ahora en adelante utilizaremos la base"
- **L3** (usuario, cuestionario): plan aprobado ("Aprobado, ejecutalo"); sobre fbref_calendario preguntó "que significa que sea cruda?". Se le explicó y se recomendó homologar todas las tablas.
- **L4** (usuario): "Realiza el plan, pero quiero que el equipo se componga de dos flujos: [S2]". Se toma como aprobación del plan completo, incluida la homologación de `fbref_calendario`.
- **L5** Evidencia: en este entorno no están definidas `SUPABASE_URL` ni `SUPABASE_KEY`; el directorio no era un repositorio git (se inicializó en `main`); no hay identidad git configurada.
- **L6** Modelos verificados con `$PI_MODEL`: explorador `claude-haiku-5-5`, implementador `claude-sonnet-5-5`, orquestador `claude-opus-5-5`.
- **L7** (usuario, sobre la identidad git): "ayudame a configurar git".
- **L8** (usuario): "haz el commit inicial, trabaja con ramas y una vez probado por el explorador, se revisa y se sube a main, hay que ir llevando los cambios en github". Identidad global: Mario Velez <maveca95@gmail.com>. Cuestionario: repo público `velezcanizares/modelo-xg`; "Merge local y push de main". Commit inicial 7b0bc81. T1 son 555 líneas en un solo commit (incluye 296 de pruebas); se acepta como una unidad.
