"""Worker de reportes (RapiFood).

Dos contenedores ejecutan este mismo código (worker-1 y worker-2) y consumen
la misma cola de RabbitMQ (patrón Competing Consumers).

Por cada tarea:
  1. Avisa al Microservicio 2 que empieza (estado PROCESANDO + nombre del worker).
  2. Pide los pedidos al Microservicio 1 por REST (no toca su base de datos).
  3. Calcula las estadísticas del reporte.
  4. Envía el resultado al Microservicio 2 (estado FINALIZADO).
  5. Recién entonces confirma el mensaje (ACK).
"""
import json
import os
import socket
import time
from collections import defaultdict
from datetime import datetime

import httpx
import pika

WORKER = os.getenv("WORKER_NAME", socket.gethostname())
RABBIT_HOST = os.getenv("RABBIT_HOST", "rabbitmq")
RABBIT_USER = os.getenv("RABBIT_USER", "rapifood")
RABBIT_PASS = os.getenv("RABBIT_PASS", "rapifood123")
COLA = os.getenv("COLA_REPORTES", "reportes_rapifood")
URL_MS1 = os.getenv("URL_MS1", "http://192.168.56.10:8001")
URL_MS2 = os.getenv("URL_MS2", "http://ms2-reportes:8002")
# Segundos extra por tarea para simular un procesamiento pesado y poder
# observar la concurrencia. Con 0 solo cuenta el cálculo real.
CARGA_EXTRA = float(os.getenv("CARGA_EXTRA_SEGUNDOS", "3"))


def log(msg):
    print(f"[{datetime.now():%H:%M:%S}] [{WORKER}] {msg}", flush=True)


# ---------------------------------------------------------------- cálculo de reportes
def ventas_validas(pedidos):
    return [p for p in pedidos if p["estado"] != "CANCELADO"]


def reporte_ventas_resumen(pedidos):
    validos = ventas_validas(pedidos)
    total = sum(p["total"] for p in validos)
    por_estado = defaultdict(int)
    for p in pedidos:
        por_estado[p["estado"]] += 1
    totales = [p["total"] for p in validos]
    return {
        "pedidos_totales": len(pedidos),
        "pedidos_validos": len(validos),
        "pedidos_cancelados": por_estado.get("CANCELADO", 0),
        "total_vendido": round(total, 2),
        "ticket_promedio": round(total / len(validos), 2) if validos else 0,
        "ticket_minimo": round(min(totales), 2) if totales else 0,
        "ticket_maximo": round(max(totales), 2) if totales else 0,
        "pedidos_por_estado": dict(por_estado),
    }


def reporte_productos_top(pedidos):
    acumulado = defaultdict(lambda: {"cantidad": 0, "ingresos": 0.0})
    for p in ventas_validas(pedidos):
        for it in p["items"]:
            a = acumulado[it["nombre_producto"]]
            a["cantidad"] += it["cantidad"]
            a["ingresos"] += it["subtotal"]
    filas = [{"producto": k, "cantidad": v["cantidad"], "ingresos": round(v["ingresos"], 2)} for k, v in acumulado.items()]
    filas.sort(key=lambda f: f["cantidad"], reverse=True)
    return {"productos": filas[:10], "productos_distintos_vendidos": len(filas)}


def reporte_ventas_por_categoria(pedidos):
    acumulado = defaultdict(lambda: {"unidades": 0, "ingresos": 0.0})
    for p in ventas_validas(pedidos):
        for it in p["items"]:
            a = acumulado[it["categoria"]]
            a["unidades"] += it["cantidad"]
            a["ingresos"] += it["subtotal"]
    total = sum(v["ingresos"] for v in acumulado.values()) or 1
    filas = [
        {"categoria": k, "unidades": v["unidades"], "ingresos": round(v["ingresos"], 2),
         "porcentaje": round(100 * v["ingresos"] / total, 1)}
        for k, v in acumulado.items()
    ]
    filas.sort(key=lambda f: f["ingresos"], reverse=True)
    return {"categorias": filas}


def reporte_ventas_por_tipo(pedidos):
    acumulado = defaultdict(lambda: {"pedidos": 0, "ingresos": 0.0})
    for p in ventas_validas(pedidos):
        a = acumulado[p["tipo"]]
        a["pedidos"] += 1
        a["ingresos"] += p["total"]
    filas = [
        {"tipo": k, "pedidos": v["pedidos"], "ingresos": round(v["ingresos"], 2),
         "ticket_promedio": round(v["ingresos"] / v["pedidos"], 2)}
        for k, v in acumulado.items()
    ]
    filas.sort(key=lambda f: f["ingresos"], reverse=True)
    return {"tipos": filas}


CALCULOS = {
    "ventas_resumen": reporte_ventas_resumen,
    "productos_top": reporte_productos_top,
    "ventas_por_categoria": reporte_ventas_por_categoria,
    "ventas_por_tipo": reporte_ventas_por_tipo,
}


# ---------------------------------------------------------------- procesamiento de una tarea
def procesar(ch, method, properties, body):
    tarea = json.loads(body.decode("utf-8"))
    rid, tipo = tarea["id"], tarea["tipo"]
    log(f"Tarea recibida {rid[:8]} tipo={tipo}")
    try:
        with httpx.Client(timeout=30) as http:
            http.put(f"{URL_MS2}/internal/reportes/{rid}/inicio", json={"worker": WORKER}).raise_for_status()

            t0 = time.perf_counter()
            r = http.get(f"{URL_MS1}/pedidos", params={"incluir_items": "true", "limite": 100000})
            r.raise_for_status()
            pedidos = r.json()
            resultado = CALCULOS[tipo](pedidos)
            if CARGA_EXTRA > 0:
                time.sleep(CARGA_EXTRA)
            resultado["_meta"] = {
                "worker": WORKER,
                "pedidos_analizados": len(pedidos),
                "segundos_calculo": round(time.perf_counter() - t0, 3),
                "carga_extra_segundos": CARGA_EXTRA,
            }

            http.put(
                f"{URL_MS2}/internal/reportes/{rid}/resultado",
                json={"worker": WORKER, "resultado": resultado},
            ).raise_for_status()
        log(f"Tarea {rid[:8]} FINALIZADA ({len(pedidos)} pedidos analizados)")
    except Exception as e:  # el error queda registrado en el reporte
        log(f"ERROR en tarea {rid[:8]}: {e!r}")
        try:
            httpx.put(f"{URL_MS2}/internal/reportes/{rid}/error", json={"worker": WORKER, "error": repr(e)}, timeout=10)
        except Exception:
            pass
    # ACK después de procesar: si el worker muere antes, RabbitMQ reentrega la tarea.
    ch.basic_ack(delivery_tag=method.delivery_tag)


def main():
    credenciales = pika.PlainCredentials(RABBIT_USER, RABBIT_PASS)
    parametros = pika.ConnectionParameters(host=RABBIT_HOST, credentials=credenciales, heartbeat=60)
    while True:
        try:
            con = pika.BlockingConnection(parametros)
            canal = con.channel()
            canal.queue_declare(queue=COLA, durable=True)
            canal.basic_qos(prefetch_count=1)  # una tarea a la vez por worker
            canal.basic_consume(queue=COLA, on_message_callback=procesar, auto_ack=False)
            log(f"Conectado a RabbitMQ ({RABBIT_HOST}). Esperando tareas en '{COLA}'...")
            canal.start_consuming()
        except pika.exceptions.AMQPConnectionError as e:
            log(f"RabbitMQ no disponible, reintento en 3 s: {e!r}")
            time.sleep(3)
        except KeyboardInterrupt:
            log("Detenido.")
            break


if __name__ == "__main__":
    main()
