import os
import sys

from datetime import datetime, timedelta, timezone

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import create_app  # noqa: E402
from config.extensions import db  # noqa: E402
from planta.models import Alarma, Lectura, Linea, Maquina, Produccion  # noqa: E402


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


def _ahora():
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


@pytest.fixture
def planta(app):
    """Un poco de datos como los que deja flask-db-datafaker."""
    ahora = _ahora()
    with app.app_context():
        linea = Linea(nombre="Línea A", area="aserrio")
        db.session.add(linea)
        db.session.flush()
        sierra = Maquina(linea_id=linea.id, nombre="Máquina 01", tipo="sierra_huincha", potencia_kw=120, activa=True)
        cepillo = Maquina(linea_id=linea.id, nombre="Máquina 02", tipo="cepilladora", potencia_kw=40, activa=True)
        quieta = Maquina(linea_id=linea.id, nombre="Máquina 03", tipo="canteadora", potencia_kw=30, activa=False)
        db.session.add_all([sierra, cepillo, quieta])
        db.session.flush()
        for i in range(40):
            t = ahora - timedelta(seconds=5 * (39 - i))
            db.session.add(Lectura(maquina_id=sierra.id, registrado_en=t, rpm=900 + i, temperatura_c=60 + i * 0.5,
                                   vibracion_mm_s=3.0, corriente_a=30, velocidad_corte_m_min=60, estado="operando"))
            db.session.add(Lectura(maquina_id=cepillo.id, registrado_en=t, rpm=700, temperatura_c=40,
                                   vibracion_mm_s=2.0, corriente_a=20, velocidad_corte_m_min=40,
                                   estado="alarma" if i == 39 else "operando"))
        for h in range(3):
            db.session.add(Produccion(maquina_id=sierra.id, registrado_en=ahora - timedelta(hours=h),
                                      troncos=10, volumen_m3=5.0, rechazo_pct=2.0))
        db.session.add(Produccion(maquina_id=sierra.id, registrado_en=ahora - timedelta(days=3),
                                  troncos=99, volumen_m3=99.0, rechazo_pct=50.0))
        db.session.add_all([
            Alarma(maquina_id=cepillo.id, registrado_en=ahora, codigo="AL-001", severidad="alta",
                   mensaje="<b>Vibración alta</b>", resuelta=False),
            Alarma(maquina_id=sierra.id, registrado_en=ahora - timedelta(hours=1), codigo="AL-002",
                   severidad="baja", mensaje="Revisar lubricación", resuelta=True),
        ])
        db.session.commit()
        return {"sierra": sierra.id, "cepillo": cepillo.id, "quieta": quieta.id}
