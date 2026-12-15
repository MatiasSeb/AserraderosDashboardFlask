from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user, login_required, logout_user

from config.extensions import db, login_manager
from controllers.userController import (
    LOGIN_OK,
    admin_exists,
    createUser,
    deleteUser,
    firstRegister,
    getUserByID,
    getUsers,
    is_last_admin,
    is_taken,
    loginUser,
    updateUser,
)
from forms.forms import CreateUserForm, DeleteForm, EditUserForm, FirstRegistrationForm, LoginForm
from models.userModels import Role, User
from routes.decorators import admin_required

userRoutes = Blueprint("userRoutes", __name__)


@login_manager.user_loader
def load_user(_id):
    try:
        return db.session.get(User, int(_id))
    except (TypeError, ValueError):
        return None


def _role_choices():
    return [(str(role.id), role.role_name) for role in Role.query.order_by(Role.id).all()]


def _flash_form_errors(form):
    for field, errors in form.errors.items():
        label = getattr(form, field).label.text if hasattr(form, field) else field
        for error in errors:
            flash(f"{label}: {error}", "danger")


@userRoutes.route("/")
def home():
    if not admin_exists():
        return redirect(url_for("userRoutes.first_register"))
    if current_user.is_authenticated:
        return redirect(url_for("userRoutes.pasarela"))
    return redirect(url_for("userRoutes.login"))


@userRoutes.route("/login", methods=["GET", "POST"])
def login():
    if not admin_exists():
        return redirect(url_for("userRoutes.first_register"))
    form = LoginForm()
    if form.validate_on_submit():
        result, user = loginUser(form.email.data, form.pwd.data)
        if result == LOGIN_OK:
            flash(f"Bienvenido, {user.username}.", "success")
            return redirect(url_for("userRoutes.pasarela"))
        # Mismo mensaje para email desconocido y contraseña mala.
        flash("Email o contraseña incorrectos.", "danger")
    elif form.is_submitted():
        _flash_form_errors(form)
    return render_template("login.html", form=form)


@userRoutes.route("/first_register", methods=["GET", "POST"])
def first_register():
    """Registro del primer administrador. Se cierra en cuanto existe uno."""
    if admin_exists():
        return redirect(url_for("userRoutes.login"))
    form = FirstRegistrationForm()
    if form.validate_on_submit():
        if firstRegister(form.username.data, form.email.data, form.pwd.data):
            flash("Administrador creado. Ya puedes iniciar sesión.", "success")
            return redirect(url_for("userRoutes.login"))
        flash("No se pudo crear el administrador.", "danger")
    elif form.is_submitted():
        _flash_form_errors(form)
    return render_template("first_register.html", form=form)


@userRoutes.route("/pasarela")
@login_required
def pasarela():
    return render_template("pasarela.html")


# CRUD de usuarios (solo administradores)
@userRoutes.route("/admin/users", methods=["GET"])
@admin_required
def admin_users():
    choices = _role_choices()
    createuserform = CreateUserForm()
    createuserform.role_id.choices = choices
    edituserform = EditUserForm()
    edituserform.role_id.choices = choices
    return render_template(
        "admin/config_users.html",
        createuserform=createuserform,
        edituserform=edituserform,
        deleteuserform=DeleteForm(),
        usuarios=getUsers(),
        roles=choices,
    )


@userRoutes.route("/admin/users", methods=["POST"])
@admin_required
def create_user():
    form = CreateUserForm()
    form.role_id.choices = _role_choices()
    if form.validate_on_submit():
        if is_taken(form.username.data, form.email.data):
            flash("Ya existe un usuario con ese nombre o email.", "danger")
        elif createUser(form.username.data, form.email.data, form.pwd.data, form.role_id.data):
            flash("Usuario creado.", "success")
    else:
        _flash_form_errors(form)
    return redirect(url_for("userRoutes.admin_users"))


@userRoutes.route("/admin/users/<int:_id>", methods=["POST"])
@admin_required
def update_user(_id):
    user = getUserByID(_id)
    form = EditUserForm()
    form.role_id.choices = _role_choices()
    if form.validate_on_submit():
        new_role = db.session.get(Role, int(form.role_id.data))
        if is_taken(form.username.data, form.email.data, exclude_id=_id):
            flash("Ya existe otro usuario con ese nombre o email.", "danger")
        elif is_last_admin(user) and (new_role is None or new_role.id != user.role_id):
            flash("No puedes quitarle el rol al último administrador.", "danger")
        elif updateUser(_id, form.username.data, form.email.data, form.role_id.data):
            flash("Usuario actualizado.", "success")
    else:
        _flash_form_errors(form)
    return redirect(url_for("userRoutes.admin_users"))


@userRoutes.route("/admin/users/delete_<int:_id>", methods=["POST"])
@admin_required
def delete_user(_id):
    user = getUserByID(_id)
    form = DeleteForm()
    if not form.validate_on_submit():
        _flash_form_errors(form)
    elif user._id == current_user._id:
        flash("No puedes eliminar tu propio usuario.", "danger")
    elif is_last_admin(user):
        flash("No puedes eliminar al último administrador.", "danger")
    elif deleteUser(_id):
        flash("Usuario eliminado.", "success")
    return redirect(url_for("userRoutes.admin_users"))


@userRoutes.route("/logout")
@login_required
def logout():
    email = current_user.email
    logout_user()
    flash(f"Cerraste sesión ({email}).", "info")
    return redirect(url_for("userRoutes.login"))
