"""
database.py — Conexión y creación de tablas PostgreSQL
FUNTASTIC Sistema de Gestión
"""

import os
import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager

DATABASE_URL = os.environ.get("DATABASE_URL", "")


@contextmanager
def get_db():
    """Context manager para conexiones PostgreSQL."""
    conn = psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Crea todas las tablas si no existen."""
    with get_db() as conn:
        c = conn.cursor()
        c.execute("""
        -- ───────────────────────────────────────
        -- CAFETERÍA
        -- ───────────────────────────────────────
        CREATE TABLE IF NOT EXISTS productos (
            id          SERIAL PRIMARY KEY,
            nombre      TEXT    NOT NULL UNIQUE,
            precio      NUMERIC(10,2) NOT NULL CHECK (precio >= 0),
            categoria   TEXT    NOT NULL DEFAULT 'General',
            activo      BOOLEAN NOT NULL DEFAULT TRUE
        );

        CREATE TABLE IF NOT EXISTS pedidos (
            id              SERIAL PRIMARY KEY,
            fecha           DATE    NOT NULL,
            mesa            TEXT    NOT NULL,
            ocupacion       INTEGER NOT NULL,
            producto        TEXT    NOT NULL,
            cantidad        INTEGER NOT NULL CHECK (cantidad > 0),
            precio_unitario NUMERIC(10,2) NOT NULL,
            subtotal        NUMERIC(10,2) NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tickets (
            ticket_id   TEXT    PRIMARY KEY,
            fecha       DATE    NOT NULL,
            mesa        TEXT    NOT NULL,
            ocupacion   INTEGER NOT NULL,
            medio_pago  TEXT    NOT NULL CHECK (medio_pago IN ('Efectivo','Transferencia')),
            subtotal    NUMERIC(10,2) NOT NULL,
            descuento   NUMERIC(10,2) NOT NULL DEFAULT 0,
            total       NUMERIC(10,2) NOT NULL,
            timestamp   TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE TABLE IF NOT EXISTS caja (
            fecha           DATE    PRIMARY KEY,
            saldo_inicial   NUMERIC(10,2) NOT NULL DEFAULT 0
        );

        -- ───────────────────────────────────────
        -- STOCK E INVENTARIO
        -- ───────────────────────────────────────
        CREATE TABLE IF NOT EXISTS insumos (
            id                  SERIAL PRIMARY KEY,
            nombre              TEXT    NOT NULL UNIQUE,
            categoria           TEXT    NOT NULL,
            unidad              TEXT    NOT NULL,
            stock_actual        NUMERIC(10,3) NOT NULL DEFAULT 0,
            stock_minimo        NUMERIC(10,3) NOT NULL DEFAULT 0,
            fecha_vencimiento   DATE,
            tipo                TEXT    NOT NULL DEFAULT 'cafeteria'
                                CHECK (tipo IN ('cafeteria','eventos')),
            activo              BOOLEAN NOT NULL DEFAULT TRUE
        );

        CREATE TABLE IF NOT EXISTS recetas (
            id              SERIAL PRIMARY KEY,
            producto_id     INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
            insumo_id       INTEGER NOT NULL REFERENCES insumos(id)   ON DELETE CASCADE,
            cantidad_usada  NUMERIC(10,4) NOT NULL,
            UNIQUE (producto_id, insumo_id)
        );

        CREATE TABLE IF NOT EXISTS movimientos_stock (
            id          SERIAL PRIMARY KEY,
            insumo_id   INTEGER NOT NULL REFERENCES insumos(id),
            tipo        TEXT    NOT NULL CHECK (tipo IN ('entrada','salida')),
            cantidad    NUMERIC(10,3) NOT NULL,
            motivo      TEXT,
            fecha       TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        -- ───────────────────────────────────────
        -- EVENTOS
        -- ───────────────────────────────────────
        CREATE TABLE IF NOT EXISTS eventos (
            id                  SERIAL PRIMARY KEY,
            cliente_nombre      TEXT    NOT NULL,
            cliente_telefono    TEXT,
            cliente_email       TEXT,
            fecha_evento        DATE    NOT NULL,
            hora_inicio         TIME    NOT NULL,
            hora_fin            TIME    NOT NULL,
            salon               TEXT    NOT NULL DEFAULT 'Principal',
            estado              TEXT    NOT NULL DEFAULT 'presupuesto'
                                CHECK (estado IN ('presupuesto','confirmado','cancelado','realizado')),
            monto_total         NUMERIC(10,2) NOT NULL DEFAULT 0,
            monto_sena          NUMERIC(10,2) NOT NULL DEFAULT 0,
            fecha_confirmacion  DATE,
            link_token          TEXT    UNIQUE,
            notas               TEXT,
            created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE TABLE IF NOT EXISTS categorias_evento (
            id          SERIAL PRIMARY KEY,
            nombre      TEXT    NOT NULL UNIQUE,
            descripcion TEXT,
            orden       INTEGER NOT NULL DEFAULT 0,
            activo      BOOLEAN NOT NULL DEFAULT TRUE
        );

        CREATE TABLE IF NOT EXISTS opciones_evento (
            id                  SERIAL PRIMARY KEY,
            categoria_id        INTEGER NOT NULL REFERENCES categorias_evento(id) ON DELETE CASCADE,
            nombre              TEXT    NOT NULL,
            descripcion         TEXT,
            precio_adicional    NUMERIC(10,2) NOT NULL DEFAULT 0,
            activo              BOOLEAN NOT NULL DEFAULT TRUE
        );

        CREATE TABLE IF NOT EXISTS selecciones_evento (
            id          SERIAL PRIMARY KEY,
            evento_id   INTEGER NOT NULL REFERENCES eventos(id) ON DELETE CASCADE,
            opcion_id   INTEGER NOT NULL REFERENCES opciones_evento(id),
            UNIQUE (evento_id, opcion_id)
        );

        CREATE TABLE IF NOT EXISTS recordatorios (
            id          SERIAL PRIMARY KEY,
            evento_id   INTEGER NOT NULL REFERENCES eventos(id) ON DELETE CASCADE,
            tipo        TEXT    NOT NULL,
            fecha_envio TIMESTAMPTZ,
            enviado     BOOLEAN NOT NULL DEFAULT FALSE
        );

        -- ───────────────────────────────────────
        -- RRHH
        -- ───────────────────────────────────────
        CREATE TABLE IF NOT EXISTS empleados (
            id          SERIAL PRIMARY KEY,
            nombre      TEXT    NOT NULL,
            telefono    TEXT,
            email       TEXT,
            rol         TEXT    NOT NULL DEFAULT 'Staff',
            activo      BOOLEAN NOT NULL DEFAULT TRUE
        );

        CREATE TABLE IF NOT EXISTS disponibilidad_evento (
            id              SERIAL PRIMARY KEY,
            evento_id       INTEGER NOT NULL REFERENCES eventos(id) ON DELETE CASCADE,
            empleado_id     INTEGER NOT NULL REFERENCES empleados(id),
            estado          TEXT    NOT NULL DEFAULT 'pendiente'
                            CHECK (estado IN ('pendiente','confirmado','no_disponible')),
            fecha_respuesta TIMESTAMPTZ,
            UNIQUE (evento_id, empleado_id)
        );
        """)
    print("✅ Base de datos inicializada correctamente.")
