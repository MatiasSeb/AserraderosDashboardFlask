import csv
import io
import json
import re
import threading
import time
import unicodedata

from flask import Blueprint, Response, abort, current_app, jsonify, render_template, request, stream_with_context
from flask_login import current_user, login_required
from flask_wtf.csrf import CSRFError, generate_csrf, validate_csrf
from wtforms import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from models.alarmaModels import CERRADA, RECONOCIDA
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
        csrf_token=generate_csrf() if con_datos else None,
    )


@plataforma.route("/api/planta/resumen")
@login_required
def api_resumen():
    return jsonify(queries.resumen())


def _quiere_csv():
    formato = request.args.get("formato", "json")
    if formato not in ("json", "csv"):
        abort(400)
    return formato == "csv"


def _celda(valor):
    if isinstance(valor, str) and valor[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + valor
    return valor


def _csv(nombre, encabezado, filas):
    """CSV con ';' para que Excel en español lo abra en columnas y BOM para las tildes.

    Los decimales van con punto. Un texto que parte con = + - @ se antepone con
    un apóstrofo para que la planilla no lo ejecute como fórmula.
    """
    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    escritor.writerow(encabezado)
    escritor.writerows([_celda(v) for v in fila] for fila in filas)
    nombre = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    nombre = re.sub(r"[^A-Za-z0-9_.-]+", "-", nombre).strip("-") or "datos"
    return Response(
        "\ufeff" + buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{nombre}.csv"', "Cache-Control": "no-store"},
    )


@plataforma.route("/api/planta/serie")
@login_required
def api_serie():
    maquina_id = request.args.get("maquina_id", type=int)
    variable = request.args.get("variable", "rpm")
    minutos = request.args.get("minutos", 60, type=int)
    if maquina_id is None or variable not in queries.VARIABLES or minutos not in VENTANAS_MIN:
        abort(400)
    if not _quiere_csv():
        return jsonify(queries.serie(maquina_id, variable, minutos))
    # El CSV lleva todas las lecturas de la ventana, sin reducir puntos.
    datos = queries.serie(maquina_id, variable, minutos, max_puntos=None)
    maquina = queries.nombre_maquina(maquina_id) or f"maquina-{maquina_id}"
    unidad = queries.VARIABLES[variable]["unidad"]
    return _csv(
        f"{maquina}_{variable}_{minutos}min",
        ["registrado_en_utc", "maquina", f"{variable} ({unidad})"],
        ([p["t"], maquina, p["v"]] for p in datos["puntos"]),
    )


@plataforma.route("/api/planta/produccion")
@login_required
def api_produccion():
    horas = min(max(request.args.get("horas", 24, type=int), 1), 168)
    datos = queries.produccion_por_hora(horas)
    if not _quiere_csv():
        return jsonify(datos)
    return _csv(
        f"produccion_{horas}h",
        ["hora_utc", "volumen_m3", "troncos"],
        ([h["t"], h["volumen_m3"], h["troncos"]] for h in datos["horas"]),
    )


@plataforma.route("/api/planta/alarmas")
@login_required
def api_alarmas():
    abiertas = request.args.get("abiertas", "1") == "1"
    limite = min(max(request.args.get("limite", 10, type=int), 1), 100)
    return jsonify({"alarmas": queries.alarmas(abiertas, limite)})


def _revisar_csrf():
    """Las acciones que cambian datos piden el token CSRF en la cabecera X-CSRFToken."""
    if not current_app.config.get("WTF_CSRF_ENABLED", True):
        return
    try:
        validate_csrf(request.headers.get("X-CSRFToken"))
    except ValidationError as exc:
        raise CSRFError(str(exc)) from exc


def _gestionar(alarma_id, accion):
    _revisar_csrf()
    datos = request.get_json(silent=True) or {}
    nota = datos.get("nota")
    if nota is not None and not isinstance(nota, str):
        abort(400)
    try:
        alarma = queries.gestionar_alarma(alarma_id, accion, current_user._id, current_user.username, nota)
    except queries.AlarmaNoEncontrada:
        return jsonify({"error": "No existe esa alarma."}), 404
    except queries.AlarmaYaGestionada as exc:
        return jsonify({"error": str(exc)}), 409
    return jsonify({"alarma": alarma})


@plataforma.route("/api/planta/alarmas/<int:alarma_id>/reconocer", methods=["POST"])
@login_required
def api_reconocer_alarma(alarma_id):
    return _gestionar(alarma_id, RECONOCIDA)


@plataforma.route("/api/planta/alarmas/<int:alarma_id>/cerrar", methods=["POST"])
@login_required
def api_cerrar_alarma(alarma_id):
    return _gestionar(alarma_id, CERRADA)


# --- Eventos en vivo (SSE) ----------------------------------------------------
# Cada pestaña abierta mantiene una conexión y ocupa un hilo del servidor
# mientras dure, así que hay un tope por proceso (PLANTA_SSE_MAX). Pasado el
# tope, o con 0, la página vuelve a consultar cada 5 s como antes. Cada
# conexión se corta sola a los PLANTA_SSE_DURACION_S y el navegador reconecta,
# así un hilo nunca queda tomado para siempre.
LATIDO_S = 15


def _cupos():
    maximo = current_app.config.get("PLANTA_SSE_MAX", 4)
    cupos = current_app.extensions.get("planta_sse")
    if cupos is None or cupos[0] != maximo:
        cupos = (maximo, threading.BoundedSemaphore(maximo) if maximo > 0 else None)
        current_app.extensions["planta_sse"] = cupos
    return cupos[1]


def _evento(nombre, datos):
    return f"event: {nombre}\ndata: {json.dumps(datos, separators=(',', ':'))}\n\n"


@plataforma.route("/api/planta/eventos")
@login_required
def api_eventos():
    cupos = _cupos()
    if cupos is None or not cupos.acquire(blocking=False):
        return jsonify({"error": "Sin cupo para eventos en vivo; la página consulta cada 5 s."}), 503
    intervalo = current_app.config.get("PLANTA_SSE_INTERVALO_S", 2)
    duracion = current_app.config.get("PLANTA_SSE_DURACION_S", 300)
    liberado = []

    def liberar():
        # Puede llamarse dos veces (fin del generador y cierre de la respuesta);
        # el cupo se devuelve una sola. call_on_close cubre el caso en que el
        # cliente se va antes de que el generador alcance a partir.
        if not liberado:
            liberado.append(True)
            cupos.release()

    def generar():
        try:
            yield "retry: 3000\n\n"
            anterior = None
            ultimo_envio = time.monotonic()
            fin = ultimo_envio + duracion
            while time.monotonic() < fin:
                try:
                    actual = queries.firma_cacheada(intervalo)
                except SQLAlchemyError:
                    current_app.logger.exception("No se pudo leer la firma de la planta")
                    actual = None
                    yield _evento("error", {"error": "No se pudo leer la base del aserradero."})
                    ultimo_envio = time.monotonic()
                if actual is not None and actual != anterior:
                    yield _evento("cambio", actual)
                    anterior = actual
                    ultimo_envio = time.monotonic()
                elif time.monotonic() - ultimo_envio >= LATIDO_S:
                    # Un comentario mantiene viva la conexión y deja ver si el cliente se fue.
                    yield ": latido\n\n"
                    ultimo_envio = time.monotonic()
                time.sleep(intervalo)
        finally:
            liberar()

    respuesta = Response(
        stream_with_context(generar()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
    respuesta.call_on_close(liberar)
    return respuesta


@plataforma.errorhandler(CSRFError)
def error_csrf(exc):
    return jsonify({"error": "La sesión del formulario expiró; recarga la página."}), 400


@plataforma.errorhandler(SQLAlchemyError)
def error_bd(exc):
    return jsonify({"error": "No se pudo leer la base del aserradero."}), 503
