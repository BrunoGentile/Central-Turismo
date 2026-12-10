"""Ventas: registro del vendedor, validación de la empresa y comisiones."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import (
    DB,
    EmpresaAdmin,
    UsuarioActual,
    VendedorActual,
    empresa_actual,
    vendedor_actual,
)
from app.api.helpers import (
    assert_empresa_activa,
    campo,
    estado_publico,
    paquete_publicable,
    proximo_mes,
    vencido,
)
from app.api.routers.busqueda import consulta_publica
from app.api.routers.paquetes import paquete_propio
from app.core.errors import ApiError, no_encontrado
from app.models import (
    Cliente,
    Comision,
    ComisionEstado,
    Cotizacion,
    Empresa,
    Paquete,
    Venta,
    VentaEstado,
    Vendedor,
)
from app.schemas import (
    ComisionOut,
    VentaCreate,
    VentaLegacyRequest,
    VentaOut,
    VentaValidacion,
    VentaValidadaResponse,
)

router = APIRouter(tags=["Ventas"])
legacy_router = APIRouter(prefix="/empresa/paquetes", tags=["Ventas"])


@router.post("/ventas", response_model=VentaOut, status_code=201)
def registrar(body: VentaCreate, usuario: VendedorActual, db: DB):
    vendedor = vendedor_actual(db, usuario)
    paquete = db.scalar(
        consulta_publica().where(Paquete.id == body.paquete_id)
    )
    if paquete is None:
        raise ApiError(
            422,
            "El paquete debe estar publicado y vigente.",
            [campo("paquete_id", "Paquete publicado y vigente")],
        )
    cliente = db.scalar(
        select(Cliente).where(
            Cliente.id == body.cliente_id,
            Cliente.vendedor_id == vendedor.id,
            Cliente.tenant_id == usuario.tenant_id,
            Cliente.activo.is_(True),
        )
    )
    if cliente is None:
        raise no_encontrado("Cliente")
    if body.cotizacion_id:
        cotizacion = db.scalar(
            select(Cotizacion).where(
                Cotizacion.id == body.cotizacion_id,
                Cotizacion.vendedor_id == vendedor.id,
                Cotizacion.tenant_id == usuario.tenant_id,
            )
        )
        if cotizacion is None:
            raise no_encontrado("Cotización")

    venta = Venta(
        tenant_id=usuario.tenant_id,
        empresa_tenant_id=paquete.tenant_id,
        vendedor_id=vendedor.id,
        empresa_id=paquete.empresa_id,
        paquete_id=paquete.id,
        cliente_id=cliente.id,
        cotizacion_id=body.cotizacion_id,
        cliente_nombre_snapshot=cliente.nombre,
        monto=body.monto,
        moneda=body.moneda.upper(),
        estado=VentaEstado.PENDIENTE_VALIDACION,
        notas=body.notas,
    )
    db.add(venta)
    db.commit()
    db.refresh(venta)
    return venta


@router.get("/vendedores/me/ventas", response_model=list[VentaOut])
def ventas_vendedor(usuario: VendedorActual, db: DB):
    return db.scalars(
        select(Venta)
        .where(Venta.tenant_id == usuario.tenant_id, Venta.vendedor_id == usuario.vendedor_id)
        .order_by(Venta.created_at.desc())
    ).all()


@router.get("/empresas/me/ventas", response_model=list[VentaOut])
def ventas_empresa(usuario: UsuarioActual, db: DB):
    empresa = empresa_actual(db, usuario)
    return db.scalars(
        select(Venta)
        .where(
            Venta.empresa_tenant_id == usuario.tenant_id,
            Venta.empresa_id == empresa.id,
        )
        .order_by(Venta.created_at.desc())
    ).all()


@router.post("/empresas/me/ventas/{venta_id}/validar", response_model=VentaValidadaResponse)
def validar(
    venta_id: UUID,
    usuario: EmpresaAdmin,
    db: DB,
    body: Optional[VentaValidacion] = None,
):
    empresa = empresa_actual(db, usuario)
    venta = _venta_empresa(db, usuario, empresa.id, venta_id)
    if venta.estado == VentaEstado.VALIDADA:
        return VentaValidadaResponse(
            venta=venta, comision=_comision_existente(db, venta.id)
        )
    if venta.estado != VentaEstado.PENDIENTE_VALIDACION:
        raise ApiError(422, "La venta no está pendiente de validación.", [campo("estado")])
    paquete = db.get(Paquete, venta.paquete_id)
    if paquete is None or not estado_publico(paquete):
        raise ApiError(
            422,
            "El paquete no está vigente en este momento.",
            [campo("paquete_id", "Paquete vigente")],
        )
    if body and body.notas:
        venta.notas = body.notas
    comision = _generar_comision(db, venta, paquete, body)
    venta.estado = VentaEstado.VALIDADA
    venta.validada_at = datetime.now(timezone.utc)
    venta.validada_por = usuario.id
    db.commit()
    db.refresh(venta)
    db.refresh(comision)
    return VentaValidadaResponse(venta=venta, comision=comision)


@router.post("/empresas/me/ventas/{venta_id}/rechazar", response_model=VentaOut)
def rechazar(
    venta_id: UUID,
    usuario: EmpresaAdmin,
    db: DB,
    body: Optional[VentaValidacion] = None,
):
    empresa = empresa_actual(db, usuario)
    venta = _venta_empresa(db, usuario, empresa.id, venta_id)
    if venta.estado != VentaEstado.PENDIENTE_VALIDACION:
        raise ApiError(422, "La venta no está pendiente de validación.", [campo("estado")])
    if body and body.notas:
        venta.notas = body.notas
    venta.estado = VentaEstado.RECHAZADA
    db.commit()
    db.refresh(venta)
    return venta


@legacy_router.post("/{paquete_id}/validar-venta", response_model=VentaValidadaResponse, status_code=201)
def validar_venta_legacy(
    paquete_id: UUID,
    body: VentaLegacyRequest,
    usuario: EmpresaAdmin,
    db: DB,
):
    """Atajo usado por el panel actual: crea y valida en un solo paso."""
    paquete = paquete_propio(db, usuario, paquete_id)
    empresa = db.get(Empresa, paquete.empresa_id)
    assert_empresa_activa(db, paquete.empresa_id)
    faltantes = paquete_publicable(paquete)
    if faltantes:
        raise ApiError(422, "Faltan campos obligatorios para vender.", faltantes)
    if not estado_publico(paquete) or vencido(paquete):
        raise ApiError(
            422,
            "El paquete no está vigente en este momento.",
            [campo("paquete_id", "Paquete vigente")],
        )

    vendedor = _vendedor_shim(db, usuario, empresa, paquete)
    cliente = db.scalar(
        select(Cliente).where(
            Cliente.tenant_id == usuario.tenant_id,
            Cliente.vendedor_id == vendedor.id,
            Cliente.nombre == body.cliente_nombre,
        )
    )
    if cliente is None:
        cliente = Cliente(
            tenant_id=usuario.tenant_id,
            vendedor_id=vendedor.id,
            nombre=body.cliente_nombre,
            email=body.cliente_email,
            activo=True,
        )
        db.add(cliente)
        db.flush()

    venta = Venta(
        tenant_id=usuario.tenant_id,
        empresa_tenant_id=paquete.tenant_id,
        vendedor_id=vendedor.id,
        empresa_id=paquete.empresa_id,
        paquete_id=paquete.id,
        cliente_id=cliente.id,
        cliente_nombre_snapshot=cliente.nombre,
        monto=body.monto,
        moneda=body.moneda.upper(),
        estado=VentaEstado.PENDIENTE_VALIDACION,
    )
    db.add(venta)
    db.flush()
    comision = _generar_comision(db, venta, paquete, None)
    venta.estado = VentaEstado.VALIDADA
    venta.validada_at = datetime.now(timezone.utc)
    venta.validada_por = usuario.id
    db.commit()
    db.refresh(venta)
    db.refresh(comision)
    return VentaValidadaResponse(venta=venta, comision=comision)


def _venta_empresa(db, usuario, empresa_id: UUID, venta_id: UUID) -> Venta:
    venta = db.scalar(
        select(Venta).where(
            Venta.id == venta_id,
            Venta.empresa_tenant_id == usuario.tenant_id,
            Venta.empresa_id == empresa_id,
        )
    )
    if venta is None:
        raise no_encontrado("Venta")
    return venta


def _comision_existente(db, venta_id: UUID) -> Comision:
    comision = db.scalar(select(Comision).where(Comision.venta_id == venta_id))
    if comision is None:
        raise no_encontrado("Comisión")
    return comision


def _generar_comision(db, venta: Venta, paquete: Paquete, body: Optional[VentaValidacion]) -> Comision:
    existente = db.scalar(select(Comision).where(Comision.venta_id == venta.id))
    if existente:
        return existente
    if body and body.acepta_comision_porcentaje is not None:
        porcentaje = body.acepta_comision_porcentaje
    else:
        porcentaje = paquete.comision_porcentaje or 10
    monto = float(venta.monto) * float(porcentaje) / 100
    comision = Comision(
        tenant_id=venta.tenant_id,
        vendedor_id=venta.vendedor_id,
        empresa_id=venta.empresa_id,
        venta_id=venta.id,
        paquete_id=paquete.id,
        monto_venta=venta.monto,
        moneda=venta.moneda,
        porcentaje=porcentaje,
        monto_comision=monto,
        mes=proximo_mes(),
        estado=ComisionEstado.GENERADA,
        generada_at=datetime.now(timezone.utc),
    )
    db.add(comision)
    db.flush()
    return comision


def _vendedor_shim(db, usuario, empresa: Empresa, paquete: Paquete) -> Vendedor:
    vendedor = db.scalar(
        select(Vendedor).where(
            Vendedor.tenant_id == usuario.tenant_id, Vendedor.usuario_id == usuario.id
        )
    )
    if vendedor is None:
        vendedor = Vendedor(
            tenant_id=usuario.tenant_id,
            usuario_id=usuario.id,
            nombre=empresa.nombre,
            activo=True,
            comision_default_porcentaje=paquete.comision_porcentaje or 10,
        )
        db.add(vendedor)
        db.flush()
    return vendedor
