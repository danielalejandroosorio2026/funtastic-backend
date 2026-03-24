"""
routers/caja.py — Apertura de caja y resumen financiero del día
"""

from fastapi import APIRouter, HTTPException
from database import get_db
from models import AbrirCajaRequest

router = APIRouter(prefix="/caja", tags=["Caja"])


@router.post("/abrir")
def abrir_caja(data: AbrirCajaRequest):
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            "INSERT INTO caja (fecha, saldo_inicial) VALUES (%s,%s) ON CONFLICT DO NOTHING RETURNING *",
            (data.fecha, data.saldo_inicial)
        )
        row = c.fetchone()
        if not row:
            raise HTTPException(400, "La caja ya fue abierta hoy.")
        return row


@router.get("/estado")
def estado_caja(fecha: str):
    with get_db() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM caja WHERE fecha=%s", (fecha,))
        return c.fetchone()


@router.get("/resumen")
def resumen_dia(fecha: str):
    with get_db() as conn:
        c = conn.cursor()

        c.execute("SELECT saldo_inicial FROM caja WHERE fecha=%s", (fecha,))
        caja = c.fetchone()
        saldo_ini = float(caja["saldo_inicial"]) if caja else 0

        c.execute(
            "SELECT COALESCE(SUM(total),0) FROM tickets WHERE fecha=%s AND medio_pago='Efectivo'",
            (fecha,)
        )
        efectivo = float(c.fetchone()[0])

        c.execute(
            "SELECT COALESCE(SUM(total),0) FROM tickets WHERE fecha=%s AND medio_pago='Transferencia'",
            (fecha,)
        )
        transferencia = float(c.fetchone()[0])

        total = efectivo + transferencia

        return {
            "fecha":         fecha,
            "saldo_inicial": saldo_ini,
            "efectivo":      efectivo,
            "transferencia": transferencia,
            "total":         total,
            "caja_real":     saldo_ini + efectivo,
        }


@router.get("/reportes")
def reportes_historicos():
    """Resumen agrupado por fecha para el módulo de reportes."""
    with get_db() as conn:
        c = conn.cursor()
        c.execute("""
            SELECT
                fecha,
                COUNT(*)                                            AS tickets,
                SUM(total)                                          AS total,
                SUM(CASE WHEN medio_pago='Efectivo'      THEN total ELSE 0 END) AS efectivo,
                SUM(CASE WHEN medio_pago='Transferencia' THEN total ELSE 0 END) AS transferencia,
                AVG(total)                                          AS ticket_promedio
            FROM tickets
            GROUP BY fecha
            ORDER BY fecha DESC
        """)
        return c.fetchall()
