from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import URL

from config.extensions import db
from models.databasesModels import Databases


# CRUD de conexiones guardadas
def getConnections():
    return Databases.get_all_dbs()


def createConnection(connection_name, conn_username, conn_ip, conn_port, conn_dbname):
    if not all((connection_name, conn_username, conn_ip, conn_port, conn_dbname)):
        return None
    conn = Databases(connection_name, conn_username, conn_ip, str(conn_port), conn_dbname)
    db.session.add(conn)
    db.session.commit()
    return conn


def updateConnection(_id, connection_name, conn_username, conn_ip, conn_port, conn_dbname):
    conn = Databases.get_conn_by_id(_id)
    if conn is None or not all((connection_name, conn_username, conn_ip, conn_port, conn_dbname)):
        return None
    conn.connection_name = connection_name
    conn.conn_username = conn_username
    conn.conn_ip = conn_ip
    conn.conn_port = str(conn_port)
    conn.conn_dbname = conn_dbname
    db.session.commit()
    return conn


def deleteConnection(_id):
    conn = Databases.get_conn_by_id(_id)
    if conn is None:
        return False
    db.session.delete(conn)
    db.session.commit()
    return True


# Acceso a la base de datos del aserradero
def uriDatabaseBuilder(conn, password):
    """URL de SQLAlchemy para una conexión guardada (MySQL / MariaDB)."""
    return URL.create(
        "mysql+pymysql",
        username=conn.conn_username,
        password=password or None,
        host=conn.conn_ip,
        port=int(conn.conn_port),
        database=conn.conn_dbname,
    )


def getSelectedDatabase(url):
    """Nombres de las tablas de la base, o lanza el error de conexión."""
    engine = create_engine(url, pool_pre_ping=True)
    try:
        return sorted(inspect(engine).get_table_names())
    finally:
        engine.dispose()
