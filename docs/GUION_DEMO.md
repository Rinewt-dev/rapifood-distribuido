# Guion de la demostración (sección 7 de la guía)

Tener abiertas: terminal VM1, terminal VM2, navegador con http://192.168.56.10 y http://192.168.56.20:15672.
Comandos de VM1 se ejecutan en `~/rapifood-distribuido/vm1`; los de VM2 en `~/rapifood-distribuido/vm2`.

## 1. Las dos VMs se comunican
```bash
# VM1
hostname; ip -4 -br addr; ping -c 2 192.168.56.20
# VM2
hostname; ip -4 -br addr; ping -c 2 192.168.56.10
```

## 2. Contenedores activos en cada VM
```bash
docker compose ps        # VM1: frontend, gateway, ms1-negocio, postgres
docker compose ps        # VM2: rabbitmq, ms2-reportes, worker-1, worker-2
```

## 3. Registrar datos y verlos en PostgreSQL
En la web: **Menú** → crear un producto; **Nuevo pedido** → registrar un pedido. Luego en VM1:
```bash
docker exec -it rapifood-postgres psql -U rapifood -d db_negocio -c "SELECT id, cliente, tipo, estado, total FROM pedidos ORDER BY id DESC LIMIT 5;"
docker exec -it rapifood-postgres psql -U rapifood -d db_negocio -c "\dt"
docker exec -it rapifood-postgres psql -U rapifood -d db_reportes -c "\dt"
```
Explicar: una instancia PostgreSQL, dos bases separadas (MS1 usa `db_negocio`, MS2 usa `db_reportes`).

## 4. El Gateway atiende las solicitudes
```bash
# VM1
docker compose logs -f gateway
```
Navegar por la web: cada línea muestra `[hora] [gateway] GET /api/pedidos -> ms1-negocio (200, 12 ms)`.
Al registrar productos, pedidos o reportes, el mensaje verde indica "(gateway -> ms1-negocio)" o "(gateway -> ms2-reportes)". El frontend nunca llama a MS1/MS2 directamente.

## 5. Solicitar varios reportes
Pestaña **Reportes** → pedir varios tipos (ventas_resumen, productos_top, etc.). Se ve PENDIENTE → PROCESANDO → FINALIZADO.

## 6. Las tareas pasan por la cola
Para ver la cola acumular mensajes, detener un momento a los dos Workers:
```bash
# VM2
docker compose stop worker-1 worker-2
```
En la web pulsar **Lote de 10 tareas**. En RabbitMQ (pestaña *Queues* → `reportes_rapifood`): **Ready = 10**.
```bash
docker compose start worker-1 worker-2
```
La cola baja a 0 mientras los Workers procesan.

## 7. Ambos Workers escuchan la misma cola
RabbitMQ → *Queues* → `reportes_rapifood` → **Consumers: 2**. También:
```bash
docker exec rapifood-rabbitmq rabbitmqctl list_consumers
```

## 8. Ambos Workers procesan tareas
```bash
# VM2
docker compose logs -f worker-1 worker-2
```
Pulsar **Lote de 10 tareas**: las líneas `Tarea recibida` se reparten entre worker-1 y worker-2.

## 9. Qué Worker procesó cada tarea
En la web, la tabla de reportes tiene la columna **Worker** y el detalle dice "Procesado por worker-X". En SQL (VM1):
```bash
docker exec -it rapifood-postgres psql -U rapifood -d db_reportes -c "SELECT lote, worker, COUNT(*) FROM reportes GROUP BY lote, worker ORDER BY lote;"
```

## 10. Detener un Worker: el otro continúa
```bash
# VM2
docker compose stop worker-2
docker compose ps
```
Pulsar **Lote de 10 tareas**: todas las tareas las procesa worker-1 (RabbitMQ muestra Consumers: 1). No se pierde ninguna.

## 11. Reiniciar el Worker
```bash
docker compose start worker-2
docker compose logs --tail 5 worker-2    # "Esperando tareas..."
```
Consumers vuelve a 2 y el siguiente lote se reparte otra vez.

## 12. Comparación 1 Worker vs 2 Workers (≥ 10 tareas)
```bash
# VM2: solo un worker
docker compose stop worker-2
# VM1
cd ~/rapifood-distribuido && python3 scripts/prueba_rendimiento.py http://192.168.56.10:8000 10
# VM2: los dos workers
docker compose start worker-2
# VM1
python3 scripts/prueba_rendimiento.py http://192.168.56.10:8000 10
```
También visible en la web: tabla **Comparación de lotes (1 Worker vs 2 Workers)** (tiempo y tareas por Worker).

| Escenario | Tareas | Tiempo esperado | Reparto |
|---|---|---|---|
| 1 Worker | 10 | ≈ 31–33 s | worker-1: 10 |
| 2 Workers | 10 | ≈ 16–17 s | 5 / 5 |

(Anotar los tiempos reales medidos el día de la presentación.)

**Explicación:** cada tarea tarda ~3 s (cálculo + carga simulada). Con `prefetch_count=1` RabbitMQ entrega
una tarea a cada Worker libre (*Competing Consumers*); con dos Workers se procesan dos tareas en paralelo
y el tiempo total se reduce casi a la mitad (speedup ≈ 1,9). No llega a 2 exactos por la latencia de red,
las consultas a MS1/MS2 y porque con 10 tareas el último par marca el final. Si se agregan más Workers el
tiempo seguiría bajando hasta que el cuello de botella pase a ser MS1, la red o la CPU de VM2 (2 vCPU).

## Preguntas típicas del docente
- **¿Por qué asíncrono?** Los reportes recorren todos los pedidos; si fueran síncronos bloquearían al usuario. Con la cola el usuario recibe 202 al instante y consulta el estado.
- **¿Qué pasa si un Worker muere a mitad de una tarea?** El ack es manual y se envía al terminar; si se cae antes, RabbitMQ reentrega el mensaje al otro Worker.
- **¿Qué pasa si se reinicia RabbitMQ?** La cola es durable y los mensajes persistentes (`delivery_mode=2`) con volumen `rabbit_data`.
- **¿Los Workers tocan la base de MS1?** No: leen por la API REST de MS1 y guardan por la API interna de MS2.
- **¿Por qué el Gateway?** Punto único de entrada: el frontend solo conoce una URL; centraliza enrutamiento, registro (logs) y CORS.
