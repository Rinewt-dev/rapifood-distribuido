"""Microservicio 1 - Gestión del negocio (RapiFood).

Administra el menú (productos) y los pedidos del restaurante.
Es el único dueño de la base db_negocio.
"""
import os
import time
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://rapifood:rapifood123@localhost:5432/db_negocio")
NOMBRE_SERVICIO = "ms1-negocio"

ESTADOS_PEDIDO = ["PENDIENTE", "PREPARANDO", "LISTO", "ENTREGADO", "CANCELADO"]
CATEGORIAS = ["HAMBURGUESAS", "POLLO", "PAPAS", "BEBIDAS", "POSTRES", "COMBOS"]

app = FastAPI(title="RapiFood - Microservicio 1: Gestión del negocio", version="1.0.0")


@contextmanager
def conexion():
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        yield conn


def crear_tablas():
    sql = """
    CREATE TABLE IF NOT EXISTS productos (
        id          SERIAL PRIMARY KEY,
        nombre      VARCHAR(80)  NOT NULL UNIQUE,
        categoria   VARCHAR(30)  NOT NULL,
        precio      NUMERIC(10,2) NOT NULL CHECK (precio > 0),
        disponible  BOOLEAN NOT NULL DEFAULT TRUE,
        creado_en   TIMESTAMP NOT NULL DEFAULT NOW()
    );
    CREATE TABLE IF NOT EXISTS pedidos (
        id          SERIAL PRIMARY KEY,
        cliente     VARCHAR(80) NOT NULL,
        tipo        VARCHAR(20) NOT NULL DEFAULT 'MESA',
        estado      VARCHAR(20) NOT NULL DEFAULT 'PENDIENTE',
        total       NUMERIC(10,2) NOT NULL DEFAULT 0,
        creado_en   TIMESTAMP NOT NULL DEFAULT NOW()
    );
    CREATE TABLE IF NOT EXISTS pedido_items (
        id              SERIAL PRIMARY KEY,
        pedido_id       INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
        producto_id     INTEGER REFERENCES productos(id) ON DELETE SET NULL,
        nombre_producto VARCHAR(80) NOT NULL,
        categoria       VARCHAR(30) NOT NULL,
        cantidad        INTEGER NOT NULL CHECK (cantidad > 0),
        precio_unitario NUMERIC(10,2) NOT NULL,
        subtotal        NUMERIC(10,2) NOT NULL
    );
    """
    with conexion() as conn:
        conn.execute(sql)


@app.on_event("startup")
def inicio():
    # PostgreSQL puede tardar en aceptar conexiones: se reintenta.
    for intento in range(1, 31):
        try:
            crear_tablas()
            print(f"[{NOMBRE_SERVICIO}] Conectado a PostgreSQL y tablas listas.", flush=True)
            return
        except psycopg.OperationalError as e:
            print(f"[{NOMBRE_SERVICIO}] Esperando PostgreSQL ({intento}/30): {e}", flush=True)
            time.sleep(2)
    raise RuntimeError("No se pudo conectar a PostgreSQL")


def a_float(fila: dict) -> dict:
    """Convierte Decimal y datetime para que el JSON sea simple."""
    salida = {}
    for k, v in fila.items():
        if isinstance(v, Decimal):
            salida[k] = float(v)
        elif isinstance(v, datetime):
            salida[k] = v.isoformat(timespec="seconds")
        else:
            salida[k] = v
    return salida


# ---------------------------------------------------------------- modelos
class ProductoEntrada(BaseModel):
    nombre: str = Field(min_length=2, max_length=80)
    categoria: str = Field(description="HAMBURGUESAS, POLLO, PAPAS, BEBIDAS, POSTRES o COMBOS")
    precio: float = Field(gt=0)
    disponible: bool = True


class ItemPedido(BaseModel):
    producto_id: int = Field(gt=0)
    cantidad: int = Field(gt=0, le=50)


class PedidoEntrada(BaseModel):
    cliente: str = Field(min_length=2, max_length=80)
    tipo: str = Field(default="MESA", description="MESA, LLEVAR o DELIVERY")
    items: List[ItemPedido] = Field(min_length=1)


class CambioEstado(BaseModel):
    estado: str


# ---------------------------------------------------------------- salud
@app.get("/salud")
def salud():
    with conexion() as conn:
        conn.execute("SELECT 1")
    return {"estado": "disponible", "servicio": NOMBRE_SERVICIO, "base_de_datos": "db_negocio"}


# ---------------------------------------------------------------- productos (CRUD)
def validar_categoria(categoria: str) -> str:
    c = categoria.strip().upper()
    if c not in CATEGORIAS:
        raise HTTPException(status_code=422, detail=f"Categoría inválida. Use una de: {', '.join(CATEGORIAS)}")
    return c


@app.get("/productos")
def listar_productos(solo_disponibles: bool = False):
    sql = "SELECT * FROM productos"
    if solo_disponibles:
        sql += " WHERE disponible = TRUE"
    sql += " ORDER BY categoria, nombre"
    with conexion() as conn:
        return [a_float(f) for f in conn.execute(sql).fetchall()]


@app.get("/productos/{producto_id}")
def obtener_producto(producto_id: int):
    with conexion() as conn:
        fila = conn.execute("SELECT * FROM productos WHERE id = %s", (producto_id,)).fetchone()
    if not fila:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return a_float(fila)


@app.post("/productos", status_code=201)
def crear_producto(p: ProductoEntrada):
    categoria = validar_categoria(p.categoria)
    try:
        with conexion() as conn:
            fila = conn.execute(
                "INSERT INTO productos (nombre, categoria, precio, disponible) VALUES (%s, %s, %s, %s) RETURNING *",
                (p.nombre.strip(), categoria, p.precio, p.disponible),
            ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Ya existe un producto con ese nombre")
    return a_float(fila)


@app.put("/productos/{producto_id}")
def modificar_producto(producto_id: int, p: ProductoEntrada):
    categoria = validar_categoria(p.categoria)
    try:
        with conexion() as conn:
            fila = conn.execute(
                "UPDATE productos SET nombre=%s, categoria=%s, precio=%s, disponible=%s WHERE id=%s RETURNING *",
                (p.nombre.strip(), categoria, p.precio, p.disponible, producto_id),
            ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Ya existe un producto con ese nombre")
    if not fila:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return a_float(fila)


@app.delete("/productos/{producto_id}")
def eliminar_producto(producto_id: int):
    with conexion() as conn:
        fila = conn.execute("DELETE FROM productos WHERE id=%s RETURNING id, nombre", (producto_id,)).fetchone()
    if not fila:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return {"mensaje": "Producto eliminado", "producto": fila}


# ---------------------------------------------------------------- pedidos (operaciones)
def cargar_items(conn, ids: List[int]) -> dict:
    if not ids:
        return {}
    filas = conn.execute(
        "SELECT * FROM pedido_items WHERE pedido_id = ANY(%s) ORDER BY id", (ids,)
    ).fetchall()
    por_pedido = {}
    for f in filas:
        por_pedido.setdefault(f["pedido_id"], []).append(a_float(f))
    return por_pedido


@app.get("/pedidos")
def listar_pedidos(
    estado: Optional[str] = None,
    incluir_items: bool = False,
    limite: int = Query(default=500, ge=1, le=100000),
):
    sql, params = "SELECT * FROM pedidos", []
    if estado:
        sql += " WHERE estado = %s"
        params.append(estado.upper())
    sql += " ORDER BY id DESC LIMIT %s"
    params.append(limite)
    with conexion() as conn:
        pedidos = [a_float(f) for f in conn.execute(sql, params).fetchall()]
        if incluir_items:
            items = cargar_items(conn, [p["id"] for p in pedidos])
            for p in pedidos:
                p["items"] = items.get(p["id"], [])
    return pedidos


@app.get("/pedidos/{pedido_id}")
def obtener_pedido(pedido_id: int):
    with conexion() as conn:
        fila = conn.execute("SELECT * FROM pedidos WHERE id=%s", (pedido_id,)).fetchone()
        if not fila:
            raise HTTPException(status_code=404, detail="Pedido no encontrado")
        pedido = a_float(fila)
        pedido["items"] = cargar_items(conn, [pedido_id]).get(pedido_id, [])
    return pedido


@app.post("/pedidos", status_code=201)
def crear_pedido(p: PedidoEntrada):
    tipo = p.tipo.strip().upper()
    if tipo not in ("MESA", "LLEVAR", "DELIVERY"):
        raise HTTPException(status_code=422, detail="Tipo inválido. Use MESA, LLEVAR o DELIVERY")
    with conexion() as conn:
        with conn.transaction():
            pedido = conn.execute(
                "INSERT INTO pedidos (cliente, tipo) VALUES (%s, %s) RETURNING *", (p.cliente.strip(), tipo)
            ).fetchone()
            total = Decimal("0")
            for item in p.items:
                prod = conn.execute("SELECT * FROM productos WHERE id=%s", (item.producto_id,)).fetchone()
                if not prod:
                    raise HTTPException(status_code=404, detail=f"Producto {item.producto_id} no existe")
                if not prod["disponible"]:
                    raise HTTPException(status_code=409, detail=f"El producto '{prod['nombre']}' no está disponible")
                subtotal = prod["precio"] * item.cantidad
                total += subtotal
                conn.execute(
                    """INSERT INTO pedido_items
                       (pedido_id, producto_id, nombre_producto, categoria, cantidad, precio_unitario, subtotal)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (pedido["id"], prod["id"], prod["nombre"], prod["categoria"], item.cantidad, prod["precio"], subtotal),
                )
            conn.execute("UPDATE pedidos SET total=%s WHERE id=%s", (total, pedido["id"]))
    return obtener_pedido(pedido["id"])


@app.put("/pedidos/{pedido_id}/estado")
def cambiar_estado(pedido_id: int, cambio: CambioEstado):
    estado = cambio.estado.strip().upper()
    if estado not in ESTADOS_PEDIDO:
        raise HTTPException(status_code=422, detail=f"Estado inválido. Use: {', '.join(ESTADOS_PEDIDO)}")
    with conexion() as conn:
        fila = conn.execute("UPDATE pedidos SET estado=%s WHERE id=%s RETURNING *", (estado, pedido_id)).fetchone()
    if not fila:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    return a_float(fila)


@app.delete("/pedidos/{pedido_id}")
def eliminar_pedido(pedido_id: int):
    with conexion() as conn:
        fila = conn.execute("DELETE FROM pedidos WHERE id=%s RETURNING id, cliente", (pedido_id,)).fetchone()
    if not fila:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    return {"mensaje": "Pedido eliminado", "pedido": fila}


@app.get("/resumen")
def resumen():
    """Contadores rápidos para el tablero del frontend."""
    with conexion() as conn:
        r = conn.execute(
            """SELECT (SELECT COUNT(*) FROM productos) AS productos,
                      (SELECT COUNT(*) FROM pedidos) AS pedidos,
                      (SELECT COALESCE(SUM(total),0) FROM pedidos WHERE estado <> 'CANCELADO') AS vendido"""
        ).fetchone()
    return a_float(r)
