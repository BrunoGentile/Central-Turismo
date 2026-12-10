"""Aplicación FastAPI del marketplace multi-tenant."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routers import (
    auth,
    busqueda,
    clientes,
    comisiones,
    cotizaciones,
    empresas,
    pagos,
    paquetes,
    suscripciones,
    ventas,
)
from app.core.config import settings
from app.core.errors import (
    ApiError,
    api_error_handler,
    http_error_handler,
    validation_error_handler,
)
from app.schemas import Health

app = FastAPI(
    title="Marketplace de paquetes turísticos",
    version="1.0.0",
    description="API multi-tenant. Contrato canónico: /contracts/openapi.yaml",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.add_exception_handler(ApiError, api_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(StarletteHTTPException, http_error_handler)

# El prefijo /api coincide con el cliente único del frontend existente.
app.include_router(auth.router, prefix="/api")
app.include_router(empresas.router, prefix="/api")
app.include_router(empresas.admin_router, prefix="/api")
app.include_router(paquetes.router, prefix="/api")
app.include_router(busqueda.router, prefix="/api")
app.include_router(cotizaciones.router, prefix="/api")
app.include_router(clientes.router, prefix="/api")
app.include_router(ventas.router, prefix="/api")
app.include_router(ventas.legacy_router, prefix="/api")
app.include_router(comisiones.router, prefix="/api")
app.include_router(suscripciones.router, prefix="/api")
app.include_router(pagos.router, prefix="/api")


@app.get("/api/health", response_model=Health, tags=["Health"])
def health():
    return Health(ok=True, hora=datetime.now(timezone.utc))
