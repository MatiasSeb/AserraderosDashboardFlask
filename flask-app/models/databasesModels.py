from datetime import datetime, timezone

from config.extensions import db


def _now():
    return datetime.now(timezone.utc)


class Databases(db.Model):
    """Conexión guardada a una base de datos con datos del aserradero.

    La contraseña no se guarda: se pide cada vez que se conecta.
    """

    __tablename__ = "databases"

    _id = db.Column(db.Integer, primary_key=True)
    connection_name = db.Column(db.String(64), nullable=False)
    conn_username = db.Column(db.String(64), nullable=False)
    conn_ip = db.Column(db.String(64), nullable=False)
    conn_port = db.Column(db.String(5), nullable=False)
    conn_dbname = db.Column(db.String(64), nullable=False)
    added_date = db.Column(db.DateTime, default=_now)

    def __init__(self, connection_name, conn_username, conn_ip, conn_port, conn_dbname):
        self.connection_name = connection_name
        self.conn_username = conn_username
        self.conn_ip = conn_ip
        self.conn_port = conn_port
        self.conn_dbname = conn_dbname

    def __repr__(self):
        return f"<Databases {self.connection_name!r}>"

    @staticmethod
    def get_all_dbs():
        return Databases.query.order_by(Databases._id).all()

    @staticmethod
    def get_conn_by_id(_id):
        return db.session.get(Databases, _id)
