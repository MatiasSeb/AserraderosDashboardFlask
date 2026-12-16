from datetime import datetime, timezone

from config.extensions import db

RECONOCIDA = "reconocida"
CERRADA = "cerrada"
ACCIONES = (RECONOCIDA, CERRADA)


def _ahora():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class GestionAlarma(db.Model):
    """Quién reconoció o cerró una alarma de la planta, y cuándo.

    Va en la base de la app y no en la del aserradero: esa la llena otro
    sistema (el PLC o datafaker) y no lleva migraciones. Por eso alarma_id
    no es una clave foránea. El nombre del usuario se copia para que el
    registro siga legible aunque se borre la cuenta.
    """

    __tablename__ = "gestion_alarmas"
    __table_args__ = (db.UniqueConstraint("alarma_id", "accion", name="uq_gestion_alarmas_alarma_accion"),)

    id = db.Column(db.Integer, primary_key=True)
    alarma_id = db.Column(db.Integer, nullable=False, index=True)
    accion = db.Column(db.String(12), nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey("users._id", ondelete="SET NULL"), nullable=True)
    usuario_nombre = db.Column(db.String(50), nullable=False)
    nota = db.Column(db.String(200), nullable=True)
    registrado_en = db.Column(db.DateTime, nullable=False, default=_ahora)
