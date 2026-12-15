import click
from flask import Blueprint, current_app

from sqlalchemy import func, select

from config.extensions import db
from planta.models import BIND, Maquina

planta_cli = Blueprint("planta", __name__, cli_group="planta")


@planta_cli.cli.command("init")
def init():
    """Crea las tablas del aserradero en PLANTA_DATABASE_URL (si faltan)."""
    db.create_all(bind_key=BIND)
    click.echo(f"Tablas del aserradero listas en {_safe_url()}")


@planta_cli.cli.command("drop")
@click.confirmation_option(prompt="¿Borrar todas las tablas y datos del aserradero?")
def drop():
    """Borra las tablas del aserradero."""
    db.drop_all(bind_key=BIND)
    click.echo("Tablas del aserradero borradas.")


@planta_cli.cli.command("url")
def url():
    """Muestra la URL de la base del aserradero, para usarla con datafaker."""
    click.echo(current_app.config["SQLALCHEMY_BINDS"][BIND])


@planta_cli.cli.command("contar")
def contar():
    """Muestra cuántas máquinas hay (0 si la base está vacía)."""
    click.echo(db.session.execute(select(func.count()).select_from(Maquina)).scalar_one())


def _safe_url():
    return db.engines[BIND].url.render_as_string(hide_password=True)
