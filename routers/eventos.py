"""
routers/eventos.py — Gestión de eventos, opciones, seña y recordatorios
"""

from fastapi import APIRouter, HTTPException
from database import get_db
from models import (EventoCreate, EventoUpdate, ConfirmarSenaRequest,
                    CategoriaEventoCreate, OpcionEventoCreate, OpcionEventoUpdate)
import secrets
from datetime import date, timedelta

router = APIRouter(prefix="/eventos", tags=["Eventos"])


# ── Categorías y Opciones (configuración del menú de eventos) ──────────
@router.get("/categorias")
def listar_categorias():
    with get_db() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM categorias_evento WHERE activo=TRUE ORDER BY orden, nombre")
        cats = c.fetchall()
        result = []
        for cat in cats:
            c.execute(
                "SELECT * FROM opciones_evento WHERE categoria_id=%s AND activo=TRUE ORDER BY nombre",
                (cat["id"],)
            )
            result.append({**dict(cat), "opciones": c.fetchall()})
        return result


@router.post("/categorias", status_code=201)
def crear_categoria(data: CategoriaEventoCreate):
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            "INSERT INTO categorias_evento (nombre, descripcion, orden) VALUES (%s,%s,%s) RETURNING *",
            (data.nombre, data.descripcion, data.orden)
        )
        return c.fetchone()


@router.post("/opciones", status_code=201)
def crear_opcion(data: OpcionEventoCreate):
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            "INSERT INTO opciones_evento (categoria_id, nombre, descripcion, precio_adicional) VALUES (%s,%s,%s,%s) RETURNING *",
            (data.categoria_id, data.nombre, data.descripcion, data.precio_adicional)
        )
        return c.fetchone()


@router.put("/opciones/{opcion_id}")
def actualizar_opcion(opcion_id: int, data: OpcionEventoUpdate):
    fields = {k: v for k, v in data.model_dump().items() if v is not None}
    if not fields:
        raise HTTPException(400, "Sin campos para actualizar.")
    set_clause = ", ".join(f"{k}=%s" for k in fields)
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            f"UPDATE opciones_evento SET {set_clause} WHERE id=%s RETURNING *",
            (*fields.values(), opcion_id)
        )
        row = c.fetchone()
        if not row:
            raise HTTPException(404, "Opción no encontrada.")
        return row


# ── Eventos ────────────────────────────────────────────────────────────
@router.get("/")
def listar_eventos(estado: str = None):
    with get_db() as conn:
        c = conn.cursor()
        if estado:
            c.execute("SELECT * FROM eventos WHERE estado=%s ORDER BY fecha_evento", (estado,))
        else:
            c.execute("SELECT * FROM eventos ORDER BY fecha_evento DESC")
        return c.fetchall()


@router.get("/calendario")
def calendario(desde: str = None, hasta: str = None):
    with get_db() as conn:
        c = conn.cursor()
        if desde and hasta:
            c.execute(
                "SELECT * FROM eventos WHERE fecha_evento BETWEEN %s AND %s ORDER BY fecha_evento, hora_inicio",
                (desde, hasta)
            )
        else:
            c.execute(
                "SELECT * FROM eventos WHERE fecha_evento >= CURRENT_DATE ORDER BY fecha_evento, hora_inicio"
            )
        return c.fetchall()


@router.post("/", status_code=201)
def crear_evento(data: EventoCreate):
    token = secrets.token_urlsafe(16)
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            """INSERT INTO eventos
               (cliente_nombre, cliente_telefono, cliente_email,
                fecha_evento, hora_inicio, hora_fin, salon,
                monto_total, notas, link_token)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
            (data.cliente_nombre, data.cliente_telefono, data.cliente_email,
             data.fecha_evento, data.hora_inicio, data.hora_fin,
             data.salon, data.monto_total, data.notas, token)
        )
        evento = c.fetchone()
        evento_id = evento["id"]

        for opcion_id in data.opciones_ids:
            c.execute(
                "INSERT INTO selecciones_evento (evento_id, opcion_id) VALUES (%s,%s) ON CONFLICT DO NOTHING",
                (evento_id, opcion_id)
            )
        return evento


@router.get("/{evento_id}")
def get_evento(evento_id: int):
    with get_db() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM eventos WHERE id=%s", (evento_id,))
        evento = c.fetchone()
        if not evento:
            raise HTTPException(404, "Evento no encontrado.")

        c.execute(
            """SELECT se.opcion_id, oe.nombre AS opcion, oe.precio_adicional,
                      ce.nombre AS categoria
               FROM selecciones_evento se
               JOIN opciones_evento oe ON oe.id = se.opcion_id
               JOIN categorias_evento ce ON ce.id = oe.categoria_id
               WHERE se.evento_id = %s""",
            (evento_id,)
        )
        selecciones = c.fetchall()
        return {**dict(evento), "selecciones": selecciones}


@router.put("/{evento_id}")
def actualizar_evento(evento_id: int, data: EventoUpdate):
    with get_db() as conn:
        c = conn.cursor()
        update_data = {k: v for k, v in data.model_dump().items()
                       if v is not None and k != "opciones_ids"}
        if update_data:
            set_clause = ", ".join(f"{k}=%s" for k in update_data)
            c.execute(
                f"UPDATE eventos SET {set_clause} WHERE id=%s RETURNING *",
                (*update_data.values(), evento_id)
            )
            if not c.fetchone():
                raise HTTPException(404, "Evento no encontrado.")

        if data.opciones_ids is not None:
            c.execute("DELETE FROM selecciones_evento WHERE evento_id=%s", (evento_id,))
            for opcion_id in data.opciones_ids:
                c.execute(
                    "INSERT INTO selecciones_evento (evento_id, opcion_id) VALUES (%s,%s) ON CONFLICT DO NOTHING",
                    (evento_id, opcion_id)
                )
        return {"ok": True}


@router.post("/confirmar-sena")
def confirmar_sena(data: ConfirmarSenaRequest):
    with get_db() as conn:
        c = conn.cursor()
        c.execute(
            """UPDATE eventos
               SET monto_sena=%s, estado='confirmado', fecha_confirmacion=CURRENT_DATE
               WHERE id=%s RETURNING *""",
            (data.monto_sena, data.evento_id)
        )
        evento = c.fetchone()
        if not evento:
            raise HTTPException(404, "Evento no encontrado.")

        # Crear recordatorio automático a 10 días
        fecha_recordatorio = evento["fecha_evento"] - timedelta(days=10)
        c.execute(
            "INSERT INTO recordatorios (evento_id, tipo, fecha_envio) VALUES (%s, 'recordatorio_10d', %s)",
            (data.evento_id, fecha_recordatorio)
        )

        # Notificar empleados activos
        c.execute("SELECT id FROM empleados WHERE activo=TRUE")
        empleados = c.fetchall()
        for emp in empleados:
            c.execute(
                """INSERT INTO disponibilidad_evento (evento_id, empleado_id)
                   VALUES (%s, %s) ON CONFLICT DO NOTHING""",
                (data.evento_id, emp["id"])
            )

        return {"ok": True, "ticket_token": evento["link_token"]}


# ── Link público del cliente (sin login) ──────────────────────────────
@router.get("/public/{token}")
def vista_publica_evento(token: str):
    with get_db() as conn:
        c = conn.cursor()
        c.execute("SELECT * FROM eventos WHERE link_token=%s", (token,))
        evento = c.fetchone()
        if not evento:
            raise HTTPException(404, "Link inválido o expirado.")

        c.execute(
            """SELECT oe.nombre AS opcion, oe.precio_adicional, ce.nombre AS categoria
               FROM selecciones_evento se
               JOIN opciones_evento oe ON oe.id = se.opcion_id
               JOIN categorias_evento ce ON ce.id = oe.categoria_id
               WHERE se.evento_id = %s
               ORDER BY ce.orden""",
            (evento["id"],)
        )
        selecciones = c.fetchall()

        # Opciones NO elegidas para re-ofrecer
        c.execute(
            """SELECT oe.nombre, oe.precio_adicional, ce.nombre AS categoria
               FROM opciones_evento oe
               JOIN categorias_evento ce ON ce.id = oe.categoria_id
               WHERE oe.activo=TRUE
               AND oe.id NOT IN (
                   SELECT opcion_id FROM selecciones_evento WHERE evento_id=%s
               )""",
            (evento["id"],)
        )
        no_elegidas = c.fetchall()

        return {
            "cliente":      evento["cliente_nombre"],
            "fecha":        str(evento["fecha_evento"]),
            "hora_inicio":  str(evento["hora_inicio"]),
            "hora_fin":     str(evento["hora_fin"]),
            "salon":        evento["salon"],
            "monto_total":  float(evento["monto_total"]),
            "monto_sena":   float(evento["monto_sena"]),
            "selecciones":  selecciones,
            "no_elegidas":  no_elegidas,
        }
