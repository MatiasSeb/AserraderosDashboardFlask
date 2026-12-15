# Mini-Database Management System, made with Flask

#### Flask web-app to visualize industrial oriented processes, such as PLC variables from sawmill machineries, saved inside MySQL Databases.
Extesions used in this project:
- SQL ORM: [Flask-SQLalchemy](https://flask-sqlalchemy.palletsprojects.com/en/3.1.x/)
- User auth: [Flask-Login](https://flask-login.readthedocs.io/en/latest/)
- Form integration & security: [Flask-WTF](https://flask-wtf.readthedocs.io/)
- Encrypting and hashing: [Flask-Bcrypt](https://flask-bcrypt.readthedocs.io/)
- Socket and Push events: [Flask-SocketIO](https://flask-socketio.readthedocs.io/en/latest)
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

## Tests

```sh
cd flask-app
pip install -r requirements-dev.txt
python -m pytest
```
