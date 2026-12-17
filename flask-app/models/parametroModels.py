from config.extensions import db

# maquina_id = 0 guarda los valores por defecto de toda la planta.
POR_DEFECTO = 0


class ParametroMaquina(db.Model):
    """Umbral o capacidad de una máquina que cambió un administrador.

    Va en la base de la app, como gestion_alarmas: la del aserradero la llena
    otro sistema. Lo que no tiene fila usa el valor por defecto (fila con
    maquina_id 0) y, si tampoco hay, el que trae el código.
    """

    __tablename__ = "parametros_maquina"
    __table_args__ = (db.UniqueConstraint("maquina_id", "clave", name="uq_parametros_maquina_clave"),)

    id = db.Column(db.Integer, primary_key=True)
    maquina_id = db.Column(db.Integer, nullable=False, index=True)
    clave = db.Column(db.String(30), nullable=False)
    valor = db.Column(db.Float, nullable=False)
