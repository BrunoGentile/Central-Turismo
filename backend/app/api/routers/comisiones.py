"""Consultas de comisiones generadas por ventas validadas."""
from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import DB, SuperAdmin, VendedorActual
from app.models import Comision
from app.schemas import ComisionOut

router = APIRouter(tags=["Comisiones"])


@router.get("/vendedores/me/comisiones", response_model=list[ComisionOut])
def mis_comisiones(
    usuario: VendedorActual,
    db: DB,
    mes: Optional[str] = Query(None, pattern="^[0-9]{4}-[0-9]{2}$"),
):
    consulta = select(Comision).where(
        Comision.tenant_id == usuario.tenant_id,
        Comision.vendedor_id == usuario.vendedor_id,
    )
    if mes:
        consulta = consulta.where(Comision.mes == mes)
    return db.scalars(consulta.order_by(Comision.generada_at.desc())).all()


@router.get("/admin/comisiones", response_model=list[ComisionOut])
def comisiones_admin(
    usuario: SuperAdmin,
    db: DB,
    mes: Optional[str] = Query(None, pattern="^[0-9]{4}-[0-9]{2}$"),
    vendedor_id: Optional[UUID] = None,
):
    consulta = select(Comision)
    if mes:
        consulta = consulta.where(Comision.mes == mes)
    if vendedor_id:
        consulta = consulta.where(Comision.vendedor_id == vendedor_id)
    return db.scalars(consulta.order_by(Comision.generada_at.desc())).all()
