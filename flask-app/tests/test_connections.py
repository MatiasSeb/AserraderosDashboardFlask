import sqlite3

import pytest
from sqlalchemy.exc import OperationalError

import routes.databaseRoute as database_route
from config.extensions import db
from controllers.databaseController import uriDatabaseBuilder
from models.databasesModels import Databases
from models.settingModels import GlobalSettings

CONN = {
    "connection_name": "aserradero norte",
    "conn_username": "plc",
    "conn_ip": "10.0.0.5",
    "conn_port": "33060",
    "conn_dbname": "planta",
}


def test_connection_crud(admin_client, app):
    assert admin_client.get("/admin/config_db").status_code == 200
    response = admin_client.post("/admin/config_db", data=CONN, follow_redirects=True)
    assert "Conexión creada".encode() in response.data
    with app.app_context():
        conn = Databases.query.one()
        conn_id = conn._id
        assert conn.conn_port == "33060"  # puertos de 5 dígitos

    data = dict(CONN, conn_dbname="planta_sur")
    response = admin_client.post(f"/admin/config_db/{conn_id}", data=data, follow_redirects=True)
    assert "Conexión modificada".encode() in response.data
    with app.app_context():
        assert db.session.get(Databases, conn_id).conn_dbname == "planta_sur"

    response = admin_client.post(f"/admin/config_db/delete_{conn_id}", follow_redirects=True)
    assert "Conexión eliminada".encode() in response.data
    with app.app_context():
        assert Databases.query.count() == 0


def test_invalid_port_is_rejected(admin_client, app):
    admin_client.post("/admin/config_db", data=dict(CONN, conn_port="70000"))
    with app.app_context():
        assert Databases.query.count() == 0


def test_url_builder_escapes_password(app):
    with app.app_context():
        conn = Databases(**CONN)
        url = uriDatabaseBuilder(conn, "p@ss:/word")
        assert url.drivername == "mysql+pymysql"
        assert url.port == 33060
        assert url.password == "p@ss:/word"
        assert "p@ss:/word" not in str(url)  # str() oculta la contraseña


def test_data_page_lists_tables(admin_client, app, tmp_path, monkeypatch):
    plant = tmp_path / "externa.db"
    with sqlite3.connect(plant) as con:
        con.execute("CREATE TABLE lecturas (id INTEGER PRIMARY KEY, rpm REAL)")
        con.execute("CREATE TABLE maquinas (id INTEGER PRIMARY KEY, nombre TEXT)")
    monkeypatch.setattr(database_route, "uriDatabaseBuilder", lambda conn, pwd: f"sqlite:///{plant}")

    admin_client.post("/admin/config_db", data=CONN)
    assert admin_client.get("/admin/config_data").status_code == 200
    with app.app_context():
        conn_id = Databases.query.one()._id
    response = admin_client.post("/admin/config_data", data={"selected_conn": str(conn_id), "db_pwd": "x"})
    assert response.status_code == 200
    assert b"lecturas" in response.data and b"maquinas" in response.data
    with app.app_context():
        assert GlobalSettings.get("active_conn") == str(conn_id)


def test_data_page_reports_connection_error(admin_client, app, monkeypatch):
    def boom(url):
        raise OperationalError("SELECT 1", {}, Exception("Can't connect"))

    monkeypatch.setattr(database_route, "getSelectedDatabase", boom)
    admin_client.post("/admin/config_db", data=CONN)
    with app.app_context():
        conn_id = Databases.query.one()._id
    response = admin_client.post("/admin/config_data", data={"selected_conn": str(conn_id), "db_pwd": "x"})
    assert response.status_code == 200
    assert "No se pudo conectar".encode() in response.data


@pytest.mark.parametrize(
    "env, expected",
    [
        ({}, "sqlite:///"),
        ({"DATABASE_URL": "mysql://u:p@h:3306/db"}, "mysql+pymysql://u:p@h:3306/db"),
        ({"DB_HOSTNAME": "h", "DB_USER": "u", "DB_PWD": "p@s", "DB_USERS_DBNAME": "app"}, "mysql+pymysql://u:p%40s@h:3306/app"),
    ],
)
def test_database_url_from_env(env, expected, tmp_path, monkeypatch):
    from config.settings import database_url

    for var in ("DATABASE_URL", "DB_HOSTNAME", "DB_USER", "DB_PWD", "DB_PORT", "DB_USERS_DBNAME"):
        monkeypatch.delenv(var, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    assert database_url(str(tmp_path)).startswith(expected)
