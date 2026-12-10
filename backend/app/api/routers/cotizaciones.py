"""Cotizaciones del vendedor y link público de solo lectura."""
from __future__ import annotations

import secrets
from typing import Optional
from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import or_, select

from app.api.deps import DB, VendedorActual, vendedor_actual
from app.api.helpers import snapshot
from app.api.routers.busqueda import consulta_publica
from app.core.config import settings
from app.core.errors import ApiError, campo, no_encontrado
from app.models import Cliente, Cotizacion, Paquete
from app.schemas import (
    CotizacionCreate,
    CotizacionOut,
    CotizacionPublicaOut,
)

router = APIRouter(prefix="/cotizaciones", tags=["Cotizaciones"])


def _filtro_identificador(columna, identificador: str):
    try:
        return columna == UUID(identificador)
    except (ValueError, TypeError, AttributeError):
        return columna == identificador


@router.post("", response_model=CotizacionOut, status_code=201)
def crear(body: CotizacionCreate, usuario: VendedorActual, db: DB):
    vendedor = vendedor_actual(db, usuario)
    encontrados = {
        paquete.id: paquete
        for paquete in db.scalars(
            consulta_publica().where(Paquete.id.in_(body.paquetes))
        ).all()
    }
    faltantes = [id_ for id_ in body.paquetes if id_ not in encontrados]
    if faltantes:
        raise ApiError(
            422,
            "Los paquetes deben estar publicados y vigentes.",
            [campo("paquetes", "Paquetes publicados y vigentes")],
        )
    if body.cliente_id:
        cliente = db.scalar(
            select(Cliente).where(
                Cliente.id == body.cliente_id,
                Cliente.vendedor_id == vendedor.id,
                Cliente.tenant_id == usuario.tenant_id,
            )
        )
        if cliente is None:
            raise ApiError(
                422,
                "El cliente no pertenece al vendedor.",
                [campo("cliente_id", "Cliente del vendedor")],
            )

    ordenados = [encontrados[id_] for id_ in body.paquetes]
    total = sum(float(p.price or 0) for p in ordenados)
    moneda = body.moneda or next((p.currency for p in ordenados if p.currency), None)
    token = secrets.token_urlsafe(24)
    link = f"{settings.public_app_url}/cotizacion-publica.html?id={token}"
    cotizacion = Cotizacion(
        tenant_id=usuario.tenant_id,
        vendedor_id=vendedor.id,
        cliente_id=body.cliente_id,
        cliente_nombre=body.cliente_nombre,
        cliente_email=body.cliente_email,
        cliente_telefono=body.cliente_telefono,
        paquetes=[p.id for p in ordenados],
        paquetes_snapshot=[snapshot(p) for p in ordenados],
        notas=body.notas,
        total_estimado=total,
        moneda=moneda,
        estado=body.estado,
        token_publico=token,
        link=link,
    )
    db.add(cotizacion)
    db.commit()
    db.refresh(cotizacion)
    return cotizacion


@router.get("", response_model=list[CotizacionOut])
def listar(usuario: VendedorActual, db: DB):
    return db.scalars(
        select(Cotizacion)
        .where(
            Cotizacion.tenant_id == usuario.tenant_id,
            Cotizacion.vendedor_id == usuario.vendedor_id,
        )
        .order_by(Cotizacion.created_at.desc())
    ).all()


@router.get("/{identificador}", response_model=CotizacionOut)
def detalle(identificador: str, usuario: VendedorActual, db: DB):
    cotizacion = db.scalar(
        select(Cotizacion).where(
            Cotizacion.tenant_id == usuario.tenant_id,
            Cotizacion.vendedor_id == usuario.vendedor_id,
            or_(
                _filtro_identificador(Cotizacion.id, identificador),
                _filtro_identificador(Cotizacion.token_publico, identificador),
            ),
        )
    )
    if cotizacion is None:
        raise no_encontrado("Cotización")
    return cotizacion


@router.get("/{identificador}/publica", response_model=CotizacionPublicaOut)
def publica(identificador: str, db: DB):
    cotizacion = db.scalar(
        select(Cotizacion).where(
            or_(
                _filtro_identificador(Cotizacion.id, identificador),
                _filtro_identificador(Cotizacion.token_publico, identificador),
            )
        )
    )
    if cotizacion is None:
        raise no_encontrado("Cotización")
    return CotizacionPublicaOut(
        id=cotizacion.id,
        cliente_nombre=cotizacion.cliente_nombre,
        paquetes=cotizacion.paquetes_snapshot,
        notas=cotizacion.notas,
        total_estimado=cotizacion.total_estimado,
        moneda=cotizacion.moneda,
        estado=cotizacion.estado,
        link=cotizacion.link,
        created_at=cotizacion.created_at,
    )
