"""OEE (eficiencia global del equipo) por máquina y por turno.

OEE = disponibilidad × rendimiento × calidad, cada una entre 0 y 1:

- Disponibilidad: lecturas "operando" sobre las lecturas del turno, sin contar
  las de "mantencion" (parada planificada). "detenida" y "alarma" cuentan como
  tiempo perdido.
- Rendimiento: volumen producido sobre lo que la máquina debió producir en las
  horas que estuvo operando a su capacidad (m³/h). La capacidad la carga un
  administrador; si no hay, se usa la capacidad demostrada: el percentil 95 del
  volumen por hora de la máquina en los últimos 7 días. Se topa en 1.
- Calidad: 1 menos el rechazo, ponderado por volumen.

Si falta una de las tres (por ejemplo, un turno sin lecturas o con menos de
MIN_LECTURAS, que no alcanzan para decir cuánto operó), el OEE queda en None
en vez de inventar un número.

Los turnos se definen en hora local de la planta (PLANTA_TURNOS y
PLANTA_ZONA_HORARIA); las fechas de la base están en UTC.
"""
import math
from collections import defaultdict
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from flask import current_app
from sqlalchemy import func, select

from planta import queries
from planta.models import Lectura, Linea, Maquina, Produccion

ZONA_POR_DEFECTO = "America/Santiago"
TURNOS_POR_DEFECTO = "06:00,14:00,22:00"
NOMBRES = "ABCDEFGH"
DIAS_CAPACIDAD = 7
# Con menos lecturas que esto en un turno no se calcula la disponibilidad.
MIN_LECTURAS = 10


def configuracion():
    zona = ZoneInfo(current_app.config.get("PLANTA_ZONA_HORARIA") or ZONA_POR_DEFECTO)
    texto = current_app.config.get("PLANTA_TURNOS") or TURNOS_POR_DEFECTO
    inicios = sorted({time.fromisoformat(t.strip()) for t in texto.split(",") if t.strip()})
    if not inicios or len(inicios) > len(NOMBRES):
        raise ValueError(f"PLANTA_TURNOS inválido: {texto!r}")
    return zona, inicios


def _utc(dt_local):
    return dt_local.astimezone(timezone.utc).replace(tzinfo=None)


def turnos_hasta(fin_utc, cantidad, zona, inicios):
    """Los últimos `cantidad` turnos, el último es el que contiene fin_utc.

    Devuelve [(nombre, inicio_utc, fin_utc_del_turno)], del más antiguo al más nuevo.
    """
    local = fin_utc.replace(tzinfo=timezone.utc).astimezone(zona)
    dias = cantidad // len(inicios) + 2
    comienzos = []
    for d in range(-dias, 2):
        fecha = local.date() + timedelta(days=d)
        for i, hora in enumerate(inicios):
            comienzos.append((datetime.combine(fecha, hora, tzinfo=zona), NOMBRES[i]))
    comienzos.sort()
    turnos = []
    for (ini, nombre), (sig, _) in zip(comienzos, comienzos[1:]):
        if ini <= local:
            turnos.append((nombre, _utc(ini), _utc(sig)))
    return turnos[-cantidad:]


def _percentil(valores, p):
    if not valores:
        return None
    orden = sorted(valores)
    k = (len(orden) - 1) * p
    bajo, alto = math.floor(k), math.ceil(k)
    return orden[bajo] + (orden[alto] - orden[bajo]) * (k - bajo)


def capacidades_demostradas(maquina_ids, fin):
    """{maquina_id: m³/h} = p95 del volumen por hora (horas con producción) en los últimos 7 días."""
    s = queries._session()
    filas = s.execute(
        select(Produccion.maquina_id, Produccion.registrado_en, Produccion.volumen_m3).where(
            Produccion.maquina_id.in_(maquina_ids),
            Produccion.registrado_en >= fin - timedelta(days=DIAS_CAPACIDAD),
            Produccion.registrado_en <= fin,
        )
    ).all()
    por_hora = defaultdict(float)
    for maquina_id, t, volumen in filas:
        por_hora[(maquina_id, t.replace(minute=0, second=0, microsecond=0))] += volumen
    horas = defaultdict(list)
    for (maquina_id, _), volumen in por_hora.items():
        if volumen > 0:
            horas[maquina_id].append(volumen)
    return {m: _percentil(v, 0.95) for m, v in horas.items()}


def _redondear(valor):
    return None if valor is None else round(valor, 4)


def _indicadores(op, planificadas, volumen, rechazado, esperado):
    disponibilidad = op / planificadas if planificadas > 0 else None
    rendimiento = min(1.0, volumen / esperado) if esperado else None
    calidad = 1 - rechazado / volumen if volumen > 0 else None
    partes = (disponibilidad, rendimiento, calidad)
    if all(p is not None for p in partes):
        oee = partes[0] * partes[1] * partes[2]
    elif disponibilidad is not None and rendimiento == 0:
        # Operó y no produjo nada: no hay calidad que medir, pero el OEE es 0.
        oee = 0.0
    else:
        oee = None
    return {
        "disponibilidad": _redondear(disponibilidad),
        "rendimiento": _redondear(rendimiento),
        "calidad": _redondear(calidad),
        "oee": _redondear(oee),
    }


def oee(turnos=3, linea_id=None, maquina_id=None):
    s = queries._session()
    zona, inicios = configuracion()

    query = select(Maquina.id, Maquina.nombre, Linea.nombre).join(Linea).order_by(Linea.nombre, Maquina.nombre)
    if linea_id is not None:
        query = query.where(Maquina.linea_id == linea_id)
    if maquina_id is not None:
        query = query.where(Maquina.id == maquina_id)
    maquinas = s.execute(query).all()
    ids = [m[0] for m in maquinas]

    # Como la tendencia, el cálculo termina en el último dato de la planta, así
    # un set de datos de ayer igual se ve.
    ultimos = [
        s.execute(select(func.max(Lectura.registrado_en))).scalar_one(),
        s.execute(select(func.max(Produccion.registrado_en))).scalar_one(),
    ]
    fin = max([t for t in ultimos if t] or [queries.ahora()])
    guardados = queries.parametros_guardados()
    defecto_cap = guardados.get(0, {}).get("capacidad_m3_h")
    demostradas = capacidades_demostradas(ids, fin) if ids else {}
    capacidades = {}
    for m in ids:
        propia = guardados.get(m, {}).get("capacidad_m3_h") or defecto_cap
        capacidades[m] = (propia, "configurada") if propia else (demostradas.get(m), "demostrada")

    salida = []
    for nombre, ini, fin_turno in turnos_hasta(fin, turnos, zona, inicios):
        corte = min(fin_turno, fin)
        horas_turno = max(0.0, (corte - ini).total_seconds() / 3600)

        conteos = defaultdict(lambda: defaultdict(int))
        if ids:
            for m, estado, n in s.execute(
                select(Lectura.maquina_id, Lectura.estado, func.count())
                .where(Lectura.maquina_id.in_(ids), Lectura.registrado_en >= ini, Lectura.registrado_en < fin_turno)
                .group_by(Lectura.maquina_id, Lectura.estado)
            ):
                conteos[m][estado] += n
        produccion = defaultdict(lambda: [0.0, 0.0])
        if ids:
            for m, volumen, rechazado in s.execute(
                select(
                    Produccion.maquina_id,
                    func.sum(Produccion.volumen_m3),
                    func.sum(Produccion.volumen_m3 * Produccion.rechazo_pct / 100.0),
                )
                .where(Produccion.maquina_id.in_(ids), Produccion.registrado_en >= ini,
                       Produccion.registrado_en < fin_turno)
                .group_by(Produccion.maquina_id)
            ):
                produccion[m] = [float(volumen or 0), float(rechazado or 0)]

        filas = []
        total = {"op": 0, "plan": 0, "vol": 0.0, "rech": 0.0, "esperado": 0.0}
        for m, nombre_maquina, linea in maquinas:
            c = conteos.get(m, {})
            op = c.get("operando", 0)
            planificadas = sum(c.values()) - c.get("mantencion", 0)
            if sum(c.values()) < MIN_LECTURAS:
                op = planificadas = 0
            volumen, rechazado = produccion.get(m, (0.0, 0.0))
            capacidad, origen = capacidades[m]
            horas_operando = horas_turno * op / planificadas if planificadas > 0 else None
            esperado = capacidad * horas_operando if capacidad and horas_operando else None
            fila = {
                "id": m,
                "nombre": nombre_maquina,
                "linea": linea,
                "volumen_m3": round(volumen, 2),
                "horas_operando": None if horas_operando is None else round(horas_operando, 2),
                "capacidad_m3_h": None if capacidad is None else round(capacidad, 2),
                "capacidad_origen": origen,
                **_indicadores(op, planificadas, volumen, rechazado, esperado),
            }
            filas.append(fila)
            total["op"] += op
            total["plan"] += planificadas
            total["vol"] += volumen
            total["rech"] += rechazado
            if esperado:
                total["esperado"] += esperado

        salida.append(
            {
                "nombre": nombre,
                "inicio": queries.iso(ini),
                "fin": queries.iso(fin_turno),
                "en_curso": fin < fin_turno,
                "horas": round(horas_turno, 2),
                "maquinas": filas,
                "planta": _indicadores(total["op"], total["plan"], total["vol"], total["rech"], total["esperado"]),
            }
        )
    return {"zona_horaria": str(zona), "hasta": queries.iso(fin), "turnos": salida}
