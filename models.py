"""
models.py — Schemas Pydantic para validación de datos
FUNTASTIC Sistema de Gestión
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date, time, datetime
from decimal import Decimal


# ══════════════════════════════════════════════════════
# PRODUCTOS
# ══════════════════════════════════════════════════════
class ProductoCreate(BaseModel):
    nombre:    str
    precio:    Decimal = Field(ge=0)
    categoria: str = "General"

class ProductoUpdate(BaseModel):
    nombre:    Optional[str]    = None
    precio:    Optional[Decimal] = None
    categoria: Optional[str]    = None
    activo:    Optional[bool]   = None

class Producto(ProductoCreate):
    id:     int
    activo: bool
    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════
# PEDIDOS
# ══════════════════════════════════════════════════════
class PedidoCreate(BaseModel):
    fecha:           date
    mesa:            str
    ocupacion:       int = Field(ge=1)
    producto:        str
    cantidad:        int = Field(ge=1)
    precio_unitario: Decimal

class Pedido(PedidoCreate):
    id:       int
    subtotal: Decimal
    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════
# TICKETS
# ══════════════════════════════════════════════════════
class CerrarMesaRequest(BaseModel):
    fecha:     date
    mesa:      str
    ocupacion: int
    medio_pago: str = Field(pattern="^(Efectivo|Transferencia)$")

class Ticket(BaseModel):
    ticket_id:  str
    fecha:      date
    mesa:       str
    ocupacion:  int
    medio_pago: str
    subtotal:   Decimal
    descuento:  Decimal
    total:      Decimal
    timestamp:  datetime
    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════
# CAJA
# ══════════════════════════════════════════════════════
class AbrirCajaRequest(BaseModel):
    fecha:         date
    saldo_inicial: Decimal = Field(ge=0)

class ResumenDia(BaseModel):
    fecha:         date
    saldo_inicial: Decimal
    efectivo:      Decimal
    transferencia: Decimal
    total:         Decimal
    caja_real:     Decimal  # saldo_inicial + efectivo


# ══════════════════════════════════════════════════════
# INSUMOS
# ══════════════════════════════════════════════════════
class InsumoCreate(BaseModel):
    nombre:             str
    categoria:          str
    unidad:             str
    stock_actual:       Decimal = Field(ge=0, default=0)
    stock_minimo:       Decimal = Field(ge=0, default=0)
    fecha_vencimiento:  Optional[date] = None
    tipo:               str = Field(pattern="^(cafeteria|eventos)$", default="cafeteria")

class InsumoUpdate(BaseModel):
    nombre:             Optional[str]     = None
    categoria:          Optional[str]     = None
    unidad:             Optional[str]     = None
    stock_actual:       Optional[Decimal] = None
    stock_minimo:       Optional[Decimal] = None
    fecha_vencimiento:  Optional[date]    = None
    tipo:               Optional[str]     = None
    activo:             Optional[bool]    = None

class Insumo(InsumoCreate):
    id:     int
    activo: bool
    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════
# RECETAS
# ══════════════════════════════════════════════════════
class RecetaItem(BaseModel):
    insumo_id:      int
    cantidad_usada: Decimal = Field(gt=0)

class RecetaCreate(BaseModel):
    producto_id: int
    items:       List[RecetaItem]

class RecetaDetalle(BaseModel):
    id:             int
    insumo_id:      int
    insumo_nombre:  str
    unidad:         str
    cantidad_usada: Decimal


# ══════════════════════════════════════════════════════
# MOVIMIENTOS DE STOCK
# ══════════════════════════════════════════════════════
class MovimientoCreate(BaseModel):
    insumo_id: int
    tipo:      str = Field(pattern="^(entrada|salida)$")
    cantidad:  Decimal = Field(gt=0)
    motivo:    Optional[str] = None


# ══════════════════════════════════════════════════════
# EVENTOS
# ══════════════════════════════════════════════════════
class EventoCreate(BaseModel):
    cliente_nombre:   str
    cliente_telefono: Optional[str] = None
    cliente_email:    Optional[str] = None
    fecha_evento:     date
    hora_inicio:      time
    hora_fin:         time
    salon:            str = "Principal"
    monto_total:      Decimal = Field(ge=0, default=0)
    notas:            Optional[str] = None
    opciones_ids:     List[int] = []

class EventoUpdate(BaseModel):
    cliente_nombre:   Optional[str]     = None
    cliente_telefono: Optional[str]     = None
    cliente_email:    Optional[str]     = None
    fecha_evento:     Optional[date]    = None
    hora_inicio:      Optional[time]    = None
    hora_fin:         Optional[time]    = None
    salon:            Optional[str]     = None
    estado:           Optional[str]     = None
    monto_total:      Optional[Decimal] = None
    monto_sena:       Optional[Decimal] = None
    notas:            Optional[str]     = None
    opciones_ids:     Optional[List[int]] = None

class ConfirmarSenaRequest(BaseModel):
    evento_id:   int
    monto_sena:  Decimal = Field(gt=0)


# ══════════════════════════════════════════════════════
# CATEGORIAS Y OPCIONES DE EVENTO
# ══════════════════════════════════════════════════════
class CategoriaEventoCreate(BaseModel):
    nombre:      str
    descripcion: Optional[str] = None
    orden:       int = 0

class OpcionEventoCreate(BaseModel):
    categoria_id:       int
    nombre:             str
    descripcion:        Optional[str] = None
    precio_adicional:   Decimal = Field(ge=0, default=0)

class OpcionEventoUpdate(BaseModel):
    nombre:           Optional[str]     = None
    descripcion:      Optional[str]     = None
    precio_adicional: Optional[Decimal] = None
    activo:           Optional[bool]    = None


# ══════════════════════════════════════════════════════
# EMPLEADOS
# ══════════════════════════════════════════════════════
class EmpleadoCreate(BaseModel):
    nombre:   str
    telefono: Optional[str] = None
    email:    Optional[str] = None
    rol:      str = "Staff"

class EmpleadoUpdate(BaseModel):
    nombre:   Optional[str]  = None
    telefono: Optional[str]  = None
    email:    Optional[str]  = None
    rol:      Optional[str]  = None
    activo:   Optional[bool] = None

class ResponderDisponibilidadRequest(BaseModel):
    evento_id:   int
    empleado_id: int
    estado:      str = Field(pattern="^(confirmado|no_disponible)$")
