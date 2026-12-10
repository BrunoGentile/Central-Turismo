"""Errores uniformes según /contracts/openapi.yaml."""
from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

ETIQUETAS = {
    "email": "Email",
    "contrasena": "Contraseña",
    "nombre": "Nombre",
    "cliente_nombre": "Nombre del cliente",
    "cliente_email": "Email del cliente",
    "paquetes": "Paquetes",
    "ids": "Ids de paquetes",
    "estado": "Estado",
    "destino": "Destino",
    "destination": "Destino",
    "departure_date": "Fecha de salida",
    "return_date": "Fecha de regreso",
    "duration_days": "Duración",
    "price": "Precio total",
    "currency": "Moneda",
    "services_included": "Qué incluye",
    "services_not_included": "Qué no incluye",
    "cancellation_conditions": "Política de cancelación",
    "vigencia_desde": "Vigencia desde",
    "vigencia_hasta": "Vigencia hasta",
    "habilitacion_numero": "Número de habilitación",
    "monto": "Monto",
    "moneda": "Moneda",
    "mensaje": "Mensaje",
}


class ApiError(Exception):
    def __init__(
        self,
        status: int,
        mensaje: str,
        campos: list[dict[str, str]] | None = None,
        detalle: dict[str, Any] | None = None,
        codigo: str | None = None,
    ) -> None:
        self.status = status
        self.mensaje = mensaje
        self.campos = campos or []
        self.detalle = detalle
        self.codigo = codigo
        super().__init__(mensaje)


def campo(nombre: str, etiqueta: str | None = None) -> dict[str, str]:
    return {"campo": nombre, "etiqueta": etiqueta or ETIQUETAS.get(nombre, nombre)}


def body(estatus: int, mensaje: str, campos=None, detalle=None, codigo=None) -> dict:
    return {
        "mensaje": mensaje,
        "codigo": codigo,
        "campos_faltantes": campos or [],
        "detalle": detalle,
    }


async def api_error_handler(_: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status,
        content=body(exc.status, exc.mensaje, exc.campos, exc.detalle, exc.codigo),
    )


async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    campos = []
    vistos = set()
    for error in exc.errors():
        nombre = str(error.get("loc", ("body", "campo"))[-1])
        if nombre in vistos:
            continue
        vistos.add(nombre)
        campos.append(campo(nombre))
    return JSONResponse(
        status_code=422,
        content=body(422, "Faltan campos obligatorios o son inválidos.", campos, None,
                     "validacion_fallida"),
    )


async def http_error_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=body(exc.status_code, str(exc.detail), None, None, "http_error"),
    )


def no_encontrado(recurso: str = "Recurso") -> ApiError:
    return ApiError(404, f"{recurso} no encontrado.", codigo="no_encontrado")


def sin_permiso() -> ApiError:
    return ApiError(403, "El rol no permite esta operación.", codigo="sin_permiso")
