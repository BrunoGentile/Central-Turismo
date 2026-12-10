"""Stub de cobros: ningún proveedor real, ningún dato de tarjeta."""
from __future__ import annotations

from fastapi import APIRouter, status

from app.api.deps import DB, SuperAdmin
from app.models import PagoStub
from app.schemas import PagoStubIn, PagoStubOut

router = APIRouter(prefix="/pagos", tags=["Pagos"])


@router.post("/stub", response_model=PagoStubOut, status_code=status.HTTP_201_CREATED)
def pago_stub(body: PagoStubIn, usuario: SuperAdmin, db: DB):
    pago = PagoStub(
        tenant_id=usuario.tenant_id,
        actor_usuario_id=usuario.id,
        concepto=body.concepto,
        monto=body.monto,
        moneda=body.moneda.upper(),
        proveedor="stub",
        estado="simulado",
    )
    db.add(pago)
    db.commit()
    db.refresh(pago)
    return PagoStubOut(
        id=pago.id,
        proveedor=pago.proveedor,
        estado=pago.estado,
        mensaje="Operación simulada; no se realizó ningún cobro.",
        created_at=pago.created_at,
    )
