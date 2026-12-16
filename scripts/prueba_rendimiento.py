"""Prueba de rendimiento: publica un lote de N reportes y mide el tiempo total.

Ejecutar una vez con 1 Worker activo y otra con 2 Workers:
    python prueba_rendimiento.py                    # 10 tareas, gateway 192.168.56.10
    python prueba_rendimiento.py http://IP:8000 20

Solo usa la biblioteca estándar de Python.
"""
import json
import sys
import time
from urllib.request import Request, urlopen

GATEWAY = (sys.argv[1] if len(sys.argv) > 1 else "http://192.168.56.10:8000").rstrip("/") + "/api"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 10


def llamar(metodo, ruta, cuerpo=None):
    datos = json.dumps(cuerpo).encode("utf-8") if cuerpo is not None else None
    req = Request(GATEWAY + ruta, data=datos, method=metodo, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


inicio = time.perf_counter()
lote = llamar("POST", "/reportes/lote", {"cantidad": N})["lote"]
print(f"{lote}: {N} tareas publicadas en RabbitMQ. Esperando a los Workers...")
while True:
    tareas = llamar("GET", f"/reportes?lote={lote}&limite={N}")
    hechas = sum(t["estado"] in ("FINALIZADO", "ERROR") for t in tareas)
    print(f"  {hechas}/{N} terminadas  ({time.perf_counter() - inicio:5.1f} s)", end="\r")
    if hechas == N:
        break
    time.sleep(0.5)
total = time.perf_counter() - inicio

por_worker = {}
for t in tareas:
    por_worker[t["worker"]] = por_worker.get(t["worker"], 0) + 1
print(f"\n\nLote {lote}: {N} tareas en {total:.2f} s")
for w, n in sorted(por_worker.items()):
    print(f"  {w}: {n} tareas")
errores = [t for t in tareas if t["estado"] == "ERROR"]
if errores:
    print(f"  ATENCIÓN: {len(errores)} tareas con ERROR")
