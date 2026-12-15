"""Las páginas rediseñadas se arman bien y usan la base común."""
import re

from test_connections import CONN


def _usa_base(html):
    assert "css/app.css" in html
    assert "js/app.js" in html
    # Nada de los estilos y librerías viejas.
    for viejo in ("styles.css", "register.css", "font-awesome", "jquery"):
        assert viejo not in html


def test_first_register_page(client):
    html = client.get("/first_register").get_data(as_text=True)
    _usa_base(html)
    assert "Crea el administrador" in html
    assert 'autocomplete="new-password"' in html


def test_login_page(client, admin_client):
    admin_client.get("/logout")
    html = client.get("/login").get_data(as_text=True)
    _usa_base(html)
    assert "Iniciar sesión" in html
    assert "data-toggle-pwd" in html
    assert 'class="navbar' not in html


def test_pasarela_for_admin(admin_client):
    html = admin_client.get("/pasarela").get_data(as_text=True)
    _usa_base(html)
    assert "Ver la planta en vivo" in html
    assert "Administración" in html


def test_users_page_actions(admin_client):
    admin_client.post("/admin/users", data={"username": "ana", "email": "ana@test.com", "pwd": "clave1234",
                                            "c_pwd": "clave1234", "role_id": "2"})
    html = admin_client.get("/admin/users").get_data(as_text=True)
    _usa_base(html)
    acciones = re.findall(r'data-form-action="([^"]+)"', html)
    assert "/admin/users/1" in acciones and "/admin/users/delete_1" in acciones
    assert "/admin/users/2" in acciones and "/admin/users/delete_2" in acciones
    # No se ofrece borrar la propia cuenta.
    assert 'title="No puedes eliminar tu propia cuenta"' in html
    # Los datos para el modal van como JSON escapado.
    assert '"email": "ana@test.com"' in html


def test_connections_page_empty_and_filled(admin_client):
    html = admin_client.get("/admin/config_db").get_data(as_text=True)
    _usa_base(html)
    assert "Todavía no hay conexiones guardadas." in html
    admin_client.post("/admin/config_db", data=CONN)
    html = admin_client.get("/admin/config_db").get_data(as_text=True)
    assert "/admin/config_db/delete_1" in html
    assert "10.0.0.5:33060" in html


def test_data_page_without_connections(admin_client):
    html = admin_client.get("/admin/config_data").get_data(as_text=True)
    _usa_base(html)
    assert "No hay conexiones guardadas." in html
