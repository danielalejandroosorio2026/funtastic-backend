"""
routers/stock.py — Insumos, recetas, movimientos y alertas
"""

from fastapi import APIRouter, HTTPException
from database import get_db
from models import InsumoCreate, InsumoUpdate, RecetaCreate, MovimientoCreate
from datetime import date, timedelta

router = APIRouter(prefix="/stock", tags=["Stock"])


# ── Insumos ────────────────────────────────────────────────────────────
@router.get("/insumos")
def listar_insumos(tipo: str = None, solo_activos: bool = True):
    with get_db() as conn:
        c = conn.cursor()
        conds = ["activo=TRUE"] if solo_activos else []
        if tipo:
            conds.append(f"tipo='{tipo}'")
        where = "WHERE " + " AND ".join(conds) if conds else ""
        c.execute(f"SELECT * FROM insumos {where} ORDER BY categoria, nombre")
        return c.fetchall()


@router.post("/insumos", status_code=201)
def crear_insumo(data: InsumoCreate):
    with get_db() as conn:
        c = conn.cursor()
        try:
            c.execute(
                """INSERT INTO insumos
                   (nombre, categoria, unidad, stock_actual, stock_minimo,
                    fecha_vencimiento, tipo)
                   VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
                (data.nombre, data.categoria, data.unidad,
                 data.stock_actual, data.stock_minimo,
                 data.fecha_vencimiento, data.tipo)
            )
            return c.fetchone()
        except Exception:
            raise HTTPException(400, "Ya existe un insumo con ese nombre.")


@router.put("/insumos/{insumo_id}")
def actualizar_insumo(insumo_id: int, data: InsumoUpdate):
    fields = {k: v for k, v in data.model_dump().items() if v is not None}
    if not fields:
        raise HTTPException(400, "Sin campos para actualizar.")
    set_clause = ", ".join(f"{k}=%s" for k in fields)
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            f"UPDATE insumos SET {set_clause} WHERE id=%s RETURNING *",
            (*fields.values(), insumo_id)
        )
        row = c.fetchone()
        if not row:
            raise HTTPException(404, "Insumo no encontrado.")
        return row


# ── Alertas ────────────────────────────────────────────────────────────
@router.get("/alertas")
def get_alertas(dias_vencimiento: int = 7):
    hoy = date.today()
    limite = hoy + timedelta(days=dias_vencimiento)
    with get_db() as conn:
        c = conn.cursor()

        c.execute(
            "SELECT * FROM insumos WHERE activo=TRUE AND stock_actual <= stock_minimo AND stock_minimo > 0"
        )
        stock_bajo = c.fetchall()

        c.execute(
            "SELECT * FROM insumos WHERE activo=TRUE AND fecha_vencimiento IS NOT NULL AND fecha_vencimiento <= %s",
            (limite,)
        )
        por_vencer = c.fetchall()

        return {
            "stock_bajo":   stock_bajo,
            "por_vencer":   por_vencer,
            "total_alertas": len(stock_bajo) + len(por_vencer),
        }


# ── Recetas ────────────────────────────────────────────────────────────
@router.get("/recetas/{producto_id}")
def get_receta(producto_id: int):
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            """SELECT r.id, r.insumo_id, i.nombre AS insumo_nombre,
                      i.unidad, r.cantidad_usada
               FROM recetas r
               JOIN insumos i ON i.id = r.insumo_id
               WHERE r.producto_id = %s""",
            (producto_id,)
        )
        return c.fetchall()


@router.post("/recetas", status_code=201)
def guardar_receta(data: RecetaCreate):
    """Reemplaza la receta completa de un producto."""
    with get_db() as conn:
        c = conn.cursor()
        c.execute("DELETE FROM recetas WHERE producto_id=%s", (data.producto_id,))
        for item in data.items:
            c.execute(
                """INSERT INTO recetas (producto_id, insumo_id, cantidad_usada)
                   VALUES (%s,%s,%s) ON CONFLICT (producto_id, insumo_id)
                   DO UPDATE SET cantidad_usada=EXCLUDED.cantidad_usada""",
                (data.producto_id, item.insumo_id, item.cantidad_usada)
            )
        return {"ok": True, "items_guardados": len(data.items)}


# ── Movimientos manuales ───────────────────────────────────────────────
@router.post("/movimientos", status_code=201)
def registrar_movimiento(data: MovimientoCreate):
    with get_db() as conn:
        c = conn.cursor()
        c.execute("SELECT stock_actual FROM insumos WHERE id=%s", (data.insumo_id,))
        insumo = c.fetchone()
        if not insumo:
            raise HTTPException(404, "Insumo no encontrado.")

        nuevo_stock = float(insumo["stock_actual"])
        if data.tipo == "entrada":
            nuevo_stock += float(data.cantidad)
        else:
            nuevo_stock -= float(data.cantidad)
            if nuevo_stock < 0:
                raise HTTPException(400, "Stock insuficiente para registrar salida.")

        c.execute(
            "UPDATE insumos SET stock_actual=%s WHERE id=%s",
            (nuevo_stock, data.insumo_id)
        )
        c.execute(
            "INSERT INTO movimientos_stock (insumo_id, tipo, cantidad, motivo) VALUES (%s,%s,%s,%s) RETURNING *",
            (data.insumo_id, data.tipo, data.cantidad, data.motivo)
        )
        return c.fetchone()


@router.get("/movimientos")
def listar_movimientos(insumo_id: int = None, limit: int = 100):
    with get_db() as conn:
        c = conn.cursor()
        if insumo_id:
            c.execute(
                "SELECT m.*, i.nombre AS insumo_nombre FROM movimientos_stock m JOIN insumos i ON i.id=m.insumo_id WHERE m.insumo_id=%s ORDER BY m.fecha DESC LIMIT %s",
                (insumo_id, limit)
            )
        else:
            c.execute(
                "SELECT m.*, i.nombre AS insumo_nombre FROM movimientos_stock m JOIN insumos i ON i.id=m.insumo_id ORDER BY m.fecha DESC LIMIT %s",
                (limit,)
            )
        return c.fetchall()
