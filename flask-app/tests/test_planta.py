from sqlalchemy import inspect

from config.extensions import db
from planta.models import BIND

TABLAS = {"lineas", "maquinas", "lecturas", "produccion", "alarmas"}


def test_planta_tables_exist_after_start(app):
    with app.app_context():
        assert TABLAS <= set(inspect(db.engines[BIND]).get_table_names())
        # No se mezclan con las tablas de la app.
        assert not TABLAS & set(inspect(db.engine).get_table_names())


def test_planta_cli_init_and_url(app, tmp_path):
    runner = app.test_cli_runner()
    result = runner.invoke(args=["planta", "init"])
    assert result.exit_code == 0
    assert "Tablas del aserradero listas" in result.output
    result = runner.invoke(args=["planta", "url"])
    assert result.output.strip() == f"sqlite:///{tmp_path / 'planta.db'}"


def test_planta_url_from_env(tmp_path, monkeypatch):
    from config.settings import planta_url

    monkeypatch.delenv("PLANTA_DATABASE_URL", raising=False)
    assert planta_url(str(tmp_path)).endswith("planta.db")
    monkeypatch.setenv("PLANTA_DATABASE_URL", "mysql://u:p@h/planta")
    assert planta_url(str(tmp_path)) == "mysql+pymysql://u:p@h/planta"


def test_planta_cli_contar(app):
    runner = app.test_cli_runner()
    assert runner.invoke(args=["planta", "contar"]).output.strip() == "0"
