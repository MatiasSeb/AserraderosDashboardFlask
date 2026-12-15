from flask_wtf import FlaskForm
from wtforms import IntegerField, PasswordField, SelectField, StringField, SubmitField, widgets
from wtforms.validators import DataRequired, Email, EqualTo, Length, NumberRange, Optional, Regexp

USERNAME_RE = r"^[0-9a-zA-ZáéíóúÁÉÍÓÚñÑüÜ ._-]+$"
USERNAME_MSG = "Usa letras, números, espacios, punto, guion o guion bajo."


def _username(label):
    return StringField(
        label,
        validators=[
            DataRequired(),
            Length(min=3, max=50, message="Debe tener entre 3 y 50 caracteres."),
            Regexp(USERNAME_RE, message=USERNAME_MSG),
        ],
    )


def _new_password():
    return PasswordField(
        "Contraseña",
        validators=[DataRequired(), Length(min=8, max=128, message="Debe tener entre 8 y 128 caracteres.")],
    )


def _confirm():
    return PasswordField(
        "Confirmar contraseña",
        validators=[DataRequired(), EqualTo("pwd", message="Las contraseñas deben ser iguales.")],
    )


# Usuarios
class FirstRegistrationForm(FlaskForm):
    username = _username("Nombre de usuario")
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=50)])
    pwd = _new_password()
    c_pwd = _confirm()
    submit = SubmitField("Crear administrador")


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])
    pwd = PasswordField("Contraseña", validators=[DataRequired()])
    submit = SubmitField("Entrar")


class CreateUserForm(FlaskForm):
    username = _username("Nombre de usuario")
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=50)])
    pwd = _new_password()
    c_pwd = _confirm()
    role_id = SelectField("Rol", choices=[], validators=[DataRequired()])
    submit = SubmitField("Crear usuario")


class EditUserForm(FlaskForm):
    username = _username("Nombre de usuario")
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=50)])
    role_id = SelectField("Rol", choices=[], validators=[DataRequired()])
    submit = SubmitField("Guardar cambios")


# Conexiones a bases de datos
class _ConnForm(FlaskForm):
    connection_name = StringField(
        "Nombre de la conexión",
        validators=[DataRequired(), Length(min=3, max=64, message="Debe tener entre 3 y 64 caracteres.")],
    )
    conn_username = StringField("Usuario", validators=[DataRequired(), Length(max=64)])
    conn_ip = StringField("Host o IP", validators=[DataRequired(), Length(max=64)])
    conn_port = IntegerField(
        "Puerto",
        default=3306,
        validators=[DataRequired(), NumberRange(min=1, max=65535, message="Debe estar entre 1 y 65535.")],
    )
    conn_dbname = StringField("Base de datos", validators=[DataRequired(), Length(max=64)])


class CreateDBConnForm(_ConnForm):
    submit = SubmitField("Crear conexión")


class EditDBConnForm(_ConnForm):
    submit = SubmitField("Guardar cambios")


class SelectDatabaseForm(FlaskForm):
    selected_conn = SelectField("Conexión", choices=[], validators=[DataRequired()])
    db_pwd = PasswordField(
        "Contraseña de la base",
        validators=[Optional()],
        widget=widgets.PasswordInput(hide_value=True),
    )
    submit = SubmitField("Conectar")


class DeleteForm(FlaskForm):
    submit = SubmitField("Eliminar")
