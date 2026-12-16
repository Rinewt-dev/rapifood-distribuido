"""Carga el menú de RapiFood y pedidos de ejemplo A TRAVÉS DEL API GATEWAY.

Uso (desde Windows o desde una VM):
    python sembrar_datos.py                 # gateway en http://192.168.56.10:8000, 150 pedidos
    python sembrar_datos.py http://IP:8000 300

Solo usa la biblioteca estándar de Python.
"""
import json
import random
import sys
from urllib.request import Request, urlopen
from urllib.error import HTTPError

GATEWAY = (sys.argv[1] if len(sys.argv) > 1 else "http://192.168.56.10:8000").rstrip("/") + "/api"
N_PEDIDOS = int(sys.argv[2]) if len(sys.argv) > 2 else 150

MENU = [
    ("Hamburguesa clásica", "HAMBURGUESAS", 25), ("Hamburguesa doble", "HAMBURGUESAS", 35),
    ("Hamburguesa de pollo", "HAMBURGUESAS", 28), ("Pollo frito 2 presas", "POLLO", 30),
    ("Alitas BBQ x6", "POLLO", 32), ("Nuggets x8", "POLLO", 22), ("Papas fritas medianas", "PAPAS", 12),
    ("Papas fritas grandes", "PAPAS", 16), ("Salchipapa", "PAPAS", 18), ("Coca-Cola 500 ml", "BEBIDAS", 8),
    ("Jugo natural", "BEBIDAS", 10), ("Agua mineral", "BEBIDAS", 6), ("Helado de vainilla", "POSTRES", 9),
    ("Brownie", "POSTRES", 12), ("Combo clásico", "COMBOS", 38), ("Combo familiar", "COMBOS", 95),
]
CLIENTES = ["Ana", "Luis", "Carla", "Jorge", "María", "Pedro", "Sofía", "Diego", "Valeria", "Marco"]


def llamar(metodo, ruta, cuerpo=None):
    datos = json.dumps(cuerpo).encode("utf-8") if cuerpo is not None else None
    req = Request(GATEWAY + ruta, data=datos, method=metodo, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    existentes = {p["nombre"]: p for p in llamar("GET", "/productos")}
    for nombre, cat, precio in MENU:
        if nombre not in existentes:
            p = llamar("POST", "/productos", {"nombre": nombre, "categoria": cat, "precio": precio})
            existentes[nombre] = p
    ids = [p["id"] for p in existentes.values() if p["disponible"]]
    print(f"Menú listo: {len(ids)} productos")

    random.seed(42)
    for i in range(N_PEDIDOS):
        items = [{"producto_id": pid, "cantidad": random.randint(1, 3)} for pid in random.sample(ids, random.randint(1, 4))]
        tipo = random.choice(["MESA", "MESA", "LLEVAR", "DELIVERY"])
        pedido = llamar("POST", "/pedidos", {"cliente": random.choice(CLIENTES), "tipo": tipo, "items": items})
        estado = random.choices(["ENTREGADO", "LISTO", "PREPARANDO", "PENDIENTE", "CANCELADO"], [70, 8, 8, 8, 6])[0]
        if estado != "PENDIENTE":
            llamar("PUT", f"/pedidos/{pedido['id']}/estado", {"estado": estado})
        if (i + 1) % 25 == 0:
            print(f"  {i + 1}/{N_PEDIDOS} pedidos registrados")
    print("Datos de ejemplo cargados a través del API Gateway.")


if __name__ == "__main__":
    try:
        main()
    except HTTPError as e:
        print("Error HTTP:", e.code, e.read().decode("utf-8", "replace"))
    except OSError as e:
        print("No se pudo conectar al Gateway:", GATEWAY, e)
