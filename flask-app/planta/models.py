from config.extensions import db

BIND = "planta"

TIPOS_MAQUINA = ("descortezadora", "sierra_huincha", "canteadora", "despuntadora", "cepilladora")
ESTADOS = ("operando", "detenida", "mantencion", "alarma")
SEVERIDADES = ("baja", "media", "alta")


class Linea(db.Model):
    __bind_key__ = BIND
    __tablename__ = "lineas"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(60), nullable=False, unique=True)
    area = db.Column(db.String(60), nullable=False)

    maquinas = db.relationship("Maquina", back_populates="linea")


class Maquina(db.Model):
    __bind_key__ = BIND
    __tablename__ = "maquinas"

    id = db.Column(db.Integer, primary_key=True)
    linea_id = db.Column(db.Integer, db.ForeignKey("lineas.id"), nullable=False, index=True)
    nombre = db.Column(db.String(60), nullable=False, unique=True)
    tipo = db.Column(db.String(30), nullable=False)
    potencia_kw = db.Column(db.Float, nullable=False)
    activa = db.Column(db.Boolean, nullable=False, default=True)

    linea = db.relationship("Linea", back_populates="maquinas")


class Lectura(db.Model):
    """Una muestra de las variables del PLC de una máquina."""

    __bind_key__ = BIND
    __tablename__ = "lecturas"
    __table_args__ = (db.Index("ix_lecturas_maquina_tiempo", "maquina_id", "registrado_en"),)

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    maquina_id = db.Column(db.Integer, db.ForeignKey("maquinas.id"), nullable=False)
    registrado_en = db.Column(db.DateTime, nullable=False, index=True)
    rpm = db.Column(db.Float, nullable=False)
    temperatura_c = db.Column(db.Float, nullable=False)
    vibracion_mm_s = db.Column(db.Float, nullable=False)
    corriente_a = db.Column(db.Float, nullable=False)
    velocidad_corte_m_min = db.Column(db.Float, nullable=False)
    estado = db.Column(db.String(20), nullable=False)


class Produccion(db.Model):
    """Lo que procesó una máquina en un intervalo."""

    __bind_key__ = BIND
    __tablename__ = "produccion"
    __table_args__ = (db.Index("ix_produccion_maquina_tiempo", "maquina_id", "registrado_en"),)

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    maquina_id = db.Column(db.Integer, db.ForeignKey("maquinas.id"), nullable=False)
    registrado_en = db.Column(db.DateTime, nullable=False, index=True)
    troncos = db.Column(db.Integer, nullable=False)
    volumen_m3 = db.Column(db.Float, nullable=False)
    rechazo_pct = db.Column(db.Float, nullable=False)


class Alarma(db.Model):
    __bind_key__ = BIND
    __tablename__ = "alarmas"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    maquina_id = db.Column(db.Integer, db.ForeignKey("maquinas.id"), nullable=False, index=True)
    registrado_en = db.Column(db.DateTime, nullable=False, index=True)
    codigo = db.Column(db.String(10), nullable=False)
    severidad = db.Column(db.String(10), nullable=False)
    mensaje = db.Column(db.String(200), nullable=False)
    resuelta = db.Column(db.Boolean, nullable=False, default=False)
