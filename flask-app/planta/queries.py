"""Consultas del dashboard sobre la base del aserradero.

Las fechas se guardan en UTC sin zona (como las escribe datafaker) y se
devuelven en ISO con "Z" para que el navegador las muestre en hora local.
Las agregaciones se hacen en Python para que sirvan igual en SQLite, MySQL
y PostgreSQL.
"""
import threading
import time
from collections import OrderedDict
from datetime import datetime, timedelta, timezone

from flask import current_app
from sqlalchemy import func, select

from config.extensions import db
from models.alarmaModels import CERRADA, RECONOCIDA, GestionAlarma
from models.parametroModels import POR_DEFECTO, ParametroMaquina
from planta.models import BIND, Alarma, Lectura, Linea, Maquina, Produccion

VARIABLES = OrderedDict(
    [
        ("rpm", {"etiqueta": "RPM", "unidad": "rpm", "columna": Lectura.rpm}),
        ("temperatura_c", {"etiqueta": "Temperatura", "unidad": "°C", "columna": Lectura.temperatura_c}),
        ("vibracion_mm_s", {"etiqueta": "Vibración", "unidad": "mm/s", "columna": Lectura.vibracion_mm_s}),
        ("corriente_a", {"etiqueta": "Corriente", "unidad": "A", "columna": Lectura.corriente_a}),
        (
            "velocidad_corte_m_min",
            {"etiqueta": "Velocidad de corte", "unidad": "m/min", "columna": Lectura.velocidad_corte_m_min},
        ),
    ]
)

# Sobre estos valores la variable se marca en el dashboard. Un administrador
# puede cambiarlos para toda la planta o por máquina (tabla parametros_maquina).
UMBRALES = {"temperatura_c": 75.0, "vibracion_mm_s": 7.0, "corriente_a": 42.0}
# Capacidad nominal en m³/h para el rendimiento del OEE. Sin valor, se usa la
# capacidad demostrada (ver capacidad_demostrada).
CLAVES_PARAMETROS = tuple(UMBRALES) + ("capacidad_m3_h",)

SPARK_PUNTOS = 30
MAX_PUNTOS_SERIE = 600


def ahora():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(dt):
    return None if dt is None else dt.replace(microsecond=0).isoformat() + "Z"


def _session():
    return db.session


def hay_datos():
    return _session().execute(select(func.count()).select_from(Maquina)).scalar_one() > 0


def ultimas_lecturas():
    """Última lectura de cada máquina según registrado_en.

    No se usa el id más alto porque un generador (por ejemplo el stream de
    datafaker) puede insertar filas con fechas anteriores a las que ya hay.
    Si dos lecturas empatan en fecha, gana la de id más alto.
    """
    ultima = (
        select(Lectura.maquina_id, func.max(Lectura.registrado_en).label("fin"))
        .group_by(Lectura.maquina_id)
        .subquery()
    )
    filas = _session().execute(
        select(Lectura)
        .join(ultima, (Lectura.maquina_id == ultima.c.maquina_id) & (Lectura.registrado_en == ultima.c.fin))
        .order_by(Lectura.id)
    ).scalars()
    return {lectura.maquina_id: lectura for lectura in filas}


def ultima_lectura(maquina_id):
    return _session().execute(
        select(Lectura).where(Lectura.maquina_id == maquina_id)
        .order_by(Lectura.registrado_en.desc(), Lectura.id.desc()).limit(1)
    ).scalar_one_or_none()


def spark(maquina_id, variable, puntos=SPARK_PUNTOS):
    columna = VARIABLES[variable]["columna"]
    filas = _session().execute(
        select(columna)
        .where(Lectura.maquina_id == maquina_id)
        .order_by(Lectura.registrado_en.desc(), Lectura.id.desc())
        .limit(puntos)
    ).scalars()
    return list(reversed([round(v, 2) for v in filas]))


def maquina(maquina_id):
    fila = _session().execute(select(Maquina, Linea.nombre).join(Linea).where(Maquina.id == maquina_id)).first()
    if fila is None:
        return None
    m, linea = fila
    return {
        "id": m.id,
        "nombre": m.nombre,
        "linea": linea,
        "linea_id": m.linea_id,
        "tipo": m.tipo.replace("_", " "),
        "potencia_kw": m.potencia_kw,
        "activa": m.activa,
    }


def lista_maquinas():
    filas = _session().execute(select(Maquina, Linea.nombre).join(Linea).order_by(Linea.nombre, Maquina.nombre)).all()
    return [
        {"id": m.id, "nombre": m.nombre, "linea": linea, "linea_id": m.linea_id, "tipo": m.tipo.replace("_", " ")}
        for m, linea in filas
    ]


def parametros_guardados():
    """{maquina_id: {clave: valor}} tal como están en la base (0 = por defecto)."""
    salida = {}
    for p in _session().execute(select(ParametroMaquina)).scalars():
        salida.setdefault(p.maquina_id, {})[p.clave] = p.valor
    return salida


def umbrales_por_defecto(guardados=None):
    guardados = parametros_guardados() if guardados is None else guardados
    return {**UMBRALES, **{k: v for k, v in guardados.get(POR_DEFECTO, {}).items() if k in UMBRALES}}


def umbrales_de(maquina_id, guardados=None):
    guardados = parametros_guardados() if guardados is None else guardados
    propios = {k: v for k, v in guardados.get(maquina_id, {}).items() if k in UMBRALES}
    return {**umbrales_por_defecto(guardados), **propios}


def guardar_parametros(valores):
    """Reemplaza los parámetros guardados. valores: {(maquina_id, clave): float o None}."""
    s = _session()
    existentes = {(p.maquina_id, p.clave): p for p in s.execute(select(ParametroMaquina)).scalars()}
    for (maquina_id, clave), valor in valores.items():
        if clave not in CLAVES_PARAMETROS:
            raise ValueError(clave)
        fila = existentes.get((maquina_id, clave))
        if valor is None:
            if fila is not None:
                s.delete(fila)
        elif fila is None:
            s.add(ParametroMaquina(maquina_id=maquina_id, clave=clave, valor=valor))
        else:
            fila.valor = valor
    s.commit()


def _lectura_dict(lectura):
    if lectura is None:
        return None
    datos = {clave: round(getattr(lectura, clave), 2) for clave in VARIABLES}
    datos.update(estado=lectura.estado, registrado_en=iso(lectura.registrado_en))
    return datos


def _filtro_maquinas(query, linea_id=None, maquina_id=None, columna=None):
    """Limita una consulta a una línea o a una máquina (columna = la maquina_id de la tabla)."""
    if maquina_id is not None:
        query = query.where(columna == maquina_id)
    if linea_id is not None:
        query = query.where(columna.in_(select(Maquina.id).where(Maquina.linea_id == linea_id)))
    return query


def lineas():
    return [{"id": i, "nombre": n} for i, n in _session().execute(select(Linea.id, Linea.nombre).order_by(Linea.nombre))]


def resumen(linea_id=None):
    s = _session()
    momento = ahora()
    desde = momento - timedelta(hours=24)

    query = select(Maquina).join(Linea).order_by(Linea.nombre, Maquina.nombre)
    if linea_id is not None:
        query = query.where(Maquina.linea_id == linea_id)
    maquinas = s.execute(query).scalars().all()
    ultimas = ultimas_lecturas()
    guardados = parametros_guardados()

    lista = []
    for m in maquinas:
        lectura = ultimas.get(m.id)
        lista.append(
            {
                "id": m.id,
                "nombre": m.nombre,
                "tipo": m.tipo.replace("_", " "),
                "linea": m.linea.nombre,
                "activa": m.activa,
                "potencia_kw": m.potencia_kw,
                "ultima": _lectura_dict(lectura),
                "spark": spark(m.id, "rpm") if lectura else [],
                "umbrales": umbrales_de(m.id, guardados),
            }
        )

    operando = sum(1 for m in lista if m["activa"] and m["ultima"] and m["ultima"]["estado"] == "operando")
    prod = s.execute(
        _filtro_maquinas(
            select(func.coalesce(func.sum(Produccion.volumen_m3), 0), func.coalesce(func.sum(Produccion.troncos), 0),
                   func.avg(Produccion.rechazo_pct)).where(Produccion.registrado_en >= desde),
            linea_id, columna=Produccion.maquina_id,
        )
    ).one()
    abiertas = s.execute(
        _filtro_maquinas(select(func.count()).select_from(Alarma).where(Alarma.resuelta.is_(False)),
                         linea_id, columna=Alarma.maquina_id)
    ).scalar_one()
    ultima = s.execute(select(func.max(Lectura.registrado_en))).scalar_one()

    return {
        "generado_en": iso(momento),
        "ultima_lectura": iso(ultima),
        "kpis": {
            "maquinas_operando": operando,
            "maquinas_total": len(lista),
            "volumen_24h_m3": round(float(prod[0]), 1),
            "troncos_24h": int(prod[1]),
            "rechazo_24h_pct": None if prod[2] is None else round(float(prod[2]), 1),
            "alarmas_abiertas": abiertas,
        },
        "maquinas": lista,
    }


def serie(maquina_id, variable, minutos, max_puntos=MAX_PUNTOS_SERIE):
    """Puntos de una variable. Con max_puntos=None van todos, sin reducir."""
    if variable not in VARIABLES:
        raise ValueError(variable)
    columna = VARIABLES[variable]["columna"]
    s = _session()
    # La ventana termina en la última lectura de la máquina, así un set de datos
    # de ayer igual se ve; si llegan lecturas nuevas, avanza sola.
    fin = s.execute(select(func.max(Lectura.registrado_en)).where(Lectura.maquina_id == maquina_id)).scalar_one()
    if fin is None:
        return {"puntos": [], "desde": None, "hasta": None}
    desde = fin - timedelta(minutes=minutos)
    filas = s.execute(
        select(Lectura.registrado_en, columna)
        .where(Lectura.maquina_id == maquina_id, Lectura.registrado_en >= desde)
        .order_by(Lectura.registrado_en)
    ).all()
    paso = 1 if not max_puntos else max(1, -(-len(filas) // max_puntos))
    puntos = [{"t": iso(t), "v": round(v, 2)} for t, v in filas[::paso]]
    return {"puntos": puntos, "desde": iso(desde), "hasta": iso(fin), "umbral": umbrales_de(maquina_id).get(variable)}


def nombre_maquina(maquina_id):
    return _session().execute(select(Maquina.nombre).where(Maquina.id == maquina_id)).scalar_one_or_none()


def produccion_por_hora(horas, linea_id=None, maquina_id=None):
    s = _session()
    # La ventana termina en el último registro de toda la planta, para que las
    # horas calcen entre líneas y máquinas.
    fin = s.execute(select(func.max(Produccion.registrado_en))).scalar_one()
    if fin is None:
        return {"horas": []}
    fin = fin.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    desde = fin - timedelta(hours=horas)
    cubetas = OrderedDict(((desde + timedelta(hours=h)), {"volumen_m3": 0.0, "troncos": 0}) for h in range(horas))
    filas = s.execute(
        _filtro_maquinas(
            select(Produccion.registrado_en, Produccion.volumen_m3, Produccion.troncos).where(
                Produccion.registrado_en >= desde, Produccion.registrado_en < fin
            ),
            linea_id, maquina_id, Produccion.maquina_id,
        )
    ).all()
    for t, volumen, troncos in filas:
        clave = t.replace(minute=0, second=0, microsecond=0)
        if clave in cubetas:
            cubetas[clave]["volumen_m3"] += volumen
            cubetas[clave]["troncos"] += troncos
    return {
        "horas": [
            {"t": iso(t), "volumen_m3": round(v["volumen_m3"], 2), "troncos": v["troncos"]} for t, v in cubetas.items()
        ]
    }


def _gestiones(ids):
    """{alarma_id: {"reconocida": {...}, "cerrada": {...}}} para las alarmas dadas."""
    if not ids:
        return {}
    filas = _session().execute(select(GestionAlarma).where(GestionAlarma.alarma_id.in_(ids))).scalars()
    por_alarma = {}
    for g in filas:
        por_alarma.setdefault(g.alarma_id, {})[g.accion] = {
            "por": g.usuario_nombre,
            "en": iso(g.registrado_en),
            "nota": g.nota,
        }
    return por_alarma


def _alarma_dict(alarma, maquina, gestion):
    return {
        "id": alarma.id,
        "maquina_id": alarma.maquina_id,
        "maquina": maquina,
        "codigo": alarma.codigo,
        "severidad": alarma.severidad,
        "mensaje": alarma.mensaje,
        "resuelta": alarma.resuelta,
        "registrado_en": iso(alarma.registrado_en),
        "reconocida": gestion.get(RECONOCIDA),
        "cerrada": gestion.get(CERRADA),
    }


def alarmas(solo_abiertas, limite, linea_id=None, maquina_id=None):
    query = select(Alarma, Maquina.nombre).join(Maquina).order_by(Alarma.registrado_en.desc()).limit(limite)
    query = _filtro_maquinas(query, linea_id, maquina_id, Alarma.maquina_id)
    if solo_abiertas:
        query = query.where(Alarma.resuelta.is_(False))
    filas = _session().execute(query).all()
    gestiones = _gestiones([a.id for a, _ in filas])
    return [_alarma_dict(a, nombre, gestiones.get(a.id, {})) for a, nombre in filas]


class AlarmaNoEncontrada(LookupError):
    pass


class AlarmaYaGestionada(ValueError):
    pass


def gestionar_alarma(alarma_id, accion, usuario_id, usuario_nombre, nota=None):
    """Reconoce o cierra una alarma abierta y deja registrado quién lo hizo.

    Reconocer solo anota que alguien la vio; la alarma sigue abierta.
    Cerrar la marca como resuelta en la base del aserradero (así deja de
    contar en todas partes) y la reconoce también si nadie lo había hecho.
    """
    if accion not in (RECONOCIDA, CERRADA):
        raise ValueError(accion)
    s = _session()
    fila = s.execute(select(Alarma, Maquina.nombre).join(Maquina).where(Alarma.id == alarma_id)).first()
    if fila is None:
        raise AlarmaNoEncontrada(alarma_id)
    alarma, maquina = fila
    hechas = _gestiones([alarma_id]).get(alarma_id, {})
    if alarma.resuelta:
        raise AlarmaYaGestionada("La alarma ya está cerrada.")
    if accion == RECONOCIDA and RECONOCIDA in hechas:
        raise AlarmaYaGestionada("La alarma ya estaba reconocida.")

    momento = ahora()
    nota = (nota or "").strip()[:200] or None
    pendientes = [accion] if accion == RECONOCIDA or RECONOCIDA in hechas else [RECONOCIDA, CERRADA]
    for a in pendientes:
        s.add(GestionAlarma(alarma_id=alarma_id, accion=a, usuario_id=usuario_id,
                            usuario_nombre=usuario_nombre, nota=nota if a == accion else None,
                            registrado_en=momento))
    if accion == CERRADA:
        alarma.resuelta = True
    s.commit()
    olvidar_firma()
    return _alarma_dict(alarma, maquina, _gestiones([alarma_id]).get(alarma_id, {}))


# --- Firma para los eventos en vivo -----------------------------------------
# Un resumen barato de "qué cambió" (máximos por clave primaria y alarmas
# abiertas). Cada conexión de /api/planta/eventos la compara con la anterior;
# se cachea por proceso para que muchas pestañas abiertas hagan una sola
# consulta cada pocos segundos.
def firma():
    # Conexiones nuevas (no la sesión) para no quedar mirando una foto vieja de
    # la base en MySQL con REPEATABLE READ.
    with db.engines[BIND].connect() as c:
        lectura = c.execute(select(func.max(Lectura.id), func.max(Lectura.registrado_en))).one()
        produccion = c.execute(select(func.max(Produccion.id))).scalar()
        alarmas_fila = c.execute(
            select(func.max(Alarma.id), func.count()).select_from(Alarma).where(Alarma.resuelta.is_(False))
        ).one()
    with db.engine.connect() as c:
        gestion = c.execute(select(func.max(GestionAlarma.id))).scalar()
    return {
        "lecturas": lectura[0],
        "ultima_lectura": iso(lectura[1]),
        "produccion": produccion,
        "alarma_max": alarmas_fila[0],
        "alarmas_abiertas": alarmas_fila[1],
        "gestiones": gestion,
    }


def _cache_firma():
    return current_app.extensions.setdefault("planta_firma", {"lock": threading.Lock(), "valor": None, "en": 0.0})


def firma_cacheada(segundos):
    cache = _cache_firma()
    with cache["lock"]:
        if cache["valor"] is None or time.monotonic() - cache["en"] >= segundos:
            cache["valor"] = firma()
            cache["en"] = time.monotonic()
        return cache["valor"]


def olvidar_firma():
    cache = _cache_firma()
    with cache["lock"]:
        cache["valor"] = None
