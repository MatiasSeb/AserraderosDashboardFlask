# Aserraderos Dashboard

[![CI](https://github.com/MatiasSeb/AserraderosDashboardFlask/actions/workflows/ci.yml/badge.svg)](https://github.com/MatiasSeb/AserraderosDashboardFlask/actions/workflows/ci.yml)
[![Licencia MIT](https://img.shields.io/badge/licencia-MIT-blue.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)

App web en Flask para mirar en vivo un aserradero: el estado de cada máquina, las variables del PLC (rpm, temperatura, vibración, corriente, velocidad de corte), la producción por hora y las alarmas. Trae usuarios con roles y un panel de administración.

Para probarla sin una planta de verdad, se llena con datos realistas usando [flask-db-datafaker](https://pypi.org/project/flask-db-datafaker/), que además puede seguir mandando lecturas nuevas cada 5 segundos.

![Dashboard de planta en vivo con datos de flask-db-datafaker 1.2](docs/img/plataforma.png)

<sub>La página <code>/plataforma</code> con los datos del plan de ejemplo (flask-db-datafaker 1.2, con <code>--stream</code>), recibiendo eventos en vivo y con una alarma ya reconocida.</sub>

## Lo más rápido: Docker

```sh
git clone https://github.com/MatiasSeb/AserraderosDashboardFlask.git
cd AserraderosDashboardFlask
docker compose up --build
```

Abre <http://localhost:8000>, crea el administrador y entra a **Planta**. Compose levanta tres cosas:

- `db`: MySQL 8.4 con dos bases, `aserraderos_app` (usuarios y ajustes) y `planta` (datos del aserradero).
- `app`: la app con gunicorn en el puerto 8000. Aplica las migraciones sola.
- `datos`: llena `planta` una vez con el plan de datafaker y después manda 12 lecturas cada 5 s. Si la base ya tiene datos, no la vuelve a llenar.

Para levantar solo la app y la base, sin datos de ejemplo: `docker compose up --build app`.

Puedes cambiar estas variables con un archivo `.env` al lado de `docker-compose.yml`:

| Variable | Por defecto | Para qué |
|---|---|---|
| `SECRET_KEY` | vacía (clave temporal) | firma sesiones y formularios; ponle una fija para no perder sesiones al reiniciar |
| `MYSQL_PASSWORD` | `aserraderos` | clave del usuario de MySQL de la app |
| `MYSQL_ROOT_PASSWORD` | `root` | clave de root de MySQL |
| `APP_PORT` | `8000` | puerto donde queda la app |

Para empezar de cero: `docker compose down -v`.

## Sin Docker

Necesitas Python 3.11 o más nuevo.

```sh
git clone https://github.com/MatiasSeb/AserraderosDashboardFlask.git
cd AserraderosDashboardFlask/flask-app
python -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # y pon una SECRET_KEY
flask --app index run
```

Sin más configuración, todo queda en SQLite dentro de `flask-app/instance/` y las migraciones se aplican al arrancar. La primera vez que entras te pide crear el administrador.

### Llenar la planta con datos

```sh
pipx install "flask-db-datafaker>=1.2"   # una vez
cd ..                                    # a la raíz del repo
scripts/llenar_planta.sh                 # en Windows: .\scripts\llenar_planta.ps1
scripts/llenar_planta.sh --stream        # y después sigue mandando lecturas cada 5 s
```

El plan (`datafaker/plan.toml`) deja 3 líneas, 12 máquinas, 5.000 lecturas (una cada 5 s terminando ahora), 600 registros de producción (cada 15 min) y 40 alarmas de la última semana, siempre iguales gracias a la semilla. Cada máquina tiene su propia señal y las fechas van en UTC, como espera el dashboard; para eso hace falta datafaker 1.2 o más nuevo. Con `--si-vacia` solo llena si todavía no hay máquinas. También puedes abrir la web de datafaker (`datafaker`), conectarte a la misma base y cargar el plan en la página de cada tabla.

## Configuración

Todo se configura con variables de entorno o con `flask-app/.env` (ver `flask-app/.env.example`):

| Variable | Por defecto | Para qué |
|---|---|---|
| `SECRET_KEY` | clave temporal | firma sesiones y formularios |
| `DATABASE_URL` | `sqlite:///instance/aserraderos.db` | usuarios, roles, conexiones y ajustes. Para MySQL: `mysql+pymysql://usuario:clave@host:3306/aserraderos_app` |
| `PLANTA_DATABASE_URL` | `sqlite:///instance/planta.db` | datos del aserradero que lee el dashboard y llena datafaker |
| `AUTO_MIGRATE` | `1` | con `0`, la app no aplica migraciones al arrancar |
| `FLASK_DEBUG` | `0` | modo debug al correr `python index.py` |
| `PLANTA_ZONA_HORARIA` | `America/Santiago` | zona horaria de la planta, para los turnos del OEE |
| `PLANTA_TURNOS` | `06:00,14:00,22:00` | hora local en que parte cada turno (A, B, C…) |
| `PLANTA_SSE_MAX` | `4` | pestañas que pueden recibir eventos en vivo a la vez por proceso; las demás consultan cada 5 s. Con `0` se apagan los eventos |

Las variables antiguas `DB_USER`, `DB_PWD`, `DB_HOSTNAME`, `DB_PORT` y `DB_USERS_DBNAME` siguen funcionando si no defines `DATABASE_URL`.

## Qué trae

**Planta** (`/plataforma`): máquinas operando, volumen y rechazo de las últimas 24 h, alarmas abiertas, una tarjeta por máquina con su estado y una mini curva de rpm, la tendencia de la variable que elijas (15 min a 24 h) con su umbral, y la producción por hora.

- Se actualiza sola apenas llegan datos nuevos: el servidor avisa por eventos en vivo (SSE) y la página recién ahí pide los datos. Si no hay cupo para eventos, vuelve a consultar cada 5 segundos.
- Cada alarma abierta se puede **reconocer** (queda "Vista por" quién y cuándo, y sigue abierta) o **cerrar** (pide confirmar en el mismo botón y la marca como resuelta). Quién hizo qué queda en la base de la app.
- La tendencia y la producción se descargan en **CSV** (separado por `;`, se abre directo en Excel). El de la tendencia trae todas las lecturas de la ventana, sin reducir puntos.
- **Filtro por línea** arriba a la derecha: se aplica a KPIs, máquinas, alarmas, producción y OEE, y queda en la URL (`?linea=ID`).
- **OEE por turno** de cada máquina y de toda la planta (o la línea) en los últimos 3 turnos. Pasa el mouse por una celda para ver disponibilidad, rendimiento y calidad.

**Detalle de máquina** (`/plataforma/maquina/<id>`, botón *Detalle* en la tendencia o el nombre en las alarmas y el OEE): valores actuales con sus umbrales, las 5 variables a la vez (cada una con su CSV), OEE de los últimos 6 turnos, sus alarmas y su producción por hora.

![Detalle de una máquina](docs/img/maquina.png)

**Cómo se calcula el OEE**: disponibilidad × rendimiento × calidad, por turno en hora local (`PLANTA_TURNOS`, `PLANTA_ZONA_HORARIA`).

- *Disponibilidad*: lecturas en "operando" sobre las del turno, sin contar "mantencion" (parada planificada). Con menos de 10 lecturas en el turno no se calcula.
- *Rendimiento*: volumen producido sobre lo que debió producir a su capacidad en las horas que operó (tope 100 %). La capacidad se carga en **Umbrales**; si no, se usa la *demostrada*: el percentil 95 del volumen por hora de la máquina en los últimos 7 días.
- *Calidad*: 1 menos el rechazo, ponderado por volumen.
- Si falta alguna de las tres, el OEE queda en "–" en vez de inventar un número.

Con los datos de ejemplo el OEE sale bajo: datafaker reparte la producción al azar entre las máquinas, así que cada una produce mucho menos que su mejor hora.

**Administración** (solo admin):

- **Usuarios**: crear, editar y borrar, con rol Admin o Normal. No deja borrar tu propia cuenta ni quedarse sin administradores.
- **Conexiones**: bases MySQL o MariaDB guardadas (sin la contraseña).
- **Probar conexión**: se conecta a una de ellas y lista sus tablas. No cambia de dónde lee el dashboard.
- **Umbrales**: umbral de temperatura, vibración y corriente, y capacidad en m³/h, para toda la planta y por máquina. Una celda vacía usa el valor por defecto.

### API

Rutas JSON que usa el dashboard. Todas piden sesión iniciada, y los `POST` además el token CSRF de la página en la cabecera `X-CSRFToken`. `serie` y `produccion` aceptan `formato=csv`. `resumen`, `produccion`, `alarmas` y `oee` aceptan `linea_id`, y `produccion`, `alarmas` y `oee` también `maquina_id`.

| Ruta | Qué devuelve |
|---|---|
| `GET /api/planta/resumen` | KPIs y última lectura de cada máquina |
| `GET /api/planta/serie?maquina_id=1&variable=rpm&minutos=60` | puntos de una variable (`rpm`, `temperatura_c`, `vibracion_mm_s`, `corriente_a`, `velocidad_corte_m_min`; ventanas de 15, 60, 360 o 1440 min) |
| `GET /api/planta/produccion?horas=24` | volumen y troncos por hora |
| `GET /api/planta/alarmas?abiertas=1&limite=10` | últimas alarmas, con quién las reconoció o cerró |
| `POST /api/planta/alarmas/<id>/reconocer` | marca la alarma como vista; sigue abierta |
| `POST /api/planta/alarmas/<id>/cerrar` | la marca como resuelta (acepta `{"nota": "..."}`) |
| `GET /api/planta/oee?turnos=3` | OEE por turno de cada máquina y del total (hasta 21 turnos) |
| `GET /api/planta/maquinas/<id>` | datos de una máquina, su última lectura y sus umbrales |
| `GET /api/planta/eventos` | eventos en vivo (SSE): manda `cambio` cada vez que entran lecturas, producción o cambia una alarma |

Las fechas van en UTC con `Z` al final; la página las muestra en tu hora local.

### Comandos

```sh
flask --app index db upgrade        # migraciones de la base de la app
flask --app index planta init       # crea las tablas del aserradero si faltan
flask --app index planta url        # URL de la base del aserradero (para datafaker)
flask --app index planta contar     # cuántas máquinas hay
flask --app index planta drop       # borra las tablas del aserradero
```

## Estructura

```
flask-app/
  app.py, index.py      fábrica de la app y punto de entrada
  config/               extensiones y lectura de variables de entorno
  models/, controllers/, routes/, forms/   usuarios, roles, conexiones y ajustes
  planta/               esquema del aserradero, consultas del dashboard, API y comandos
  templates/, static/   páginas, tema (static/css/app.css) y scripts
  migrations/           migraciones de Alembic de la base de la app
  tests/                pytest
datafaker/plan.toml     plan de flask-db-datafaker
docs/img/               capturas para el README
scripts/                llenar_planta.sh y .ps1
docker/                 inicio de MySQL para compose
```

Hecha con [Flask](https://flask.palletsprojects.com/), [Flask-SQLAlchemy](https://flask-sqlalchemy.palletsprojects.com/), [Flask-Migrate](https://flask-migrate.readthedocs.io/), [Flask-Login](https://flask-login.readthedocs.io/), [Flask-WTF](https://flask-wtf.readthedocs.io/), [Flask-Bcrypt](https://flask-bcrypt.readthedocs.io/), [Bootstrap 5](https://getbootstrap.com/) y [Chart.js](https://www.chartjs.org/).

## Tests

```sh
cd flask-app
pip install -r requirements-dev.txt
python -m pytest
```

El CI corre los tests en Python 3.11, 3.12 y 3.13, aplica las migraciones contra MySQL 8.4, llena la base con datafaker y construye la imagen Docker.

## Contribuir

Mira [CONTRIBUTING.md](CONTRIBUTING.md). Los cambios van anotados en [CHANGELOG.md](CHANGELOG.md) y los problemas de seguridad se reportan como dice [SECURITY.md](SECURITY.md).

## Licencia

[MIT](LICENSE) © Matias Bustos Lagos
