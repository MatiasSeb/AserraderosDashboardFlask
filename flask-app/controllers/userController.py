from flask_login import login_user

from config.extensions import db
from models.settingModels import GlobalSettings
from models.userModels import ADMIN_ROLE, Role, User

LOGIN_OK = "ok"
LOGIN_BAD_PASSWORD = "bad_password"
LOGIN_NOT_FOUND = "not_found"


def admin_exists():
    role = Role.by_name(ADMIN_ROLE)
    return role is not None and User.query.filter_by(role_id=role.id).first() is not None


def firstRegister(username, email, password):
    """Crea el primer administrador. Solo funciona si aún no hay uno."""
    if not (username and email and password) or admin_exists():
        return False
    admin_role = Role.by_name(ADMIN_ROLE)
    db.session.add(User(username, email, User.generate_password(password), admin_role.id))
    db.session.commit()
    GlobalSettings.update_first_admin_registered()
    return True


def loginUser(email, password):
    user = User.query.filter_by(email=email).first()
    if user is None:
        return LOGIN_NOT_FOUND, None
    if not user.check_password(password):
        return LOGIN_BAD_PASSWORD, None
    login_user(user)
    return LOGIN_OK, user


def getUserByID(_id):
    return db.get_or_404(User, _id)


def getUsers():
    return User.query.order_by(User._id).all()


def is_taken(username, email, exclude_id=None):
    query = User.query.filter((User.username == username) | (User.email == email))
    if exclude_id is not None:
        query = query.filter(User._id != exclude_id)
    return query.first() is not None


def createUser(username, email, password, role_id):
    if not (username and email and password and role_id):
        return None
    user = User(username, email, User.generate_password(password), int(role_id))
    db.session.add(user)
    db.session.commit()
    return user


def updateUser(_id, username, email, role_id):
    user = db.session.get(User, _id)
    if user is None or not (username and email and role_id):
        return False
    user.username = username
    user.email = email
    user.role_id = int(role_id)
    db.session.commit()
    GlobalSettings.update_first_admin_registered()
    return True


def deleteUser(_id):
    user = db.session.get(User, _id)
    if user is None:
        return False
    db.session.delete(user)
    db.session.commit()
    GlobalSettings.update_first_admin_registered()
    return True


def is_last_admin(user):
    if not user.is_admin:
        return False
    return User.query.filter_by(role_id=user.role_id).count() <= 1
