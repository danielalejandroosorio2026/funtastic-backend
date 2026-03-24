"""
routers/tickets.py — Cierre de mesa, generación de ticket y descuento de stock
"""

from fastapi import APIRouter, HTTPException
from database import get_db
from models import CerrarMesaRequest
from datetime import datetime

router = APIRouter(prefix="/tickets", tags=["Tickets"])

DESCUENTO_EFECTIVO = 10  # %


def _generar_ticket_id(fecha, mesa, ocupacion, total):
    fecha_fmt = str(fecha).replace("-", "")
    return f"{fecha_fmt}-M{mesa}-O{ocupacion}-T{int(total)}"


def _render_ticket(fecha, mesa, ocupacion, pedidos, medio_pago,
                   subtotal, descuento, total, ticket_id):
    W = 42
    def sep(ch="─"): return ch * W
    def ctr(t):       return t.center(W)
    def fila(a, b, w=26): return f"{a:<{w}}{b:>{W-w}}"

    lines = [
        sep("═"), ctr("★  F U N T A S T I C  ★"),
        ctr("Salón de Fiestas & Cafetería"), sep(),
        fila("Fecha:", str(fecha)),
        fila("Mesa:", str(mesa)),
        fila("Turno:", f"#{ocupacion}"),
        fila("Ticket ID:", ticket_id[-18:]),
        sep(),
        f"{'PRODUCTO':<24}{'CANT':>4}{'P.U.':>7}{'TOTAL':>7}",
        sep(),
    ]
    for p in pedidos:
        nom = str(p["producto"])[:23]
        lines.append(
            f"{nom:<24}{int(p['cantidad']):>4}"
            f"${float(p['precio_unitario']):>6,.0f}"
            f"${float(p['subtotal']):>6,.0f}"
        )
    lines += [
        sep(),
        fila("SUBTOTAL:", f"${float(subtotal):>10,.0f}"),
    ]
    if descuento > 0:
        lines.append(fila(f"Descuento {DESCUENTO_EFECTIVO}% Efectivo:", f"-${float(descuento):>9,.0f}"))
    lines += [
        sep(),
        fila("TOTAL A PAGAR:", f"${float(total):>10,.0f}"),
        fila("Medio de Pago:", medio_pago),
        sep("═"),
        ctr("¡Muchas gracias por su visita!"),
        ctr("🎉  ¡Volvé pronto!  🎉"),
        sep("═"),
    ]
    return "\n".join(lines)


def _descontar_stock_por_receta(conn, producto_nombre, cantidad_vendida):
    """Descuenta insumos según la receta del producto."""
    c = conn.cursor()
    c.execute(
        """SELECT r.insumo_id, r.cantidad_usada, i.nombre
           FROM recetas r
           JOIN productos p ON p.id = r.producto_id
           JOIN insumos i   ON i.id = r.insumo_id
           WHERE p.nombre = %s""",
        (producto_nombre,)
    )
    receta = c.fetchall()
    for item in receta:
        total_uso = float(item["cantidad_usada"]) * cantidad_vendida
        c.execute(
            "UPDATE insumos SET stock_actual = stock_actual - %s WHERE id = %s",
            (total_uso, item["insumo_id"])
        )
        c.execute(
            """INSERT INTO movimientos_stock (insumo_id, tipo, cantidad, motivo)
               VALUES (%s, 'salida', %s, %s)""",
            (item["insumo_id"], total_uso, f"Venta automática: {producto_nombre}")
        )


@router.post("/cerrar-mesa")
def cerrar_mesa(data: CerrarMesaRequest):
    with get_db() as conn:
        c = conn.cursor()

        # 1. Obtener pedidos de la mesa
        c.execute(
            "SELECT * FROM pedidos WHERE fecha=%s AND mesa=%s AND ocupacion=%s",
            (data.fecha, data.mesa, data.ocupacion)
        )
        pedidos = c.fetchall()
        if not pedidos:
            raise HTTPException(400, "No hay pedidos para esta mesa.")

        # 2. Calcular totales
        subtotal  = sum(float(p["subtotal"]) for p in pedidos)
        descuento = round(subtotal * DESCUENTO_EFECTIVO / 100, 2) if data.medio_pago == "Efectivo" else 0
        total     = round(subtotal - descuento, 2)

        # 3. Generar y validar ticket ID
        ticket_id = _generar_ticket_id(data.fecha, data.mesa, data.ocupacion, total)
        c.execute("SELECT 1 FROM tickets WHERE ticket_id=%s", (ticket_id,))
        if c.fetchone():
            raise HTTPException(409, f"Ticket duplicado: {ticket_id}")

        # 4. Guardar ticket
        c.execute(
            """INSERT INTO tickets
               (ticket_id, fecha, mesa, ocupacion, medio_pago, subtotal, descuento, total)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
            (ticket_id, data.fecha, data.mesa, data.ocupacion,
             data.medio_pago, subtotal, descuento, total)
        )

        # 5. Descontar stock por receta
        for p in pedidos:
            _descontar_stock_por_receta(conn, p["producto"], int(p["cantidad"]))

        # 6. Limpiar comanda
        c.execute(
            "DELETE FROM pedidos WHERE fecha=%s AND mesa=%s AND ocupacion=%s",
            (data.fecha, data.mesa, data.ocupacion)
        )

        # 7. Generar texto del ticket
        ticket_txt = _render_ticket(
            data.fecha, data.mesa, data.ocupacion,
            pedidos, data.medio_pago, subtotal, descuento, total, ticket_id
        )

        return {
            "ticket_id":  ticket_id,
            "subtotal":   subtotal,
            "descuento":  descuento,
            "total":      total,
            "ticket_txt": ticket_txt,
        }


@router.get("/")
def listar_tickets(fecha: str = None):
    with get_db() as conn:
        c = conn.cursor()
        if fecha:
            c.execute(
                "SELECT * FROM tickets WHERE fecha=%s ORDER BY timestamp DESC", (fecha,)
            )
        else:
            c.execute("SELECT * FROM tickets ORDER BY timestamp DESC LIMIT 200")
        return c.fetchall()
