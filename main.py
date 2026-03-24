"""
main.py — Entry point FastAPI
FUNTASTIC Sistema de Gestión Integral
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import init_db
from routers import productos, pedidos, tickets, caja, stock, eventos, rrhh

app = FastAPI(
    title="FUNTASTIC API",
    description="Sistema de gestión para salón de fiestas infantiles y cafetería",
    version="1.0.0",
)

# CORS — permite que el frontend en Vercel se comunique con este backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # En producción reemplazar con la URL de Vercel
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Registrar routers
app.include_router(productos.router)
app.include_router(pedidos.router)
app.include_router(tickets.router)
app.include_router(caja.router)
app.include_router(stock.router)
app.include_router(eventos.router)
app.include_router(rrhh.router)


@app.on_event("startup")
def startup():
    init_db()
    print("🎉 FUNTASTIC API iniciada correctamente.")


@app.get("/")
def root():
    return {"status": "ok", "app": "FUNTASTIC API v1.0"}


@app.get("/health")
def health():
    return {"status": "healthy"}
