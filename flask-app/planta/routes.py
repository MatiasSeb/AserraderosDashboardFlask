from flask import Blueprint, abort, jsonify, render_template, request
from flask_login import login_required
from sqlalchemy.exc import SQLAlchemyError

from planta import queries

plataforma = Blueprint("plataforma", __name__)

VENTANAS_MIN = (15, 60, 360, 1440)


@plataforma.route("/plataforma")
@login_required
def dashboard():
    try:
        con_datos = queries.hay_datos()
    except SQLAlchemyError:
        con_datos = False
    variables = [{"clave": k, "etiqueta": v["etiqueta"], "unidad": v["unidad"]} for k, v in queries.VARIABLES.items()]
    return render_template(
        "plataforma.html",
        con_datos=con_datos,
        variables=variables,
        umbrales=queries.UMBRALES,
        ventanas=VENTANAS_MIN,
    )


@plataforma.route("/api/planta/resumen")
@login_required
def api_resumen():
    return jsonify(queries.resumen())


@plataforma.route("/api/planta/serie")
@login_required
def api_serie():
    maquina_id = request.args.get("maquina_id", type=int)
    variable = request.args.get("variable", "rpm")
    minutos = request.args.get("minutos", 60, type=int)
    if maquina_id is None or variable not in queries.VARIABLES or minutos not in VENTANAS_MIN:
        abort(400)
    return jsonify(queries.serie(maquina_id, variable, minutos))


@plataforma.route("/api/planta/produccion")
@login_required
def api_produccion():
    horas = min(max(request.args.get("horas", 24, type=int), 1), 168)
    return jsonify(queries.produccion_por_hora(horas))


@plataforma.route("/api/planta/alarmas")
@login_required
def api_alarmas():
    abiertas = request.args.get("abiertas", "1") == "1"
    limite = min(max(request.args.get("limite", 10, type=int), 1), 100)
    return jsonify({"alarmas": queries.alarmas(abiertas, limite)})


@plataforma.errorhandler(SQLAlchemyError)
def error_bd(exc):
    return jsonify({"error": "No se pudo leer la base del aserradero."}), 503
