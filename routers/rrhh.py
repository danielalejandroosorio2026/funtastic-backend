"""
routers/rrhh.py — Empleados y disponibilidad por evento
"""

from fastapi import APIRouter, HTTPException
from database import get_db
from models import EmpleadoCreate, EmpleadoUpdate, ResponderDisponibilidadRequest
from datetime import datetime

router = APIRouter(prefix="/rrhh", tags=["RRHH"])


@router.get("/empleados")
def listar_empleados(solo_activos: bool = True):
    with get_db() as conn:
        c = conn.cursor()
        where = "WHERE activo=TRUE" if solo_activos else ""
        c.execute(f"SELECT * FROM empleados {where} ORDER BY nombre")
        return c.fetchall()


@router.post("/empleados", status_code=201)
def crear_empleado(data: EmpleadoCreate):
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            "INSERT INTO empleados (nombre, telefono, email, rol) VALUES (%s,%s,%s,%s) RETURNING *",
            (data.nombre, data.telefono, data.email, data.rol)
        )
        return c.fetchone()


@router.put("/empleados/{emp_id}")
def actualizar_empleado(emp_id: int, data: EmpleadoUpdate):
    fields = {k: v for k, v in data.model_dump().items() if v is not None}
    if not fields:
        raise HTTPException(400, "Sin campos para actualizar.")
    set_clause = ", ".join(f"{k}=%s" for k in fields)
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            f"UPDATE empleados SET {set_clause} WHERE id=%s RETURNING *",
            (*fields.values(), emp_id)
        )
        row = c.fetchone()
        if not row:
            raise HTTPException(404, "Empleado no encontrado.")
        return row


@router.get("/disponibilidad/{evento_id}")
def get_disponibilidad_evento(evento_id: int):
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            """SELECT d.*, e.nombre AS empleado_nombre, e.rol, e.telefono
               FROM disponibilidad_evento d
               JOIN empleados e ON e.id = d.empleado_id
               WHERE d.evento_id = %s
               ORDER BY e.nombre""",
            (evento_id,)
        )
        disponibilidad = c.fetchall()

        confirmados      = sum(1 for d in disponibilidad if d["estado"] == "confirmado")
        no_disponibles   = sum(1 for d in disponibilidad if d["estado"] == "no_disponible")
        pendientes       = sum(1 for d in disponibilidad if d["estado"] == "pendiente")

        return {
            "disponibilidad": disponibilidad,
            "resumen": {
                "confirmados":    confirmados,
                "no_disponibles": no_disponibles,
                "pendientes":     pendientes,
                "total":          len(disponibilidad),
            }
        }


@router.post("/disponibilidad/responder")
def responder_disponibilidad(data: ResponderDisponibilidadRequest):
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            """UPDATE disponibilidad_evento
               SET estado=%s, fecha_respuesta=%s
               WHERE evento_id=%s AND empleado_id=%s
               RETURNING *""",
            (data.estado, datetime.now(), data.evento_id, data.empleado_id)
        )
        row = c.fetchone()
        if not row:
            raise HTTPException(404, "Registro de disponibilidad no encontrado.")
        return row


@router.get("/metricas")
def metricas_personal():
    with get_db() as conn:
        c = conn.cursor()
        c.execute("""
            SELECT
                e.id,
                e.nombre,
                e.rol,
                COUNT(d.id)                                                     AS eventos_asignados,
                SUM(CASE WHEN d.estado='confirmado'    THEN 1 ELSE 0 END)       AS confirmados,
                SUM(CASE WHEN d.estado='no_disponible' THEN 1 ELSE 0 END)       AS no_disponibles,
                SUM(CASE WHEN d.estado='pendiente'     THEN 1 ELSE 0 END)       AS pendientes,
                ROUND(
                    100.0 * SUM(CASE WHEN d.estado='confirmado' THEN 1 ELSE 0 END)
                    / NULLIF(COUNT(d.id), 0), 1
                )                                                               AS tasa_confirmacion
            FROM empleados e
            LEFT JOIN disponibilidad_evento d ON d.empleado_id = e.id
            WHERE e.activo = TRUE
            GROUP BY e.id, e.nombre, e.rol
            ORDER BY e.nombre
        """)
        return c.fetchall()
