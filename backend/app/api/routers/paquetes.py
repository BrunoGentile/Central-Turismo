"""Gestión privada de paquetes de la empresa del token."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, File, Query, UploadFile
from pydantic import ValidationError
from sqlalchemy import select

from app.api.deps import DB, EmpresaAdmin, empresa_actual
from app.api.helpers import (
    as_uuid,
    assert_empresa_activa,
    paquete_publicable,
    vencido,
)
from app.core.errors import ApiError, campo, no_encontrado
from app.models import (
    Empresa,
    Paquete,
    PaqueteEstado,
    Venta,
    VentaEstado,
)
from app.schemas import (
    CampoFaltante,
    ImportacionError,
    ImportacionOut,
    PaqueteCreate,
    PaqueteOut,
    PaqueteUpdate,
)

router = APIRouter(prefix="/empresa/paquetes", tags=["Paquetes de empresa"])


def paquete_propio(db, usuario, paquete_id: UUID) -> Paquete:
    paquete = db.scalar(
        select(Paquete).where(
            Paquete.id == paquete_id,
            Paquete.tenant_id == usuario.tenant_id,
            Paquete.deleted_at.is_(None),
        )
    )
    if paquete is None:
        raise no_encontrado("Paquete")
    return paquete


@router.get("", response_model=list[PaqueteOut])
def listar_propios(
    usuario: EmpresaAdmin,
    db: DB,
    estado: Optional[PaqueteEstado] = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    empresa = empresa_actual(db, usuario)
    consulta = select(Paquete).where(
        Paquete.tenant_id == usuario.tenant_id,
        Paquete.empresa_id == empresa.id,
        Paquete.deleted_at.is_(None),
    )
    if estado is not None:
        consulta = consulta.where(Paquete.status == estado)
    return db.scalars(
        consulta.order_by(Paquete.created_at.desc()).offset(offset).limit(limit)
    ).all()


@router.post("", response_model=PaqueteOut, status_code=201)
def crear_paquete(body: PaqueteCreate, usuario: EmpresaAdmin, db: DB):
    empresa = empresa_actual(db, usuario)
    datos = body.model_dump(exclude_none=True)
    datos.pop("status", None)
    paquete = Paquete(
        **datos,
        tenant_id=usuario.tenant_id,
        empresa_id=empresa.id,
        status=PaqueteEstado.BORRADOR,
    )
    db.add(paquete)
    db.commit()
    db.refresh(paquete)
    return paquete


@router.post("/importar-csv", response_model=ImportacionOut)
async def importar_csv(
    usuario: EmpresaAdmin,
    db: DB,
    archivo: UploadFile = File(...),
):
    empresa = empresa_actual(db, usuario)
    contenido = (await archivo.read()).decode("utf-8-sig")
    lector = csv.DictReader(io.StringIO(contenido))
    importados = 0
    errores: list[ImportacionError] = []

    for numero, fila in enumerate(lector, start=2):
        limpia = _limpiar_fila(fila)
        try:
            datos = PaqueteCreate.model_validate(limpia).model_dump(exclude_none=True)
        except ValidationError as exc:
            errores.append(
                ImportacionError(
                    fila=numero,
                    campos_faltantes=[
                        campo(str(error["loc"][-1])) for error in exc.errors()
                    ],
                )
            )
            continue
        datos.pop("status", None)
        db.add(
            Paquete(
                **datos,
                tenant_id=usuario.tenant_id,
                empresa_id=empresa.id,
                status=PaqueteEstado.BORRADOR,
            )
        )
        importados += 1

    db.commit()
    return ImportacionOut(importados=importados, errores=errores)


@router.get("/{paquete_id}", response_model=PaqueteOut)
def detalle_paquete(paquete_id: UUID, usuario: EmpresaAdmin, db: DB):
    return paquete_propio(db, usuario, paquete_id)


@router.put("/{paquete_id}", response_model=PaqueteOut)
def editar_paquete(
    paquete_id: UUID, body: PaqueteUpdate, usuario: EmpresaAdmin, db: DB
):
    paquete = paquete_propio(db, usuario, paquete_id)
    for clave, valor in body.model_dump(exclude_unset=True).items():
        setattr(paquete, clave, valor)
    db.commit()
    db.refresh(paquete)
    return paquete


@router.delete("/{paquete_id}", status_code=204)
def borrar_paquete(paquete_id: UUID, usuario: EmpresaAdmin, db: DB):
    paquete = paquete_propio(db, usuario, paquete_id)
    vendido = db.scalar(
        select(Venta.id).where(
            Venta.paquete_id == paquete_id,
            Venta.empresa_id == paquete.empresa_id,
            Venta.estado == VentaEstado.VALIDADA,
        )
    )
    if vendido:
        raise ApiError(
            422,
            "No se puede eliminar un paquete con ventas validadas.",
            [campo("paquete_id", "Paquete sin ventas validadas")],
        )
    paquete.deleted_at = datetime.now(timezone.utc)
    paquete.status = PaqueteEstado.PAUSADO
    db.commit()


@router.post("/{paquete_id}/publicar", response_model=PaqueteOut)
def publicar(paquete_id: UUID, usuario: EmpresaAdmin, db: DB):
    paquete = paquete_propio(db, usuario, paquete_id)
    empresa = db.get(Empresa, paquete.empresa_id)
    assert_empresa_activa(db, paquete.empresa_id)
    faltantes = paquete_publicable(paquete)
    if empresa is not None and empresa.habilitacion_numero and not paquete.habilitacion_numero:
        paquete.habilitacion_numero = empresa.habilitacion_numero
        faltantes = paquete_publicable(paquete)
    if faltantes:
        raise ApiError(422, "Faltan campos obligatorios para publicar.", faltantes)
    if vencido(paquete):
        raise ApiError(
            422,
            "El paquete está vencido y no puede publicarse.",
            [campo("vigencia_hasta", "Vigencia vigente")],
        )
    paquete.status = PaqueteEstado.PUBLICADO
    db.commit()
    db.refresh(paquete)
    return paquete


@router.post("/{paquete_id}/pausar", response_model=PaqueteOut)
def pausar(paquete_id: UUID, usuario: EmpresaAdmin, db: DB):
    paquete = paquete_propio(db, usuario, paquete_id)
    if paquete.status == PaqueteEstado.VENCIDO:
        raise ApiError(
            422,
            "Un paquete vencido no se puede pausar.",
            [campo("estado", "Estado pausable")],
        )
    paquete.status = PaqueteEstado.PAUSADO
    db.commit()
    db.refresh(paquete)
    return paquete


def _limpiar_fila(fila: dict) -> dict:
    limpia = {clave.strip(): (valor or "").strip() or None for clave, valor in fila.items()}
    if limpia.get("images"):
        limpia["images"] = [
            enlace.strip() for enlace in limpia["images"].split("|") if enlace.strip()
        ]
    elif "images" in limpia:
        limpia["images"] = []
    estado = limpia.get("status")
    if estado in ("active", "publicado"):
        limpia["status"] = "publicado"
    elif estado in ("inactive", "pausado"):
        limpia["status"] = "pausado"
    return limpia


def _id_valido(valor: str) -> bool:
    try:
        as_uuid(valor)
        return True
    except (ValueError, TypeError, AttributeError):
        return False
