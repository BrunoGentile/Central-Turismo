"""Búsqueda pública, comparación y leads."""
from __future__ import annotations

from datetime import date
from typing import Optional
from unicodedata import category, normalize
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select

from app.api.deps import DB, tenant_sistema
from app.core.errors import ApiError, campo, no_encontrado
from app.models import (
    Empresa,
    EmpresaEstado,
    Lead,
    Paquete,
    PaqueteEstado,
    TipoPaquete,
)
from app.schemas import (
    ComparacionOut,
    LeadIn,
    LeadOut,
    PaquetePublicoOut,
)

router = APIRouter(tags=["Búsqueda pública"])


def consulta_publica():
    hoy = date.today()
    return select(Paquete).join(Empresa, Paquete.empresa_id == Empresa.id).where(
        Paquete.status == PaqueteEstado.PUBLICADO,
        Paquete.deleted_at.is_(None),
        Empresa.estado == EmpresaEstado.APROBADA,
        Paquete.vigencia_desde <= hoy,
        Paquete.vigencia_hasta >= hoy,
        Paquete.departure_date >= hoy,
    )


def _sin_acentos(valor: str) -> str:
    return "".join(
        caracter
        for caracter in normalize("NFD", valor.lower())
        if category(caracter) != "Mn"
    )


def _texto_sin_acentos(expresion):
    return func.lower(
        func.translate(
            expresion,
            "ÁÉÍÓÚÜÑáéíóúüñ",
            "AEIOUUNaeiouun",
        )
    )


@router.get("/paquetes", response_model=list[PaquetePublicoOut])
def buscar(
    db: DB,
    destino: Optional[str] = None,
    fecha_desde: Optional[date] = None,
    fecha_hasta: Optional[date] = None,
    pasajeros: Optional[int] = Query(None, ge=1),
    presupuesto_max: Optional[float] = Query(None, ge=0),
    tipo_paquete: Optional[TipoPaquete] = None,
    empresa_id: Optional[UUID] = None,
    moneda: Optional[str] = None,
    transporte: Optional[str] = None,
    orden: str = Query(
        "fecha_salida",
        pattern="^(fecha_salida|precio_asc|precio_desc|duracion|actualizacion)$",
    ),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    consulta = consulta_publica()
    if destino:
        buscado = _sin_acentos(destino.strip())
        consulta = consulta.where(
            or_(
                *(
                    _texto_sin_acentos(func.coalesce(campo, "")).like(f"%{buscado}%")
                    for campo in (
                        Paquete.destination,
                        Paquete.name,
                        Paquete.region,
                        Paquete.description,
                    )
                )
            )
        )
    if fecha_desde:
        consulta = consulta.where(Paquete.departure_date >= fecha_desde)
    if fecha_hasta:
        consulta = consulta.where(Paquete.departure_date <= fecha_hasta)
    if pasajeros:
        consulta = consulta.where(
            (Paquete.max_pasajeros.is_(None)) | (Paquete.max_pasajeros >= pasajeros)
        )
    if presupuesto_max is not None:
        consulta = consulta.where(Paquete.price <= presupuesto_max)
    if tipo_paquete:
        consulta = consulta.where(Paquete.tipo_paquete == tipo_paquete)
    if empresa_id:
        consulta = consulta.where(Paquete.empresa_id == empresa_id)
    if moneda:
        consulta = consulta.where(Paquete.currency == moneda.upper())
    if transporte:
        consulta = consulta.where(Paquete.transport.ilike(f"%{transporte.strip()}%"))

    ordenes = {
        "fecha_salida": Paquete.departure_date.asc(),
        "precio_asc": Paquete.price.asc(),
        "precio_desc": Paquete.price.desc(),
        "duracion": Paquete.duration_days.asc(),
        "actualizacion": Paquete.updated_at.desc(),
    }
    return db.scalars(
        consulta.order_by(ordenes[orden]).offset(offset).limit(limit)
    ).all()


@router.get("/paquetes/{paquete_id}", response_model=PaquetePublicoOut)
def detalle_publico(paquete_id: UUID, db: DB):
    paquete = db.scalar(
        consulta_publica().where(Paquete.id == paquete_id)
    )
    if paquete is None:
        raise no_encontrado("Paquete")
    return paquete


@router.get("/comparacion", response_model=ComparacionOut)
def comparar(db: DB, ids: str = Query(...)):
    try:
        solicitados = [UUID(parte.strip()) for parte in ids.split(",") if parte.strip()]
    except ValueError as exc:
        raise ApiError(422, "Ids de paquete inválidos.", [campo("ids")]) from exc
    if not 1 <= len(solicitados) <= 3:
        raise ApiError(
            422,
            "La comparación acepta entre 1 y 3 paquetes.",
            [campo("ids", "Entre 1 y 3 ids")],
        )
    encontrados = {
        paquete.id: paquete
        for paquete in db.scalars(
            consulta_publica().where(Paquete.id.in_(solicitados))
        ).all()
    }
    paquetes = [encontrados[id_] for id_ in solicitados if id_ in encontrados]
    return ComparacionOut(
        paquetes=paquetes,
        solicitados=len(solicitados),
        devueltos=len(paquetes),
        ids_omitidos=[id_ for id_ in solicitados if id_ not in encontrados],
    )


@router.post("/leads", response_model=LeadOut, status_code=201)
def crear_lead(body: LeadIn, db: DB):
    tenant = tenant_sistema(db)
    empresa_id = None
    if body.paquete_id:
        paquete = db.scalar(consulta_publica().where(Paquete.id == body.paquete_id))
        if paquete is not None:
            empresa_id = paquete.empresa_id
    lead = Lead(
        tenant_id=tenant.id,
        nombre=body.nombre,
        email=body.email,
        mensaje=body.mensaje,
        paquete_id=body.paquete_id,
        empresa_id=empresa_id,
    )
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return LeadOut(ok=True, id=lead.id)
