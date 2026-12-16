from datetime import datetime, timedelta, timezone

import pytest

from config.extensions import db
from planta.models import Alarma, Lectura, Linea, Maquina, Produccion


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


RUTAS = ["/plataforma", "/api/planta/resumen", "/api/planta/produccion", "/api/planta/alarmas",
         "/api/planta/serie?maquina_id=1&variable=rpm&minutos=60", "/api/planta/eventos"]


@pytest.mark.parametrize("ruta", RUTAS)
def test_requires_login(client, ruta):
    resp = client.get(ruta)
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_page_without_data_shows_how_to_fill(admin_client):
    resp = admin_client.get("/plataforma")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Todavía no hay datos de la planta" in html
    assert "llenar_planta.sh" in html
    assert "plataforma.js" not in html


def test_page_with_data(admin_client, planta):
    html = admin_client.get("/plataforma").get_data(as_text=True)
    assert "Planta en vivo" in html
    assert "plataforma.js" in html
    assert "/api/planta/resumen" in html


def test_resumen(admin_client, planta):
    datos = admin_client.get("/api/planta/resumen").get_json()
    k = datos["kpis"]
    assert k["maquinas_total"] == 3
    # Solo la sierra opera: el cepillo quedó en alarma y la tercera no tiene lecturas.
    assert k["maquinas_operando"] == 1
    assert k["volumen_24h_m3"] == 15.0
    assert k["troncos_24h"] == 30
    assert k["rechazo_24h_pct"] == 2.0
    assert k["alarmas_abiertas"] == 1
    assert datos["ultima_lectura"].endswith("Z")

    por_id = {m["id"]: m for m in datos["maquinas"]}
    sierra = por_id[planta["sierra"]]
    assert sierra["ultima"]["rpm"] == 939
    assert len(sierra["spark"]) == 30 and sierra["spark"][-1] == 939
    assert por_id[planta["cepillo"]]["ultima"]["estado"] == "alarma"
    assert por_id[planta["quieta"]]["ultima"] is None
    assert por_id[planta["quieta"]]["spark"] == []


def test_serie(admin_client, planta):
    resp = admin_client.get(f"/api/planta/serie?maquina_id={planta['sierra']}&variable=temperatura_c&minutos=15")
    datos = resp.get_json()
    assert len(datos["puntos"]) == 40
    assert datos["puntos"][0]["v"] == 60.0 and datos["puntos"][-1]["v"] == 79.5
    assert datos["umbral"] == 75.0


def test_serie_without_readings(admin_client, planta):
    datos = admin_client.get(f"/api/planta/serie?maquina_id={planta['quieta']}&variable=rpm&minutos=60").get_json()
    assert datos["puntos"] == []


@pytest.mark.parametrize("query", [
    "variable=rpm&minutos=60",
    "maquina_id=1&variable=nombre&minutos=60",
    "maquina_id=1&variable=rpm&minutos=7",
    "maquina_id=x&variable=rpm&minutos=60",
])
def test_serie_rejects_bad_params(admin_client, planta, query):
    assert admin_client.get(f"/api/planta/serie?{query}").status_code == 400


def test_produccion(admin_client, planta):
    datos = admin_client.get("/api/planta/produccion?horas=24").get_json()
    assert len(datos["horas"]) == 24
    assert sum(h["volumen_m3"] for h in datos["horas"]) == 15.0


def test_alarmas(admin_client, planta):
    abiertas = admin_client.get("/api/planta/alarmas").get_json()["alarmas"]
    assert [a["codigo"] for a in abiertas] == ["AL-001"]
    # El texto llega tal cual; la página lo pinta como texto, no como HTML.
    assert abiertas[0]["mensaje"] == "<b>Vibración alta</b>"
    todas = admin_client.get("/api/planta/alarmas?abiertas=0").get_json()["alarmas"]
    assert len(todas) == 2


def test_pasarela_links_to_dashboard(admin_client):
    html = admin_client.get("/pasarela").get_data(as_text=True)
    assert "/plataforma" in html


def test_ultima_lectura_es_la_mas_reciente_aunque_llegue_antes(app, admin_client, planta):
    """El stream de datafaker puede insertar filas con fechas anteriores a las que ya hay."""
    with app.app_context():
        atrasada = Lectura(maquina_id=planta["sierra"], registrado_en=_ahora() - timedelta(minutes=10), rpm=1,
                           temperatura_c=1, vibracion_mm_s=1, corriente_a=1, velocidad_corte_m_min=1,
                           estado="detenida")
        db.session.add(atrasada)
        db.session.commit()

    sierra = next(m for m in admin_client.get("/api/planta/resumen").get_json()["maquinas"]
                  if m["id"] == planta["sierra"])
    assert sierra["ultima"]["estado"] == "operando"
    assert sierra["ultima"]["rpm"] == 939
    assert sierra["spark"][-1] == 939
    assert 1 not in sierra["spark"][-5:]


def _alarma_abierta(app):
    with app.app_context():
        return db.session.execute(db.select(Alarma.id).where(Alarma.codigo == "AL-001")).scalar_one()


def test_gestion_alarmas_requires_login(client, planta):
    assert client.post("/api/planta/alarmas/1/reconocer").status_code == 302
    assert client.post("/api/planta/alarmas/1/cerrar").status_code == 302


def test_reconocer_alarma(app, admin_client, planta):
    alarma_id = _alarma_abierta(app)
    resp = admin_client.post(f"/api/planta/alarmas/{alarma_id}/reconocer", json={})
    assert resp.status_code == 200
    alarma = resp.get_json()["alarma"]
    assert alarma["reconocida"]["por"] == "admin"
    assert alarma["reconocida"]["en"].endswith("Z")
    assert alarma["resuelta"] is False and alarma["cerrada"] is None

    # Sigue abierta, y la lista muestra quién la vio.
    abiertas = admin_client.get("/api/planta/alarmas").get_json()["alarmas"]
    assert abiertas[0]["reconocida"]["por"] == "admin"
    assert admin_client.get("/api/planta/resumen").get_json()["kpis"]["alarmas_abiertas"] == 1

    # Dos veces no.
    assert admin_client.post(f"/api/planta/alarmas/{alarma_id}/reconocer").status_code == 409


def test_cerrar_alarma(app, admin_client, planta):
    alarma_id = _alarma_abierta(app)
    resp = admin_client.post(f"/api/planta/alarmas/{alarma_id}/cerrar", json={"nota": "  cambié el rodamiento  "})
    assert resp.status_code == 200
    alarma = resp.get_json()["alarma"]
    assert alarma["resuelta"] is True
    assert alarma["cerrada"]["por"] == "admin"
    assert alarma["cerrada"]["nota"] == "cambié el rodamiento"
    # Cerrar sin reconocer antes también la deja reconocida.
    assert alarma["reconocida"]["por"] == "admin"

    assert admin_client.get("/api/planta/alarmas").get_json()["alarmas"] == []
    assert admin_client.get("/api/planta/resumen").get_json()["kpis"]["alarmas_abiertas"] == 0
    assert admin_client.post(f"/api/planta/alarmas/{alarma_id}/cerrar").status_code == 409
    assert admin_client.post(f"/api/planta/alarmas/{alarma_id}/reconocer").status_code == 409


def test_gestion_alarma_inexistente_o_nota_invalida(app, admin_client, planta):
    assert admin_client.post("/api/planta/alarmas/9999/cerrar").status_code == 404
    alarma_id = _alarma_abierta(app)
    assert admin_client.post(f"/api/planta/alarmas/{alarma_id}/cerrar", json={"nota": 5}).status_code == 400


def test_gestion_alarmas_pide_csrf(app, admin_client, planta):
    app.config["WTF_CSRF_ENABLED"] = True
    alarma_id = _alarma_abierta(app)
    assert admin_client.post(f"/api/planta/alarmas/{alarma_id}/cerrar").status_code == 400

    html = admin_client.get("/plataforma").get_data(as_text=True)
    token = html.split('"csrf": "')[1].split('"')[0]
    resp = admin_client.post(f"/api/planta/alarmas/{alarma_id}/cerrar", headers={"X-CSRFToken": token})
    assert resp.status_code == 200


def test_serie_csv(app, admin_client, planta):
    resp = admin_client.get(f"/api/planta/serie?maquina_id={planta['sierra']}&variable=temperatura_c&minutos=15&formato=csv")
    assert resp.status_code == 200
    assert resp.mimetype == "text/csv"
    assert 'filename="Maquina-01_temperatura_c_15min.csv"' in resp.headers["Content-Disposition"]
    texto = resp.get_data(as_text=True)
    assert texto.startswith("﻿")
    lineas = texto.lstrip("﻿").strip().split("\r\n")
    assert lineas[0] == "registrado_en_utc;maquina;temperatura_c (°C)"
    # Todas las lecturas, sin reducir puntos.
    assert len(lineas) == 41
    assert lineas[1].endswith(";Máquina 01;60.0")


def test_serie_csv_no_reduce_puntos(app, admin_client, planta, monkeypatch):
    from planta import queries
    monkeypatch.setattr(queries, "MAX_PUNTOS_SERIE", 10)
    monkeypatch.setattr(queries.serie, "__defaults__", (10,))
    url = f"/api/planta/serie?maquina_id={planta['sierra']}&variable=rpm&minutos=15"
    assert len(admin_client.get(url).get_json()["puntos"]) <= 10
    assert len(admin_client.get(url + "&formato=csv").get_data(as_text=True).strip().split("\r\n")) == 41


def test_produccion_csv(admin_client, planta):
    resp = admin_client.get("/api/planta/produccion?horas=24&formato=csv")
    assert resp.status_code == 200
    lineas = resp.get_data(as_text=True).lstrip("﻿").strip().split("\r\n")
    assert lineas[0] == "hora_utc;volumen_m3;troncos"
    assert len(lineas) == 25
    assert sum(float(l.split(";")[1]) for l in lineas[1:]) == 15.0


def test_formato_desconocido(admin_client, planta):
    assert admin_client.get("/api/planta/produccion?formato=xml").status_code == 400


def test_csv_no_ejecuta_formulas(app, admin_client, planta):
    with app.app_context():
        maquina = db.session.get(Maquina, planta["sierra"])
        maquina.nombre = "=HYPERLINK(\"x\")"
        db.session.commit()
    texto = admin_client.get(f"/api/planta/serie?maquina_id={planta['sierra']}&variable=rpm&minutos=15&formato=csv")
    import csv
    filas = list(csv.reader(texto.get_data(as_text=True).lstrip("\ufeff").splitlines(), delimiter=";"))
    assert filas[1][1] == "'=HYPERLINK(\"x\")"


def _eventos(texto):
    """[(nombre, datos)] de un flujo SSE."""
    import json

    salida = []
    for bloque in texto.split("\n\n"):
        lineas = dict(l.split(": ", 1) for l in bloque.splitlines() if ": " in l and not l.startswith(":"))
        if "event" in lineas:
            salida.append((lineas["event"], json.loads(lineas["data"])))
    return salida


def test_eventos_avisa_cambios(app, admin_client, planta):
    app.config.update(PLANTA_SSE_INTERVALO_S=0.05, PLANTA_SSE_DURACION_S=0.4)
    resp = admin_client.get("/api/planta/eventos")
    assert resp.status_code == 200
    assert resp.mimetype == "text/event-stream"
    assert resp.headers["Cache-Control"] == "no-cache"
    texto = resp.get_data(as_text=True)
    assert texto.startswith("retry: 3000")
    eventos = _eventos(texto)
    # Sin cambios en la base, un solo aviso con el estado inicial.
    assert [e[0] for e in eventos] == ["cambio"]
    assert eventos[0][1]["alarmas_abiertas"] == 1
    assert eventos[0][1]["ultima_lectura"].endswith("Z")


def test_eventos_ven_alarma_cerrada(app, admin_client, planta):
    app.config.update(PLANTA_SSE_INTERVALO_S=0.05, PLANTA_SSE_DURACION_S=0.3)
    antes = _eventos(admin_client.get("/api/planta/eventos").get_data(as_text=True))[-1][1]
    admin_client.post(f"/api/planta/alarmas/{_alarma_abierta(app)}/cerrar")
    despues = _eventos(admin_client.get("/api/planta/eventos").get_data(as_text=True))[-1][1]
    assert despues["alarmas_abiertas"] == antes["alarmas_abiertas"] - 1
    assert despues["gestiones"] != antes["gestiones"]


def test_eventos_sin_cupo(app, admin_client, planta):
    app.config["PLANTA_SSE_MAX"] = 0
    assert admin_client.get("/api/planta/eventos").status_code == 503


def test_eventos_devuelven_el_cupo(app, admin_client, planta):
    app.config.update(PLANTA_SSE_MAX=1, PLANTA_SSE_INTERVALO_S=0.05, PLANTA_SSE_DURACION_S=0.1)
    # Una conexión que se cierra sin leer nada también devuelve su cupo.
    abierta = admin_client.get("/api/planta/eventos", buffered=False)
    assert abierta.status_code == 200
    assert admin_client.get("/api/planta/eventos").status_code == 503
    abierta.close()
    for _ in range(3):
        assert admin_client.get("/api/planta/eventos").status_code == 200
