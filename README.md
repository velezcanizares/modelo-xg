# Modelo XG — Estadísticas y pronósticos de fútbol

Aplicación Streamlit de estadísticas de fútbol para Chile, Argentina, Brasil y ligas europeas, con un modelo predictivo propio basado en Poisson, GBM y condición de localía. Pronósticos automáticos diarios vía GitHub Actions.

## Qué incluye

- **Tendencias de liga** — goles, localía, ambos marcan y distribución de goles por jornada con forma móvil configurable.
- **Tablero por equipos** — córners, tarjetas, tiros y faltas comparados con el promedio de la liga e histórico.
- **Jugadores** — goleadores, asistidores y amonestados con minuto y equipo.
- **Posiciones** — tabla de posiciones por temporada y jornada.
- **Pronósticos** — mercados de goles, córners y tarjetas para los próximos partidos, con índice de confiabilidad del modelo.

## Ligas

| Liga | Fuente |
|---|---|
| Primera División de Chile | FBref |
| Liga Profesional Argentina | ESPN |
| Brasileirao | ESPN |
| Premier League (Inglaterra) | ESPN |
| La Liga (España) | ESPN |
| Serie A (Italia) | ESPN |
| Bundesliga (Alemania) | ESPN |
| Ligue 1 (Francia) | ESPN |

## Modelo

Tres tipos de mercados, cada uno con el modelo que mejor calibró en validación walk-forward (2025–2026, 470 partidos):

- **Goles**: Poisson o `liga_condicion` (promedio por localía) según el umbral.
- **Córners**: Poisson para mercados de localía; `liga_condicion` para totales.
- **Tarjetas**: Poisson o `liga_condicion` según el umbral.

La validación usa walk-forward estricto: cada jornada se predice con un modelo entrenado únicamente con fechas anteriores.

## Stack técnico

| Componente | Tecnología |
|---|---|
| App web | [Streamlit](https://streamlit.io) |
| Base de datos | [Supabase](https://supabase.com) (PostgreSQL) |
| Modelo ML | scikit-learn · scipy · Poisson · GBM |
| Datos FBref | [soccerdata](https://github.com/probberechts/soccerdata) |
| Automatización | GitHub Actions (cron diario) |
| Python | 3.12+ |

## Estructura

```
app/                   # Páginas Streamlit
modelo/                # Modelos, variables, validación y pronósticos
supabase/              # Esquema, carga y homologación de equipos
escudos/               # Logos PNG de ~200 equipos
bajar_espn.py          # Descarga partidos desde la API de ESPN
extraer_eventos_fbref.py  # Extrae goles, tarjetas y córners de FBref
actualizar.py          # Actualiza todas las ligas en Supabase
.github/workflows/     # Automatización diaria de pronósticos
```

## Requisitos

```
Python 3.12+
```

```bash
pip install -r requirements.txt          # App y descarga de datos
pip install -r requirements-modelo.txt   # Solo modelo (GitHub Actions)
```

## Variables de entorno

```bash
export SUPABASE_URL="https://<ref>.supabase.co"
export SUPABASE_KEY="sb_publishable_..."      # Solo lectura
export SUPABASE_SECRET_KEY="sb_secret_..."    # Lectura y escritura
```

En Streamlit Cloud, agréguelas en **Settings → Secrets** (formato TOML).

## Uso local

```bash
# Levantar la app
streamlit run app/app.py

# Actualizar datos de todas las ligas ESPN
python actualizar.py

# Generar pronósticos y guardar en Supabase
python -m modelo.pronosticar --guardar

# Validación walk-forward (tarda varios minutos)
python -m modelo.pronosticar --validar
```

## Pronósticos automáticos

El workflow `.github/workflows/pronosticos.yml` corre de martes a domingo a las 08:00 hora de Chile. Entrena el modelo con los datos en Supabase y actualiza los pronósticos de los partidos por jugar. Los lunes incluye además la validación walk-forward.

Requiere tres secretos en **GitHub → Settings → Secrets and variables → Actions**:

| Secreto | Descripción |
|---|---|
| `SUPABASE_URL` | URL del proyecto Supabase |
| `SUPABASE_KEY` | Clave publicable (lectura) |
| `SUPABASE_SECRET_KEY` | Clave secreta (escritura) |

## Tests

```bash
pytest
```

## Escudos

Los logos de equipos se descargan con:

```bash
python bajar_imagenes.py --todos --solo-escudos
```

Se guardan en `escudos/<equipo>.png` y se usan en todos los gráficos y tablas de la app.
