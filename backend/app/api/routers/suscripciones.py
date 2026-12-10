"""Estado y ajuste manual de suscripciones (sin cobros reales)."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import DB, SuperAdmin, VendedorActual, vendedor_actual
from app.core.errors import no_encontrado
from app.models import (
    Suscripcion,
    SuscripcionEstado,
    SuscripcionPlan,
    Vendedor,
)
from app.schemas import SuscripcionOut, SuscripcionUpdate

router = APIRouter(tags=["Suscripciones"])


def _asegurar(db, vendedor_id: UUID, tenant_id: UUID) -> Suscripcion:
    suscripcion = db.scalar(
        select(Suscripcion).where(Suscripcion.vendedor_id == vendedor_id)
    )
    if suscripcion is None:
        suscripcion = Suscripcion(
            tenant_id=tenant_id,
            vendedor_id=vendedor_id,
            plan=SuscripcionPlan.FREE,
            estado=SuscripcionEstado.ACTIVA,
        )
        db.add(suscripcion)
        db.commit()
        db.refresh(suscripcion)
    return suscripcion


@router.get("/vendedores/me/suscripcion", response_model=SuscripcionOut)
def mi_suscripcion(usuario: VendedorActual, db: DB):
    vendedor = vendedor_actual(db, usuario)
    return _asegurar(db, vendedor.id, usuario.tenant_id)


@router.patch("/admin/suscripciones/{vendedor_id}", response_model=SuscripcionOut)
def update_suscripcion(
    vendedor_id: UUID, body: SuscripcionUpdate, usuario: SuperAdmin, db: DB
):
    vendedor = db.get(Vendedor, vendedor_id)
    if vendedor is None:
        raise no_encontrado("Vendedor")
    suscripcion = _asegurar(db, vendedor.id, vendedor.tenant_id)
    for clave, valor in body.model_dump(exclude_unset=True).items():
        setattr(suscripcion, clave, valor)
    db.commit()
    db.refresh(suscripcion)
    return suscripcion
