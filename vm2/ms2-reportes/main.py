"""Microservicio 2 - Reportes (RapiFood).

Recibe solicitudes de reportes, las registra como PENDIENTE en db_reportes,
publica una tarea en RabbitMQ y permite consultar estado y resultado.
Los Workers actualizan el estado y guardan el resultado llamando a sus
endpoints /internal/... (el Microservicio 2 es el dueño de esos datos).
"""
import json
import os
import time
import uuid
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Dict, Optional

import pika
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://rapifood:rapifood123@192.168.56.10:5432/db_reportes")
RABBIT_HOST = os.getenv("RABBIT_HOST", "rabbitmq")
RABBIT_USER = os.getenv("RABBIT_USER", "rapifood")
RABBIT_PASS = os.getenv("RABBIT_PASS", "rapifood123")
COLA = os.getenv("COLA_REPORTES", "reportes_rapifood")
NOMBRE_SERVICIO = "ms2-reportes"

TIPOS_REPORTE = {
    "ventas_resumen": "Resumen de ventas: pedidos, total vendido, ticket promedio y pedidos por estado",
    "productos_top": "Productos más vendidos: cantidad e ingresos por producto",
    "ventas_por_categoria": "Ventas por categoría del menú",
    "ventas_por_tipo": "Ventas por tipo de pedido: mesa, para llevar y delivery",
}

app = FastAPI(title="RapiFood - Microservicio 2: Reportes", version="1.0.0")


@contextmanager
def conexion():
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        yield conn


def crear_tablas():
    with conexion() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS reportes (
                id          UUID PRIMARY KEY,
                tipo        VARCHAR(40) NOT NULL,
                lote        VARCHAR(40),
                estado      VARCHAR(20) NOT NULL DEFAULT 'PENDIENTE',
                worker      VARCHAR(40),
                creado_en   TIMESTAMP NOT NULL DEFAULT NOW(),
                inicio      TIMESTAMP,
                fin         TIMESTAMP,
                duracion_ms INTEGER,
                resultado   JSONB,
                error       TEXT
            )"""
        )


def parametros_rabbit():
    return pika.ConnectionParameters(
        host=RABBIT_HOST,
        credentials=pika.PlainCredentials(RABBIT_USER, RABBIT_PASS),
        heartbeat=60,
        blocked_connection_timeout=30,
    )


def declarar_cola():
    con = pika.BlockingConnection(parametros_rabbit())
    con.channel().queue_declare(queue=COLA, durable=True)
    con.close()


@app.on_event("startup")
def inicio():
    for intento in range(1, 31):
        try:
            crear_tablas()
            print(f"[{NOMBRE_SERVICIO}] PostgreSQL (db_reportes) listo.", flush=True)
            break
        except psycopg.OperationalError as e:
            print(f"[{NOMBRE_SERVICIO}] Esperando PostgreSQL ({intento}/30): {e}", flush=True)
            time.sleep(2)
    else:
        raise RuntimeError("No se pudo conectar a PostgreSQL")
    for intento in range(1, 31):
        try:
            declarar_cola()
            print(f"[{NOMBRE_SERVICIO}] RabbitMQ listo, cola '{COLA}' declarada.", flush=True)
            return
        except pika.exceptions.AMQPError as e:
            print(f"[{NOMBRE_SERVICIO}] Esperando RabbitMQ ({intento}/30): {e!r}", flush=True)
            time.sleep(2)
    raise RuntimeError("No se pudo conectar a RabbitMQ")


def publicar(mensajes):
    """Publica una o varias tareas en la cola (mensajes persistentes)."""
    con = pika.BlockingConnection(parametros_rabbit())
    canal = con.channel()
    canal.queue_declare(queue=COLA, durable=True)
    canal.confirm_delivery()
    for m in mensajes:
        canal.basic_publish(
            exchange="",
            routing_key=COLA,
            body=json.dumps(m).encode("utf-8"),
            properties=pika.BasicProperties(delivery_mode=2, content_type="application/json"),
        )
    con.close()


def a_json(fila: dict) -> dict:
    salida = {}
    for k, v in fila.items():
        if isinstance(v, datetime):
            salida[k] = v.isoformat(timespec="milliseconds")
        elif isinstance(v, uuid.UUID):
            salida[k] = str(v)
        else:
            salida[k] = v
    return salida


# ---------------------------------------------------------------- modelos
class SolicitudReporte(BaseModel):
    tipo: str


class SolicitudLote(BaseModel):
    cantidad: int = Field(default=10, ge=1, le=100)
    tipo: Optional[str] = Field(default=None, description="Si se omite, se alternan los cuatro tipos")


class InicioTarea(BaseModel):
    worker: str


class ResultadoTarea(BaseModel):
    worker: str
    resultado: Dict[str, Any]


class ErrorTarea(BaseModel):
    worker: str
    error: str


# ---------------------------------------------------------------- públicos (vía Gateway)
@app.get("/salud")
def salud():
    with conexion() as conn:
        conn.execute("SELECT 1")
    return {"estado": "disponible", "servicio": NOMBRE_SERVICIO, "base_de_datos": "db_reportes", "cola": COLA}


@app.get("/reportes/tipos")
def tipos():
    return [{"tipo": k, "descripcion": v} for k, v in TIPOS_REPORTE.items()]


def registrar_y_publicar(tipos_a_crear, lote=None):
    filas = []
    with conexion() as conn:
        for tipo in tipos_a_crear:
            fila = conn.execute(
                "INSERT INTO reportes (id, tipo, lote) VALUES (%s, %s, %s) RETURNING *",
                (uuid.uuid4(), tipo, lote),
            ).fetchone()
            filas.append(a_json(fila))
    try:
        publicar([{"id": f["id"], "tipo": f["tipo"], "lote": lote} for f in filas])
    except pika.exceptions.AMQPError as e:
        with conexion() as conn:
            conn.execute(
                "UPDATE reportes SET estado='ERROR', error=%s WHERE id = ANY(%s)",
                (f"No se pudo publicar en RabbitMQ: {e!r}", [f["id"] for f in filas]),
            )
        raise HTTPException(status_code=503, detail="RabbitMQ no disponible; la solicitud quedó en ERROR")
    return filas


@app.post("/reportes", status_code=202)
def solicitar_reporte(s: SolicitudReporte):
    if s.tipo not in TIPOS_REPORTE:
        raise HTTPException(status_code=422, detail=f"Tipo inválido. Use: {', '.join(TIPOS_REPORTE)}")
    fila = registrar_y_publicar([s.tipo])[0]
    return {"mensaje": "Reporte registrado y publicado en RabbitMQ", "reporte": fila}


@app.post("/reportes/lote", status_code=202)
def solicitar_lote(s: SolicitudLote):
    """Crea varias solicitudes de una vez (para la prueba de 1 Worker vs 2 Workers)."""
    if s.tipo and s.tipo not in TIPOS_REPORTE:
        raise HTTPException(status_code=422, detail=f"Tipo inválido. Use: {', '.join(TIPOS_REPORTE)}")
    lista = list(TIPOS_REPORTE)
    tipos_a_crear = [s.tipo or lista[i % len(lista)] for i in range(s.cantidad)]
    lote = "LOTE-" + datetime.now().strftime("%H%M%S")
    filas = registrar_y_publicar(tipos_a_crear, lote)
    return {"mensaje": f"{len(filas)} reportes publicados", "lote": lote, "ids": [f["id"] for f in filas]}


@app.get("/reportes")
def listar_reportes(lote: Optional[str] = None, limite: int = Query(default=100, ge=1, le=1000)):
    sql, params = "SELECT id, tipo, lote, estado, worker, creado_en, inicio, fin, duracion_ms, error FROM reportes", []
    if lote:
        sql += " WHERE lote = %s"
        params.append(lote)
    sql += " ORDER BY creado_en DESC LIMIT %s"
    params.append(limite)
    with conexion() as conn:
        return [a_json(f) for f in conn.execute(sql, params).fetchall()]


@app.get("/reportes/lotes")
def estadisticas_lotes():
    """Tiempo total de cada lote y cuántas tareas procesó cada Worker."""
    with conexion() as conn:
        lotes = conn.execute(
            """SELECT lote, COUNT(*) AS tareas,
                      COUNT(*) FILTER (WHERE estado='FINALIZADO') AS finalizadas,
                      MIN(creado_en) AS inicio, MAX(fin) AS fin,
                      EXTRACT(EPOCH FROM (MAX(fin) - MIN(creado_en))) AS segundos
               FROM reportes WHERE lote IS NOT NULL
               GROUP BY lote ORDER BY MIN(creado_en) DESC"""
        ).fetchall()
        por_worker = conn.execute(
            """SELECT lote, worker, COUNT(*) AS tareas FROM reportes
               WHERE lote IS NOT NULL AND worker IS NOT NULL GROUP BY lote, worker"""
        ).fetchall()
    salida = []
    for l in lotes:
        d = a_json(l)
        d["segundos"] = round(float(l["segundos"]), 2) if l["segundos"] is not None else None
        d["por_worker"] = {w["worker"]: w["tareas"] for w in por_worker if w["lote"] == l["lote"]}
        salida.append(d)
    return salida


@app.get("/reportes/{reporte_id}")
def obtener_reporte(reporte_id: uuid.UUID):
    with conexion() as conn:
        fila = conn.execute("SELECT * FROM reportes WHERE id=%s", (reporte_id,)).fetchone()
    if not fila:
        raise HTTPException(status_code=404, detail="Reporte no encontrado")
    return a_json(fila)


@app.delete("/reportes")
def limpiar_reportes():
    with conexion() as conn:
        n = conn.execute("DELETE FROM reportes").rowcount
    return {"mensaje": f"{n} reportes eliminados"}


# ---------------------------------------------------------------- internos (solo Workers)
@app.put("/internal/reportes/{reporte_id}/inicio")
def marcar_inicio(reporte_id: uuid.UUID, d: InicioTarea):
    with conexion() as conn:
        fila = conn.execute(
            """UPDATE reportes SET estado='PROCESANDO', worker=%s, inicio=NOW()
               WHERE id=%s RETURNING id, estado""",
            (d.worker, reporte_id),
        ).fetchone()
    if not fila:
        raise HTTPException(status_code=404, detail="Reporte no encontrado")
    return a_json(fila)


@app.put("/internal/reportes/{reporte_id}/resultado")
def guardar_resultado(reporte_id: uuid.UUID, d: ResultadoTarea):
    with conexion() as conn:
        fila = conn.execute(
            """UPDATE reportes SET estado='FINALIZADO', worker=%s, resultado=%s, fin=NOW(),
                      duracion_ms = (EXTRACT(EPOCH FROM (NOW() - COALESCE(inicio, NOW()))) * 1000)::INT
               WHERE id=%s RETURNING id, estado, duracion_ms""",
            (d.worker, Jsonb(d.resultado), reporte_id),
        ).fetchone()
    if not fila:
        raise HTTPException(status_code=404, detail="Reporte no encontrado")
    return a_json(fila)


@app.put("/internal/reportes/{reporte_id}/error")
def guardar_error(reporte_id: uuid.UUID, d: ErrorTarea):
    with conexion() as conn:
        fila = conn.execute(
            "UPDATE reportes SET estado='ERROR', worker=%s, error=%s, fin=NOW() WHERE id=%s RETURNING id, estado",
            (d.worker, d.error, reporte_id),
        ).fetchone()
    if not fila:
        raise HTTPException(status_code=404, detail="Reporte no encontrado")
    return a_json(fila)
