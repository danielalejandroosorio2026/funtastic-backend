"""
routers/productos.py — CRUD de productos / catálogo de precios
"""

from fastapi import APIRouter, HTTPException
from database import get_db
from models import ProductoCreate, ProductoUpdate

router = APIRouter(prefix="/productos", tags=["Productos"])


@router.get("/")
def listar_productos(solo_activos: bool = True):
    with get_db() as conn:
        c = conn.cursor()
        if solo_activos:
            c.execute("SELECT * FROM productos WHERE activo=TRUE ORDER BY categoria, nombre")
        else:
            c.execute("SELECT * FROM productos ORDER BY categoria, nombre")
        return c.fetchall()


@router.post("/", status_code=201)
def crear_producto(data: ProductoCreate):
    with get_db() as conn:
        c = conn.cursor()
        try:
            c.execute(
                "INSERT INTO productos (nombre, precio, categoria) VALUES (%s,%s,%s) RETURNING *",
                (data.nombre, data.precio, data.categoria)
            )
            return c.fetchone()
        except Exception:
            raise HTTPException(400, "Ya existe un producto con ese nombre.")


@router.put("/{prod_id}")
def actualizar_producto(prod_id: int, data: ProductoUpdate):
    fields = {k: v for k, v in data.model_dump().items() if v is not None}
    if not fields:
        raise HTTPException(400, "Sin campos para actualizar.")
    set_clause = ", ".join(f"{k}=%s" for k in fields)
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            f"UPDATE productos SET {set_clause} WHERE id=%s RETURNING *",
            (*fields.values(), prod_id)
        )
        row = c.fetchone()
        if not row:
            raise HTTPException(404, "Producto no encontrado.")
        return row


@router.delete("/{prod_id}")
def desactivar_producto(prod_id: int):
    with get_db() as conn:
        c = conn.cursor()
        c.execute("UPDATE productos SET activo=FALSE WHERE id=%s RETURNING id", (prod_id,))
        if not c.fetchone():
            raise HTTPException(404, "Producto no encontrado.")
        return {"ok": True}
