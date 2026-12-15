from flask import Blueprint, flash, redirect, render_template, url_for
from sqlalchemy.exc import SQLAlchemyError

from controllers.databaseController import (
    createConnection,
    deleteConnection,
    getConnections,
    getSelectedDatabase,
    updateConnection,
    uriDatabaseBuilder,
)
from forms.forms import CreateDBConnForm, DeleteForm, EditDBConnForm, SelectDatabaseForm
from models.databasesModels import Databases
from models.settingModels import GlobalSettings
from routes.decorators import admin_required
from routes.userRoute import _flash_form_errors

databaseRoutes = Blueprint("databaseRoutes", __name__)


def _conn_fields(form):
    return (
        form.connection_name.data,
        form.conn_username.data,
        form.conn_ip.data,
        form.conn_port.data,
        form.conn_dbname.data,
    )


@databaseRoutes.route("/admin/config_db")
@admin_required
def admin_config_dbconn():
    return render_template(
        "admin/config_dbconn.html",
        createconnform=CreateDBConnForm(),
        editconnform=EditDBConnForm(),
        deleteconnform=DeleteForm(),
        conns=getConnections(),
    )


@databaseRoutes.route("/admin/config_db", methods=["POST"])
@admin_required
def create_conn():
    form = CreateDBConnForm()
    if form.validate_on_submit() and createConnection(*_conn_fields(form)):
        flash("Conexión creada.", "success")
    else:
        _flash_form_errors(form)
    return redirect(url_for("databaseRoutes.admin_config_dbconn"))


@databaseRoutes.route("/admin/config_db/<int:_id>", methods=["POST"])
@admin_required
def update_conn(_id):
    form = EditDBConnForm()
    if form.validate_on_submit():
        if updateConnection(_id, *_conn_fields(form)):
            flash("Conexión modificada.", "success")
        else:
            flash("No se encontró la conexión.", "danger")
    else:
        _flash_form_errors(form)
    return redirect(url_for("databaseRoutes.admin_config_dbconn"))


@databaseRoutes.route("/admin/config_db/delete_<int:_id>", methods=["POST"])
@admin_required
def delete_conn(_id):
    form = DeleteForm()
    if form.validate_on_submit() and deleteConnection(_id):
        flash("Conexión eliminada.", "success")
    else:
        flash("No se pudo eliminar la conexión.", "danger")
    return redirect(url_for("databaseRoutes.admin_config_dbconn"))


@databaseRoutes.route("/admin/config_data", methods=["GET", "POST"])
@admin_required
def admin_config_data():
    """Prueba una conexión guardada y muestra sus tablas."""
    conns = getConnections()
    dbform = SelectDatabaseForm()
    dbform.selected_conn.choices = [
        (str(c._id), f"{c.connection_name} ({c.conn_username}@{c.conn_ip}:{c.conn_port}/{c.conn_dbname})")
        for c in conns
    ]
    tables = None
    selected = None

    if dbform.validate_on_submit():
        selected = Databases.get_conn_by_id(int(dbform.selected_conn.data))
        if selected is None:
            flash("No se encontró la conexión.", "danger")
        else:
            try:
                tables = getSelectedDatabase(uriDatabaseBuilder(selected, dbform.db_pwd.data))
            except SQLAlchemyError as exc:
                # El mensaje del driver no incluye la contraseña.
                detail = getattr(exc, "orig", None) or exc
                flash(f"No se pudo conectar: {exc.__class__.__name__}: {detail}", "danger")
            else:
                GlobalSettings.set("active_conn", str(selected._id))
                if tables:
                    flash(f"Conectado a {selected.connection_name}.", "success")
                else:
                    flash("La conexión funciona, pero la base no tiene tablas.", "warning")
    elif dbform.is_submitted():
        _flash_form_errors(dbform)

    return render_template(
        "admin/config_data.html", conns=conns, dbform=dbform, tables=tables, selected=selected
    )
