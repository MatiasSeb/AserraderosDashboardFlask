"""Configuración de la app a partir de variables de entorno."""
import os
import secrets
import sys
from urllib.parse import quote_plus


def database_url(instance_path: str) -> str:
    """URL de la base de la app.

    Orden: DATABASE_URL, luego las variables DB_* antiguas (MySQL) y, si no
    hay nada, un SQLite dentro de la carpeta instance/.
    """
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        if url.startswith("mysql://"):
            # mysqlclient ya no es dependencia: usar el driver puro de Python.
            url = "mysql+pymysql://" + url[len("mysql://"):]
        return url

    host = os.getenv("DB_HOSTNAME", "").strip()
    if host:
        user = quote_plus(os.getenv("DB_USER", ""))
        pwd = quote_plus(os.getenv("DB_PWD", ""))
        port = os.getenv("DB_PORT", "").strip() or "3306"
        name = os.getenv("DB_USERS_DBNAME", "").strip() or "aserraderos_app"
        return f"mysql+pymysql://{user}:{pwd}@{host}:{port}/{name}"

    os.makedirs(instance_path, exist_ok=True)
    return "sqlite:///" + os.path.join(instance_path, "aserraderos.db")


def planta_url(instance_path: str) -> str:
    """URL de la base con los datos del aserradero (la que llena datafaker)."""
    url = os.getenv("PLANTA_DATABASE_URL", "").strip()
    if url:
        if url.startswith("mysql://"):
            url = "mysql+pymysql://" + url[len("mysql://"):]
        return url
    os.makedirs(instance_path, exist_ok=True)
    return "sqlite:///" + os.path.join(instance_path, "planta.db")


def secret_key() -> str:
    key = os.getenv("SECRET_KEY", "").strip()
    if key:
        return key
    # Sirve para desarrollo, pero las sesiones se pierden al reiniciar.
    print("Aviso: SECRET_KEY no está definida; se usa una clave temporal.", file=sys.stderr)
    return secrets.token_hex(32)
