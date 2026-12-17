from config.extensions import db
from models.parametroModels import ParametroMaquina


def _resumen_por_id(client):
    return {m["id"]: m for m in client.get("/api/planta/resumen").get_json()["maquinas"]}


def test_admin_maquinas_solo_admin(client, planta):
    resp = client.get("/admin/maquinas")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


def test_admin_maquinas_lista_las_maquinas(admin_client, planta):
    html = admin_client.get("/admin/maquinas").get_data(as_text=True)
    assert "Por defecto" in html
    assert "Máquina 01" in html and "Máquina 03" in html
    assert f'name="p-{planta["sierra"]}-temperatura_c"' in html


def test_umbrales_por_defecto_del_codigo(admin_client, planta):
    sierra = _resumen_por_id(admin_client)[planta["sierra"]]
    assert sierra["umbrales"] == {"temperatura_c": 75.0, "vibracion_mm_s": 7.0, "corriente_a": 42.0}


def test_guardar_umbrales(app, admin_client, planta):
    sierra, cepillo = planta["sierra"], planta["cepillo"]
    resp = admin_client.post("/admin/maquinas", data={
        "p-0-temperatura_c": "70",
        f"p-{sierra}-temperatura_c": "65,5",
        f"p-{sierra}-capacidad_m3_h": "12",
    }, follow_redirects=True)
    assert "guardados" in resp.get_data(as_text=True)

    por_id = _resumen_por_id(admin_client)
    assert por_id[sierra]["umbrales"]["temperatura_c"] == 65.5
    assert por_id[cepillo]["umbrales"]["temperatura_c"] == 70.0
    assert por_id[cepillo]["umbrales"]["vibracion_mm_s"] == 7.0
    serie = admin_client.get(f"/api/planta/serie?maquina_id={sierra}&variable=temperatura_c&minutos=15").get_json()
    assert serie["umbral"] == 65.5

    # Vaciar una celda vuelve al valor por defecto.
    admin_client.post("/admin/maquinas", data={"p-0-temperatura_c": "70"})
    assert _resumen_por_id(admin_client)[sierra]["umbrales"]["temperatura_c"] == 70.0
    with app.app_context():
        assert db.session.query(ParametroMaquina).count() == 1


def test_umbrales_invalidos_no_guardan_nada(app, admin_client, planta):
    resp = admin_client.post("/admin/maquinas", data={
        "p-0-temperatura_c": "70",
        f"p-{planta['sierra']}-vibracion_mm_s": "mucho",
        f"p-{planta['sierra']}-corriente_a": "-3",
    }, follow_redirects=True)
    html = resp.get_data(as_text=True)
    assert "no es un número" in html and "mayor que 0" in html
    with app.app_context():
        assert db.session.query(ParametroMaquina).count() == 0


def test_umbrales_piden_csrf(app, admin_client, planta):
    app.config["WTF_CSRF_ENABLED"] = True
    resp = admin_client.post("/admin/maquinas", data={"p-0-temperatura_c": "70"}, follow_redirects=True)
    assert "expiró" in resp.get_data(as_text=True)
    with app.app_context():
        assert db.session.query(ParametroMaquina).count() == 0
