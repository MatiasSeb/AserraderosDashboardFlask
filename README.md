# Mini-Database Management System, made with Flask

#### Flask web-app to visualize industrial oriented processes, such as PLC variables from sawmill machineries, saved inside MySQL Databases.
Extesions used in this project:
- SQL ORM: [Flask-SQLalchemy](https://flask-sqlalchemy.palletsprojects.com/en/3.1.x/)
- User auth: [Flask-Login](https://flask-login.readthedocs.io/en/latest/)
- Form integration & security: [Flask-WTF](https://flask-wtf.readthedocs.io/)
- Encrypting and hashing: [Flask-Bcrypt](https://flask-bcrypt.readthedocs.io/)
- Charts: [Chart.js](https://www.chartjs.org/)
- Email-validator for WTForms: [email-validator](https://pypi.org/project/email-validator/)
- Environment configuration for Flask app: [python-dotenv](https://pypi.org/project/python-dotenv/)
- Testing library: [pytest](https://docs.pytest.org/)

## Cómo levantarla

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

Sin `DATABASE_URL`, la app guarda usuarios y conexiones en SQLite (`flask-app/instance/aserraderos.db`) y aplica las migraciones sola al arrancar. Para usar MySQL o MariaDB, pon por ejemplo `DATABASE_URL=mysql+pymysql://usuario:clave@localhost:3306/aserraderos_app` (la base debe existir).

La primera vez que entras te pide crear el administrador.

## Datos del aserradero con flask-db-datafaker

El dashboard lee una base aparte con los datos de la planta: `lineas`, `maquinas`, `lecturas` (variables del PLC: rpm, temperatura, vibración, corriente, velocidad de corte y estado), `produccion` y `alarmas`. Sale de `PLANTA_DATABASE_URL` o, sin nada, de `flask-app/instance/planta.db`. La app crea esas tablas al arrancar, o puedes crearlas con `flask --app index planta init`.

[flask-db-datafaker](https://github.com/MatiasSeb/flask-db-datafaker) las llena con datos realistas usando el plan de `datafaker/plan.toml`:

```sh
pipx install flask-db-datafaker          # una vez
scripts/llenar_planta.sh                 # en Windows: .\scripts\llenar_planta.ps1
scripts/llenar_planta.sh --stream        # y después sigue mandando lecturas cada 5 s
```

El plan deja 3 líneas, 12 máquinas, 5.000 lecturas (una cada 5 s terminando ahora), 600 registros de producción (cada 15 min) y 40 alarmas de la última semana, siempre iguales gracias a la semilla. También puedes abrir la web de datafaker (`datafaker`), conectarte a la misma base y cargar el plan en la página de cada tabla.

## El dashboard

Entra con tu usuario y abre **Planta** en el menú (`/plataforma`). Muestra:

- máquinas operando, volumen y rechazo de las últimas 24 h y alarmas abiertas;
- una tarjeta por máquina con su estado, rpm, temperatura y vibración, y una mini curva de rpm;
- la tendencia de la variable que elijas (15 min a 24 h), con la línea de umbral cuando la variable tiene uno;
- la producción por hora y las alarmas sin resolver.

Se refresca sola cada 5 segundos, así que con `scripts/llenar_planta.sh --stream` corriendo se ve moverse. Los datos salen de una API JSON de solo lectura que también puedes usar aparte (todas piden sesión iniciada):

| Ruta | Qué devuelve |
|---|---|
| `GET /api/planta/resumen` | KPIs y última lectura de cada máquina |
| `GET /api/planta/serie?maquina_id=1&variable=rpm&minutos=60` | puntos de una variable (`rpm`, `temperatura_c`, `vibracion_mm_s`, `corriente_a`, `velocidad_corte_m_min`; ventanas de 15, 60, 360 o 1440 min) |
| `GET /api/planta/produccion?horas=24` | volumen y troncos por hora |
| `GET /api/planta/alarmas?abiertas=1&limite=10` | últimas alarmas |

Las fechas van en UTC con `Z` al final; la página las muestra en tu hora local. La página **Probar conexión** del administrador es aparte: sirve para revisar otras bases MySQL y no cambia de dónde lee el dashboard.

## Tests

```sh
cd flask-app
pip install -r requirements-dev.txt
python -m pytest
```
