"""CRUD de clientes del vendedor del token."""
from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import DB, VendedorActual, vendedor_actual
from app.core.errors import ApiError, campo, no_encontrado
from app.models import Cliente
from app.schemas import ClienteCreate, ClienteOut, ClienteUpdate

router = APIRouter(prefix="/vendedores/me/clientes", tags=["Clientes del vendedor"])


def cliente_propio(db, usuario, cliente_id: UUID) -> Cliente:
    cliente = db.scalar(
        select(Cliente).where(
            Cliente.id == cliente_id,
            Cliente.tenant_id == usuario.tenant_id,
            Cliente.vendedor_id == usuario.vendedor_id,
            Cliente.activo.is_(True),
        )
    )
    if cliente is None:
        raise no_encontrado("Cliente")
    return cliente


@router.get("", response_model=list[ClienteOut])
def listar(
    usuario: VendedorActual,
    db: DB,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    return db.scalars(
        select(Cliente)
        .where(
            Cliente.tenant_id == usuario.tenant_id,
            Cliente.vendedor_id == usuario.vendedor_id,
            Cliente.activo.is_(True),
        )
        .order_by(Cliente.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()


@router.post("", response_model=ClienteOut, status_code=201)
def crear(body: ClienteCreate, usuario: VendedorActual, db: DB):
    vendedor = vendedor_actual(db, usuario)
    cliente = Cliente(
        tenant_id=usuario.tenant_id,
        vendedor_id=vendedor.id,
        nombre=body.nombre,
        email=body.email,
        telefono=body.telefono,
        notas=body.notas,
        activo=True,
    )
    db.add(cliente)
    db.commit()
    db.refresh(cliente)
    return cliente


@router.get("/{cliente_id}", response_model=ClienteOut)
def detalle(cliente_id: UUID, usuario: VendedorActual, db: DB):
    return cliente_propio(db, usuario, cliente_id)


@router.patch("/{cliente_id}", response_model=ClienteOut)
def editar(cliente_id: UUID, body: ClienteUpdate, usuario: VendedorActual, db: DB):
    cliente = cliente_propio(db, usuario, cliente_id)
    for clave, valor in body.model_dump(exclude_unset=True).items():
        setattr(cliente, clave, valor)
    db.commit()
    db.refresh(cliente)
    return cliente


@router.delete("/{cliente_id}", status_code=204)
def borrar(cliente_id: UUID, usuario: VendedorActual, db: DB):
    cliente = cliente_propio(db, usuario, cliente_id)
    cliente.activo = False
    db.commit()
