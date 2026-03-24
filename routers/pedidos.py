"""
routers/pedidos.py — Comandas abiertas por mesa
"""

from fastapi import APIRouter, HTTPException
from database import get_db
from models import PedidoCreate

router = APIRouter(prefix="/pedidos", tags=["Pedidos"])


@router.get("/")
def get_pedidos_mesa(fecha: str, mesa: str, ocupacion: int):
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            "SELECT * FROM pedidos WHERE fecha=%s AND mesa=%s AND ocupacion=%s ORDER BY id",
            (fecha, mesa, ocupacion)
        )
        return c.fetchall()


@router.post("/", status_code=201)
def agregar_pedido(data: PedidoCreate):
    subtotal = data.cantidad * data.precio_unitario
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            """INSERT INTO pedidos
               (fecha, mesa, ocupacion, producto, cantidad, precio_unitario, subtotal)
               VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
            (data.fecha, data.mesa, data.ocupacion,
             data.producto, data.cantidad, data.precio_unitario, subtotal)
        )
        return c.fetchone()


@router.delete("/{pedido_id}")
def eliminar_pedido(pedido_id: int):
    with get_db() as conn:
        c = conn.cursor()
        c.execute("DELETE FROM pedidos WHERE id=%s RETURNING id", (pedido_id,))
        if not c.fetchone():
            raise HTTPException(404, "Pedido no encontrado.")
        return {"ok": True}
