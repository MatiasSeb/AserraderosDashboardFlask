import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import create_app  # noqa: E402
from config.extensions import db  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    for var in ("DATABASE_URL", "PLANTA_DATABASE_URL", "DB_HOSTNAME", "SECRET_KEY"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("SECRET_KEY", "test")
    app = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.db'}",
            "SQLALCHEMY_BINDS": {"planta": f"sqlite:///{tmp_path / 'planta.db'}"},
        }
    )
    yield app
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


ADMIN = {"username": "admin", "email": "admin@test.com", "pwd": "adminpass1", "c_pwd": "adminpass1"}


@pytest.fixture
def admin_client(client):
    client.post("/first_register", data=ADMIN)
    client.post("/login", data={"email": ADMIN["email"], "pwd": ADMIN["pwd"]})
    return client
