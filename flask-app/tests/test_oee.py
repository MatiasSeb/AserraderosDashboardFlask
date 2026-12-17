from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from config.extensions import db
from planta import oee as modulo
from planta.models import Lectura, Linea, Maquina, Produccion

SANTIAGO = ZoneInfo("America/Santiago")


def test_turnos_hasta_en_hora_local():
    zona, inicios = SANTIAGO, [datetime.strptime(t, "%H:%M").time() for t in ("06:00", "14:00", "22:00")]
    # 2026-12-16 15:30 UTC = 12:30 en Santiago (verano, UTC-3): turno A (06-14).
    turnos = modulo.turnos_hasta(datetime(2026, 12, 16, 15, 30), 4, zona, inicios)
    assert [t[0] for t in turnos] == ["A", "B", "C", "A"]
    nombre, ini, fin = turnos[-1]
    assert ini == datetime(2026, 12, 16, 9, 0) and fin == datetime(2026, 12, 16, 17, 0)
    # El turno C cruza la medianoche local.
    assert turnos[-2][1:] == (datetime(2026, 12, 16, 1, 0), datetime(2026, 12, 16, 9, 0))


def test_percentil():
    assert modulo._percentil([], 0.95) is None
    assert modulo._percentil([10.0], 0.95) == 10.0
    assert modulo._percentil([0.0, 10.0], 0.5) == 5.0


@pytest.fixture
def turno_controlado(app):
    """Una máquina en el turno A del 16-12 (09:00-17:00 UTC) con datos que dan números redondos.

    Lecturas cada 6 min desde las 09:00 hasta las 17:00 (80): 60 operando,
    10 en mantención, 10 detenida → disponibilidad 60/70. La última lectura a
    las 16:54, así el turno se cuenta casi completo (7,9 h).
    """
    app.config.update(PLANTA_ZONA_HORARIA="America/Santiago", PLANTA_TURNOS="06:00,14:00,22:00")
    with app.app_context():
        linea = Linea(nombre="Línea A", area="aserrio")
        db.session.add(linea)
        db.session.flush()
        m = Maquina(linea_id=linea.id, nombre="Sierra", tipo="sierra_huincha", potencia_kw=100, activa=True)
        db.session.add(m)
        db.session.flush()
        ini = datetime(2026, 12, 16, 9, 0)
        for i in range(80):
            estado = "operando" if i < 60 else "mantencion" if i < 70 else "detenida"
            db.session.add(Lectura(maquina_id=m.id, registrado_en=ini + timedelta(minutes=6 * i), rpm=900,
                                   temperatura_c=50, vibracion_mm_s=3, corriente_a=30, velocidad_corte_m_min=60,
                                   estado=estado))
        # 4 registros de 10 m³ en horas distintas, 5 % de rechazo.
        for h in range(4):
            db.session.add(Produccion(maquina_id=m.id, registrado_en=ini + timedelta(hours=h), troncos=10,
                                      volumen_m3=10.0, rechazo_pct=5.0))
        db.session.commit()
        return m.id


def _turno_a(client, **params):
    q = "&".join(f"{k}={v}" for k, v in params.items())
    datos = client.get(f"/api/planta/oee?turnos=1&{q}").get_json()
    assert datos["zona_horaria"] == "America/Santiago"
    (turno,) = datos["turnos"]
    assert turno["nombre"] == "A" and turno["inicio"] == "2026-12-16T09:00:00Z"
    return turno


def test_oee_con_capacidad_demostrada(admin_client, turno_controlado):
    turno = _turno_a(admin_client)
    (m,) = turno["maquinas"]
    assert m["disponibilidad"] == round(60 / 70, 4)
    assert m["calidad"] == 0.95
    # Capacidad demostrada: p95 de horas de 10 m³ = 10 m³/h.
    assert m["capacidad_m3_h"] == 10.0 and m["capacidad_origen"] == "demostrada"
    horas = 7.9 * 60 / 70
    assert m["horas_operando"] == round(horas, 2)
    assert m["rendimiento"] == round(40 / (10 * horas), 4)
    assert m["oee"] == round((60 / 70) * (40 / (10 * horas)) * 0.95, 4)
    assert turno["planta"]["oee"] == m["oee"]


def test_oee_con_capacidad_configurada(admin_client, turno_controlado):
    admin_client.post("/admin/maquinas", data={f"p-{turno_controlado}-capacidad_m3_h": "20"})
    (m,) = _turno_a(admin_client)["maquinas"]
    assert m["capacidad_m3_h"] == 20.0 and m["capacidad_origen"] == "configurada"
    assert m["rendimiento"] == round(40 / (20 * 7.9 * 60 / 70), 4)


def test_oee_sin_lecturas_no_inventa(app, admin_client, turno_controlado):
    with app.app_context():
        db.session.query(Lectura).delete()
        db.session.commit()
    (m,) = _turno_a(admin_client)["maquinas"]
    assert m["disponibilidad"] is None and m["oee"] is None
    assert m["calidad"] == 0.95


def test_oee_filtros(admin_client, turno_controlado):
    assert _turno_a(admin_client, maquina_id=turno_controlado)["maquinas"][0]["id"] == turno_controlado
    assert _turno_a(admin_client, maquina_id=9999)["maquinas"] == []


def test_oee_requiere_login(client):
    assert client.get("/api/planta/oee").status_code == 302


def test_oee_con_pocas_lecturas_no_calcula_disponibilidad(app, admin_client, turno_controlado):
    with app.app_context():
        ids = [i for (i,) in db.session.query(Lectura.id).order_by(Lectura.id).all()]
        db.session.query(Lectura).filter(Lectura.id.in_(ids[: len(ids) - modulo.MIN_LECTURAS + 1])).delete()
        db.session.commit()
    (m,) = _turno_a(admin_client)["maquinas"]
    assert m["disponibilidad"] is None and m["oee"] is None
