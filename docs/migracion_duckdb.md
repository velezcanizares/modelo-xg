# Migración de Supabase a DuckDB + MotherDuck (plan para el agente que la ejecute)

Documento completo, con el instructivo para Mario y el diagrama: https://claude.ai/artifact/Pf1DWZNit54JAvXVi4iPAF
Decisión de Mario (2026-12-06): **DuckDB local + MotherDuck**. Responder a Mario en español.

## Arquitectura

| Base | Qué guarda | Quién escribe |
|---|---|---|
| MotherDuck `md:goles` (variable `GOLES_DB`) | Las 18 tablas que hoy están en Supabase | GitHub Actions, botón «Actualizar datos» de la app, scripts del Mac |
| Disco externo `/Volumes/<disco>/goles/goles.duckdb` (variable `GOLES_DB_LOCAL`) | Copia completa de MotherDuck + tablas grandes solo locales | Solo el Mac |

Cada tabla se escribe en un solo lugar. Lo grande que haga falta en la web se sube resumido.

## Estado (2026-12-06)

- Supabase goles-chile (ref `hytahhpvixllmciwzybc`) está **pausado** (límite de 2 proyectos del plan gratis). Hay que reactivarlo un rato para copiar los datos.
- 18 tablas (`supabase/esquema.sql` + `supabase/migraciones/001`–`007`), función `reservar_actualizacion` (005) y triggers de `pronosticos_archivo` (006).
- Todo pasa por `supabase/db_supabase.py`; usan el cliente supabase-py directo `modelo/pronosticar.py`, `modelo/archivo.py` y `actualizar.py` (vía `rpc`).
- En la nube: `.github/workflows/pronosticos.yml`, `.github/workflows/sitio.yml` y la app en Streamlit Cloud.

## Ya hecho en esta rama (`duckdb-local`)

- `supabase/db_duckdb.py`: mismas funciones que `db_supabase` sobre DuckDB o `md:`, imitación del cliente supabase-py (select/insert/upsert/update/delete, eq/neq/gt/gte/lt/lte/in_, order/range/limit), `reservar_actualizacion` y reglas del archivo en Python, aviso de disco no conectado, fechas como texto igual que Supabase.
- `supabase/esquema_duckdb.sql`: las 18 tablas traducidas.
- `supabase/migrar_a_duckdb.py`: copia Supabase → DuckDB y compara filas.
- `supabase/db_supabase.py`: delega en DuckDB si hay `GOLES_DB`, ruta guardada o `GOLES_BACKEND=duckdb`; `GOLES_BACKEND=supabase` fuerza Supabase.
- `tests/test_db_duckdb.py` (7 pruebas) y `tests/conftest.py` (fija `GOLES_BACKEND=supabase`). Suite: 1.077 pasan sin `tests/test_fuente_espn.py` (necesita soccerdata). Sin probar contra MotherDuck ni Supabase reales.
- `requirements*.txt`: `duckdb>=1.4.1,<1.6` (versiones que acepta MotherDuck) y `pytz`.

## Fase 1 · Preparación (Mario)

- Instructivo pasos 1–6: disco APFS, permiso de volúmenes extraíbles a Terminal, DuckDB instalado, cuenta y token de MotherDuck, en `~/.zshrc`: `MOTHERDUCK_TOKEN`, `GOLES_DB="md:goles"`, `GOLES_DB_LOCAL=...`.
- Reactivar goles-chile pausando otro proyecto un rato. Preguntar a Mario cuál; no tocar finanzas-hogar sin su permiso.

## Fase 2 · Completar el código

1. `GOLES_DB` = base operativa (`md:goles`), `GOLES_DB_LOCAL` = archivo del disco. Ajustar `ruta()`, `usar_duckdb()`, `resumen()` (mostrar ambas). Quitar `--ruta`/`~/.config/goles/ruta_base.txt` o dejarlos solo para la local.
2. Conexión `md:` reutilizada por proceso (cursores por llamada); abrir/cerrar solo para archivos locales (un escritor por archivo).
3. `MOTHERDUCK_TOKEN` desde `st.secrets` a `os.environ` si falta. Nunca imprimirlo.
4. Nuevo `supabase/sincronizar_local.py`: `md:goles` → `GOLES_DB_LOCAL`, borrar e insertar por tabla en una transacción (no `create or replace ... as`, pierde claves); no tocar tablas solo locales; mostrar filas en ambos lados.
5. Textos que nombran Supabase: `app/app.py` («Falta SUPABASE_SECRET_KEY»), `modelo/pronosticar.py` (líneas 23–24 y 351–352), `sitio/datos.py` (`configurado()`), `app/datos.py` («Fuente: base Supabase»).
6. Workflows `pronosticos.yml` y `sitio.yml`: `GOLES_BACKEND: duckdb`, `GOLES_DB: md:goles`, `MOTHERDUCK_TOKEN: ${{ secrets.MOTHERDUCK_TOKEN }}` y el paso que revisa secretos; dejar lo de Supabase comentado hasta la fase 5.
7. `README.md`, `supabase/LEEME.md`, `CHANGELOG.md` («Sin publicar»).
8. Pruebas: conexión `md:` reutilizada (connect simulado), token desde secrets, `sincronizar_local.py` con dos archivos temporales, disco no conectado con `GOLES_DB_LOCAL`. Tras un fallo, volver a correr solo lo que falló.
9. PR `duckdb-local` → `main` con la lista de verificación de la fase 4.

## Fase 3 · Copiar los datos (Mac, disco conectado)

1. Con `SUPABASE_URL`/`SUPABASE_KEY`: `GOLES_DB="$GOLES_DB_LOCAL" python3 supabase/migrar_a_duckdb.py --respaldo-csv respaldos/supabase-$(date +%Y%m%d)`.
2. Todas las tablas «ok»; si alguna dice «¡DISTINTO!», parar.
3. Subir a MotherDuck (duckdb 1.5): conectar a `md:` y `CREATE DATABASE goles FROM '<archivo local>'` (https://motherduck.com/docs/getting-started/interfaces/client-apis/connect-query-from-python/loading-data-into-md); si no, `ATTACH` del archivo y copiar tabla por tabla sobre `esquema_duckdb.sql`.
4. Comparar filas de las 18 tablas en Supabase, disco y MotherDuck, y partidos y goles por liga y temporada.
5. Volver a pausar goles-chile y reactivar el otro proyecto.

## Fase 4 · Nube

- Secreto `MOTHERDUCK_TOKEN` en GitHub Actions (lo pega Mario).
- Secrets de Streamlit Cloud: `GOLES_BACKEND = "duckdb"`, `GOLES_DB = "md:goles"`, `MOTHERDUCK_TOKEN`.
- Unir el PR con la aprobación de Mario; correr a mano «Pronósticos del modelo» y el workflow del sitio; revisar la app (Tendencias, Equipos, Previa, Pronósticos y «Actualizar datos»); en el Mac `python3 actualizar.py` y `python3 supabase/sincronizar_local.py`.

## Fase 5 · Cierre (dos semanas después)

- Quitar `supabase` de requirements, secretos de Supabase y la delegación (o renombrar a `db.py`).
- Preguntar a Mario antes de borrar goles-chile: no se puede deshacer.

## Vuelta atrás

`GOLES_BACKEND=supabase` (terminal, secrets de Streamlit, workflows) y reactivar goles-chile. Lo escrito en MotherDuck después del cambio habría que copiarlo a mano.

## Riesgos

- MotherDuck acepta duckdb 1.4.1–1.5.6; con 2.x `md:` falla.
- Plan gratis de MotherDuck ~10 GB (fuentes de terceros; confirmar en su página de precios).
- Archivo local: un solo proceso escritor; `db_duckdb` reintenta 60 s.
- Las reglas del archivo y de `reservar_actualizacion` ahora están en Python; SQL a mano en MotherDuck puede saltárselas.
