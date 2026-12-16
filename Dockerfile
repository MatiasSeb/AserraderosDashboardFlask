# Imagen de la app. La etapa "datos" agrega flask-db-datafaker para llenar
# la base del aserradero; docker-compose.yml usa las dos.
FROM python:3.12-slim AS app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app/flask-app
COPY flask-app/requirements.txt .
RUN pip install -r requirements.txt "gunicorn>=23,<24"

COPY flask-app/ .
RUN useradd --create-home --uid 1000 app && mkdir -p instance && chown app instance
USER app

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/login', timeout=2)"
# Un solo proceso: al arrancar aplica las migraciones y no deben correr dos a la vez.
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "16", "--access-logfile", "-", "index:app"]


FROM app AS datos
USER root
RUN pip install "flask-db-datafaker>=1.2,<2"
COPY datafaker/ /app/datafaker/
COPY scripts/llenar_planta.sh /app/scripts/llenar_planta.sh
USER app
HEALTHCHECK NONE
ENTRYPOINT ["/app/scripts/llenar_planta.sh"]
CMD ["--si-vacia", "--stream"]
