# RapiFood — Sistema distribuido de pedidos de comida rápida

Proyecto Práctico Integrador — Computación Paralela y Distribuida (UTEPSA)
Autor: Richard Junior Montaño Flores — Docente: Ing. Adhemar Romero

RapiFood gestiona el menú y los pedidos de un restaurante de comida rápida (operación
**síncrona** vía REST) y genera reportes de ventas en segundo plano (procesamiento
**asíncrono** con RabbitMQ y dos Workers que compiten por la misma cola).

## Arquitectura

```
                 Navegador (Windows)
                        │  http://192.168.56.10
┌───────────────── VM1  vm1-app  192.168.56.10 ─────────────────┐
│  frontend (React + Bootstrap, nginx :80)                      │
│        │ REST/JSON                                            │
│  gateway (FastAPI :8000)  ── /api/productos, /api/pedidos ──► ms1-negocio (FastAPI :8001)
│        │                                                      │        │
│        │ /api/reportes                                        │   PostgreSQL :5432
│        │                                                      │   db_negocio | db_reportes
└────────┼──────────────────────────────────────────────────────┘        ▲
         │ REST                                                          │
┌────────▼──────── VM2  vm2-proc  192.168.56.20 ────────────────┐        │
│  ms2-reportes (FastAPI :8002) ──publica──► RabbitMQ :5672      │ db_reportes
│        ▲                                  cola reportes_rapifood        │
│        │ guarda resultado                 │            │       │        │
│        └───────────────────────── worker-1      worker-2       │        │
│                                     └──── leen pedidos vía API de MS1 (:8001)
└────────────────────────────────────────────────────────────────┘
```

| Componente | VM | Puerto | Función |
|---|---|---|---|
| frontend | VM1 | 80 | Interfaz web; solo habla con el Gateway |
| gateway | VM1 | 8000 | Punto único de entrada, enruta a MS1/MS2, registra cada petición |
| ms1-negocio | VM1 | 8001 | CRUD de productos y pedidos, cambio de estado, resumen |
| postgres | VM1 | 5432 | `db_negocio` (MS1) y `db_reportes` (MS2) |
| ms2-reportes | VM2 | 8002 | Recibe solicitudes, publica tareas, guarda estado y resultado |
| rabbitmq | VM2 | 5672 / 15672 | Cola durable `reportes_rapifood` |
| worker-1, worker-2 | VM2 | — | Mismo código, misma cola, `prefetch_count=1`, ack manual |

Los Workers **no** acceden a las tablas de MS1: leen los pedidos por la API REST de MS1
y guardan el resultado por los endpoints internos de MS2.

## Flujo de un reporte

1. Frontend → `POST /api/reportes {tipo}` → Gateway → MS2.
2. MS2 inserta el reporte (`PENDIENTE`) en `db_reportes` y publica el mensaje persistente en RabbitMQ (responde 202).
3. Un Worker libre toma el mensaje → `PUT /internal/reportes/{id}/inicio` (`PROCESANDO`).
4. El Worker obtiene los pedidos con `GET /pedidos?incluir_items=true` de MS1 y calcula.
5. `PUT /internal/reportes/{id}/resultado` (`FINALIZADO`, worker, duración) y `basic_ack`.
6. El frontend consulta el estado cada 2 s y muestra qué Worker lo procesó.

Tipos de reporte: `ventas_resumen`, `productos_top`, `ventas_por_categoria`, `ventas_por_tipo`.

Cada tarea añade una carga simulada configurable (`CARGA_EXTRA` en `vm2/.env`, 3 s por defecto)
para que la diferencia entre 1 y 2 Workers sea medible en la demostración.

## Endpoints principales (a través del Gateway, prefijo `/api`)

| Método | Ruta | Servicio |
|---|---|---|
| GET | /api/salud | Gateway (verifica MS1 y MS2) |
| GET, POST | /api/productos | MS1 |
| GET, PUT, DELETE | /api/productos/{id} | MS1 |
| GET, POST | /api/pedidos | MS1 |
| GET, DELETE | /api/pedidos/{id} | MS1 |
| PUT | /api/pedidos/{id}/estado | MS1 |
| GET | /api/resumen | MS1 |
| POST | /api/reportes | MS2 |
| POST | /api/reportes/lote | MS2 (N tareas de golpe) |
| GET | /api/reportes, /api/reportes/{id}, /api/reportes/lotes | MS2 |

Documentación interactiva: `http://192.168.56.10:8001/docs` (MS1) y `http://192.168.56.20:8002/docs` (MS2).

## Despliegue

Ver [docs/GUIA_DESPLIEGUE.md](docs/GUIA_DESPLIEGUE.md). Resumen:

```bash
# VM1
cd rapifood-distribuido/vm1 && docker compose up -d --build
# VM2
cd rapifood-distribuido/vm2 && docker compose up -d --build
# datos de ejemplo (desde VM1)
python3 scripts/sembrar_datos.py
```

Guion de la demostración: [docs/GUION_DEMO.md](docs/GUION_DEMO.md).

## Estructura

```
vm1/  docker-compose.yml, .env, postgres/, ms1-negocio/, gateway/, frontend/
vm2/  docker-compose.yml, .env, ms2-reportes/, worker/
scripts/  preparar_vm.sh, sembrar_datos.py, prueba_rendimiento.py
docs/  GUIA_DESPLIEGUE.md, GUION_DEMO.md
```
