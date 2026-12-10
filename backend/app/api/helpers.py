"""Helpers de presentación y validación compartidos por los routers."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ApiError, campo
from app.models import (
    Empresa,
    EmpresaEstado,
    Paquete,
    PaqueteEstado,
    Usuario,
)
from app.schemas import UsuarioOut

ROLES_DETALLADOS = {
    "super_admin": ["super_admin"],
    "empresa_admin": ["empresa", "empresa_admin"],
    "empresa_usuario": ["empresa", "empresa_usuario"],
    "vendedor": ["vendedor"],
    "cliente": ["cliente"],
}


def usuario_out(usuario: Usuario) -> UsuarioOut:
    rol = usuario.rol.value if hasattr(usuario.rol, "value") else str(usuario.rol)
    detalle = "empresa_admin" if rol == "empresa" and usuario.subrol == "admin" else None
    if rol == "empresa" and usuario.subrol != "admin":
        detalle = "empresa_usuario"
    return UsuarioOut(
        id=usuario.id,
        tenant_id=usuario.tenant_id,
        email=usuario.email,
        nombre=usuario.nombre,
        rol=rol,
        subrol=usuario.subrol,
        roles=ROLES_DETALLADOS.get(detalle or rol, [rol]),
        empresa_id=usuario.empresa_id,
        vendedor_id=usuario.vendedor_id,
        activo=usuario.activo,
    )


def hoy() -> date:
    return date.today()


def vigente(paquete: Paquete, referencia: date | None = None) -> bool:
    referencia = referencia or hoy()
    desde = paquete.vigencia_desde
    hasta = paquete.vigencia_hasta
    return (
        desde is not None
        and hasta is not None
        and desde <= referencia <= hasta
        and paquete.departure_date is not None
        and paquete.departure_date >= referencia
        and paquete.deleted_at is None
    )


def paquete_publicable(paquete: Paquete) -> list[dict[str, str]]:
    """Errores de obligatorios para publicar/vender (source of truth en API)."""
    faltantes: list[dict[str, str]] = []
    requeridos_texto = {
        "destination": paquete.destination,
        "departure_date": paquete.departure_date,
        "return_date": paquete.return_date,
        "duration_days": paquete.duration_days,
        "price": paquete.price,
        "currency": paquete.currency,
        "services_included": paquete.services_included,
        "services_not_included": paquete.services_not_included,
        "cancellation_conditions": paquete.cancellation_conditions,
        "vigencia_desde": paquete.vigencia_desde,
        "vigencia_hasta": paquete.vigencia_hasta,
        "habilitacion_numero": paquete.habilitacion_numero,
        "empresa_id": paquete.empresa_id,
    }
    for nombre, valor in requeridos_texto.items():
        if valor is None or (isinstance(valor, str) and not valor.strip()):
            faltantes.append(campo(nombre))
    if paquete.return_date and paquete.departure_date and paquete.return_date < paquete.departure_date:
        faltantes.append(campo("return_date", "Fecha de regreso posterior a la salida"))
    if (
        paquete.vigencia_hasta
        and paquete.vigencia_desde
        and paquete.vigencia_hasta < paquete.vigencia_desde
    ):
        faltantes.append(campo("vigencia_hasta", "Vigencia hasta posterior a vigencia desde"))
    return faltantes


def empresa_aprobada(db: Session, empresa_id: UUID) -> bool:
    empresa = db.get(Empresa, empresa_id)
    return empresa is not None and empresa.estado == EmpresaEstado.APROBADA


def estado_publico(paquete: Paquete) -> bool:
    return (
        paquete.status == PaqueteEstado.PUBLICADO
        and paquete.deleted_at is None
        and vigente(paquete)
    )


def snapshot(paquete: Paquete) -> dict[str, Any]:
    return {
        "id": str(paquete.id),
        "name": paquete.name,
        "destination": paquete.destination,
        "empresa_id": str(paquete.empresa_id),
        "habilitacion_numero": paquete.habilitacion_numero,
        "price": float(paquete.price) if paquete.price is not None else None,
        "currency": paquete.currency,
        "departure_date": paquete.departure_date.isoformat() if paquete.departure_date else None,
        "return_date": paquete.return_date.isoformat() if paquete.return_date else None,
        "vigencia_desde": paquete.vigencia_desde.isoformat() if paquete.vigencia_desde else None,
        "vigencia_hasta": paquete.vigencia_hasta.isoformat() if paquete.vigencia_hasta else None,
        "estado_al_momento": paquete.status.value
        if hasattr(paquete.status, "value")
        else str(paquete.status),
    }


def as_uuid(valor: str | UUID) -> UUID:
    return valor if isinstance(valor, UUID) else UUID(str(valor))


def paginate(consulta, limit: int, offset: int):
    return consulta.offset(offset).limit(limit).all()


def assert_empresa_activa(db: Session, empresa_id: UUID) -> None:
    if not empresa_aprobada(db, empresa_id):
        raise ApiError(
            422,
            "La empresa no está aprobada; no puede publicar.",
            [campo("empresa_id", "Empresa aprobada")],
        )


def proximo_mes(fecha: date | None = None) -> str:
    fecha = fecha or hoy()
    return f"{fecha.year:04d}-{fecha.month:02d}"


def vencido(paquete: Paquete, referencia: date | None = None) -> bool:
    referencia = referencia or hoy()
    return (
        (paquete.vigencia_hasta is not None and paquete.vigencia_hasta < referencia)
        or (paquete.departure_date is not None and paquete.departure_date < referencia)
    )
