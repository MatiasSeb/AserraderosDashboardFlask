from conftest import ADMIN

from config.extensions import db
from models.userModels import User


def login(client, email, pwd):
    return client.post("/login", data={"email": email, "pwd": pwd}, follow_redirects=True)


def test_home_sends_to_first_register_without_admin(client):
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/first_register")


def test_first_register_creates_admin_and_closes(client, app):
    response = client.post("/first_register", data=ADMIN, follow_redirects=True)
    assert response.status_code == 200
    assert "Administrador creado".encode() in response.data
    with app.app_context():
        user = User.query.filter_by(email=ADMIN["email"]).one()
        assert user.is_admin
        assert user.password != ADMIN["pwd"]
    # Ya hay admin: el registro inicial queda cerrado.
    response = client.get("/first_register")
    assert response.headers["Location"].endswith("/login")


def test_first_register_rejects_mismatched_passwords(client, app):
    data = dict(ADMIN, c_pwd="otraclave1")
    response = client.post("/first_register", data=data)
    assert response.status_code == 200
    with app.app_context():
        assert User.query.count() == 0


def test_home_redirects_to_login_when_admin_exists(client):
    client.post("/first_register", data=ADMIN)
    response = client.get("/")
    assert response.headers["Location"].endswith("/login")


def test_login_ok_and_bad_password(client):
    client.post("/first_register", data=ADMIN)
    bad = login(client, ADMIN["email"], "malaclave1")
    assert "Email o contraseña incorrectos".encode() in bad.data
    ok = login(client, ADMIN["email"], ADMIN["pwd"])
    assert "Bienvenido, admin".encode() in ok.data


def test_pasarela_requires_login(client):
    client.post("/first_register", data=ADMIN)
    response = client.get("/pasarela")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_logout(admin_client):
    response = admin_client.get("/logout", follow_redirects=True)
    assert "Cerraste sesión".encode() in response.data
    assert admin_client.get("/pasarela").status_code == 302


def test_admin_user_crud(admin_client, app):
    assert admin_client.get("/admin/users").status_code == 200
    response = admin_client.post(
        "/admin/users",
        data={"username": "operador 1", "email": "op@test.com", "pwd": "operador1", "c_pwd": "operador1", "role_id": "2"},
        follow_redirects=True,
    )
    assert "Usuario creado".encode() in response.data
    with app.app_context():
        op = User.query.filter_by(email="op@test.com").one()
        op_id = op._id
        assert not op.is_admin

    response = admin_client.post(
        f"/admin/users/{op_id}",
        data={"username": "operador 2", "email": "op2@test.com", "role_id": "2"},
        follow_redirects=True,
    )
    assert "Usuario actualizado".encode() in response.data
    with app.app_context():
        assert db.session.get(User, op_id).username == "operador 2"

    response = admin_client.post(f"/admin/users/delete_{op_id}", follow_redirects=True)
    assert "Usuario eliminado".encode() in response.data
    with app.app_context():
        assert db.session.get(User, op_id) is None


def test_duplicate_email_is_rejected(admin_client, app):
    response = admin_client.post(
        "/admin/users",
        data={"username": "otro", "email": ADMIN["email"], "pwd": "operador1", "c_pwd": "operador1", "role_id": "2"},
        follow_redirects=True,
    )
    assert "Ya existe un usuario".encode() in response.data
    with app.app_context():
        assert User.query.count() == 1


def test_last_admin_cannot_be_deleted_or_demoted(admin_client, app):
    with app.app_context():
        admin_id = User.query.one()._id
    admin_client.post(f"/admin/users/delete_{admin_id}")
    admin_client.post(f"/admin/users/{admin_id}", data={"username": "admin", "email": ADMIN["email"], "role_id": "2"})
    with app.app_context():
        assert db.session.get(User, admin_id).is_admin


def test_normal_user_cannot_open_admin(admin_client):
    admin_client.post(
        "/admin/users",
        data={"username": "operador", "email": "op@test.com", "pwd": "operador1", "c_pwd": "operador1", "role_id": "2"},
    )
    admin_client.get("/logout")
    login(admin_client, "op@test.com", "operador1")
    assert admin_client.get("/pasarela").status_code == 200
    assert admin_client.get("/admin/users").status_code == 403
    assert admin_client.get("/admin/config_db").status_code == 403
