"""API Gateway (RapiFood).

Único punto de entrada del frontend. Reenvía cada solicitud al microservicio
que corresponde:
  /api/productos, /api/pedidos, /api/resumen  ->  Microservicio 1 (VM1)
  /api/reportes                               ->  Microservicio 2 (VM2)
El frontend nunca habla con PostgreSQL, RabbitMQ ni con los microservicios.
"""
import os
import time
from datetime import datetime

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

URL_MS1 = os.getenv("URL_MS1", "http://ms1-negocio:8001")
URL_MS2 = os.getenv("URL_MS2", "http://192.168.56.20:8002")

RUTAS = {
    "productos": ("ms1-negocio", URL_MS1),
    "pedidos": ("ms1-negocio", URL_MS1),
    "resumen": ("ms1-negocio", URL_MS1),
    "reportes": ("ms2-reportes", URL_MS2),
}

app = FastAPI(title="RapiFood - API Gateway", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["X-Atendido-Por", "X-Tiempo-Ms"])
cliente = httpx.AsyncClient(timeout=30)


@app.get("/api/salud")
async def salud():
    estado = {"gateway": "disponible"}
    for nombre, url in (("ms1-negocio", URL_MS1), ("ms2-reportes", URL_MS2)):
        try:
            r = await cliente.get(f"{url}/salud", timeout=5)
            estado[nombre] = r.json().get("estado", "desconocido") if r.status_code == 200 else f"error {r.status_code}"
        except httpx.HTTPError:
            estado[nombre] = "no disponible"
    return estado


@app.api_route("/api/{recurso}{resto:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def reenviar(recurso: str, resto: str, request: Request):
    if recurso not in RUTAS:
        return Response(content='{"detail":"Ruta no encontrada en el Gateway"}', status_code=404,
                        media_type="application/json")
    nombre, base = RUTAS[recurso]
    destino = f"{base}/{recurso}{resto}"
    inicio = time.perf_counter()
    try:
        r = await cliente.request(
            request.method, destino,
            params=request.query_params,
            content=await request.body(),
            headers={"Content-Type": request.headers.get("content-type", "application/json")},
        )
    except httpx.HTTPError as e:
        print(f"[gateway] {request.method} /api/{recurso}{resto} -> {nombre} NO DISPONIBLE ({e!r})", flush=True)
        return Response(content=f'{{"detail":"{nombre} no disponible"}}', status_code=503,
                        media_type="application/json", headers={"X-Atendido-Por": f"gateway -> {nombre}"})
    ms = int((time.perf_counter() - inicio) * 1000)
    print(f"[{datetime.now():%H:%M:%S}] [gateway] {request.method} /api/{recurso}{resto} -> {nombre} "
          f"({r.status_code}, {ms} ms)", flush=True)
    return Response(content=r.content, status_code=r.status_code, media_type="application/json",
                    headers={"X-Atendido-Por": f"gateway -> {nombre}", "X-Tiempo-Ms": str(ms)})
