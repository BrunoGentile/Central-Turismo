"""Empresas: alta pendiente, aprobación y administración propia."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, Query
from sqlalchemy import func, select, update

from app.api.deps import DB, EmpresaAdmin, SuperAdmin, UsuarioActual, empresa_actual
from app.api.helpers import usuario_out
from app.core.errors import ApiError, campo, no_encontrado
from app.core.security import hash_password
from app.models import (
    Empresa,
    EmpresaEstado,
    Tenant,
    TenantEstado,
    TenantTipo,
    Usuario,
    UsuarioRol,
)
from app.schemas import (
    EmpresaCreate,
    EmpresaOut,
    EmpresaPublicaOut,
    EmpresaUpdate,
    EmpresaUsuarioCreate,
    EmpresaUsuarioOut,
    EmpresaUsuarioUpdate,
)

router = APIRouter(prefix="/empresas", tags=["Empresas"])
admin_router = APIRouter(prefix="/admin/empresas", tags=["Empresas"])


@router.post("", response_model=EmpresaOut, status_code=201)
def crear_empresa(body: EmpresaCreate, db: DB):
    existe = db.scalar(select(Empresa).where(Empresa.cuit == body.cuit.strip()))
    if existe:
        raise ApiError(422, "El CUIT ya está registrado.", [campo("cuit", "CUIT")])
    tenant = Tenant(
        nombre=body.nombre,
        slug=f"{body.cuit.replace('/', '-')}-{uuid4().hex[:8]}",
        tipo=TenantTipo.EMPRESA,
        estado=TenantEstado.ACTIVO,
    )
    db.add(tenant)
    db.flush()
    empresa = Empresa(
        tenant_id=tenant.id,
        nombre=body.nombre,
        cuit=body.cuit.strip(),
        email_contacto=body.email_contacto,
        website=body.website,
        logo=body.logo,
        descripcion=body.descripcion,
        habilitacion_numero=body.habilitacion_numero,
        estado=EmpresaEstado.PENDIENTE,
    )
    db.add(empresa)
    db.commit()
    db.refresh(empresa)
    return empresa


@router.get("", response_model=list[EmpresaPublicaOut])
def listar_empresas(
    db: DB,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    return db.scalars(
        select(Empresa)
        .where(Empresa.estado == EmpresaEstado.APROBADA)
        .order_by(Empresa.nombre)
        .offset(offset)
        .limit(limit)
    ).all()


@router.get("/me", response_model=EmpresaOut)
def mi_empresa(usuario: UsuarioActual, db: DB):
    return empresa_actual(db, usuario)


@router.patch("/me", response_model=EmpresaOut)
def editar_mi_empresa(body: EmpresaUpdate, usuario: EmpresaAdmin, db: DB):
    empresa = empresa_actual(db, usuario)
    for clave, valor in body.model_dump(exclude_unset=True).items():
        setattr(empresa, clave, valor)
    db.commit()
    db.refresh(empresa)
    return empresa


@router.get("/me/usuarios", response_model=list[EmpresaUsuarioOut])
def listar_usuarios(usuario: UsuarioActual, db: DB):
    empresa = empresa_actual(db, usuario)
    usuarios = db.scalars(
        select(Usuario).where(
            Usuario.tenant_id == usuario.tenant_id,
            Usuario.empresa_id == empresa.id,
            Usuario.activo.is_(True),
        )
    ).all()
    return [_usuario_empresa_out(u) for u in usuarios]


@router.post("/me/usuarios", response_model=EmpresaUsuarioOut, status_code=201)
def crear_usuario(
    body: EmpresaUsuarioCreate, usuario: EmpresaAdmin, db: DB
):
    empresa = empresa_actual(db, usuario)
    email = body.email.strip().lower()
    existe = db.scalar(select(Usuario).where(func.lower(Usuario.email) == email))
    if existe:
        raise ApiError(422, "El email ya está registrado.", [campo("email", "Email")])
    nuevo = Usuario(
        tenant_id=usuario.tenant_id,
        empresa_id=empresa.id,
        email=email,
        nombre=body.nombre,
        password_hash=hash_password(body.contrasena),
        rol=UsuarioRol.EMPRESA,
        subrol="admin" if body.rol == "empresa_admin" else "usuario",
        activo=True,
    )
    db.add(nuevo)
    db.commit()
    db.refresh(nuevo)
    return _usuario_empresa_out(nuevo)


@router.patch("/me/usuarios/{usuario_id}", response_model=EmpresaUsuarioOut)
def editar_usuario(
    usuario_id: UUID, body: EmpresaUsuarioUpdate, usuario: EmpresaAdmin, db: DB
):
    empresa = empresa_actual(db, usuario)
    objetivo = db.scalar(
        select(Usuario).where(
            Usuario.id == usuario_id,
            Usuario.tenant_id == usuario.tenant_id,
            Usuario.empresa_id == empresa.id,
        )
    )
    if objetivo is None:
        raise no_encontrado("Usuario")
    datos = body.model_dump(exclude_unset=True)
    if "contrasena" in datos:
        objetivo.password_hash = hash_password(datos.pop("contrasena"))
    if "rol" in datos:
        objetivo.subrol = "admin" if datos.pop("rol") == "empresa_admin" else "usuario"
    for clave, valor in datos.items():
        setattr(objetivo, clave, valor)
    db.commit()
    db.refresh(objetivo)
    return _usuario_empresa_out(objetivo)


@router.delete("/me/usuarios/{usuario_id}", status_code=204)
def bajar_usuario(usuario_id: UUID, usuario: EmpresaAdmin, db: DB):
    empresa = empresa_actual(db, usuario)
    objetivo = db.scalar(
        select(Usuario).where(
            Usuario.id == usuario_id,
            Usuario.tenant_id == usuario.tenant_id,
            Usuario.empresa_id == empresa.id,
        )
    )
    if objetivo is None:
        raise no_encontrado("Usuario")
    objetivo.activo = False
    db.commit()


@router.get("/{empresa_id}", response_model=EmpresaPublicaOut)
def detalle_empresa(empresa_id: UUID, db: DB):
    empresa = db.scalar(
        select(Empresa).where(
            Empresa.id == empresa_id, Empresa.estado == EmpresaEstado.APROBADA
        )
    )
    if empresa is None:
        raise no_encontrado("Empresa")
    return empresa


@admin_router.get("/pendientes", response_model=list[EmpresaOut])
def pendientes(usuario: SuperAdmin, db: DB):
    return db.scalars(
        select(Empresa).where(Empresa.estado == EmpresaEstado.PENDIENTE)
    ).all()


@admin_router.post("/{empresa_id}/aprobar", response_model=EmpresaOut)
def aprobar(empresa_id: UUID, usuario: SuperAdmin, db: DB):
    empresa = db.get(Empresa, empresa_id)
    if empresa is None:
        raise no_encontrado("Empresa")
    empresa.estado = EmpresaEstado.APROBADA
    empresa.aprobada_at = datetime.now(timezone.utc)
    empresa.aprobada_por = usuario.id
    db.commit()
    db.refresh(empresa)
    return empresa


@admin_router.post("/{empresa_id}/rechazar", response_model=EmpresaOut)
def rechazar(empresa_id: UUID, usuario: SuperAdmin, db: DB):
    empresa = db.get(Empresa, empresa_id)
    if empresa is None:
        raise no_encontrado("Empresa")
    empresa.estado = EmpresaEstado.RECHAZADA
    db.commit()
    db.refresh(empresa)
    return empresa


def _usuario_empresa_out(usuario: Usuario) -> EmpresaUsuarioOut:
    return EmpresaUsuarioOut(
        id=usuario.id,
        tenant_id=usuario.tenant_id,
        empresa_id=usuario.empresa_id,
        nombre=usuario.nombre,
        email=usuario.email,
        rol="empresa_admin" if usuario.subrol == "admin" else "empresa_usuario",
        activo=usuario.activo,
        created_at=usuario.created_at,
    )
