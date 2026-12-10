"""Dependencias de autenticación, autorización y aislamiento."""
from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Optional
from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.errors import ApiError, no_encontrado, sin_permiso
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import Empresa, Tenant, TenantEstado, TenantTipo, Usuario, Vendedor

bearer = HTTPBearer(auto_error=False, description="JWT de acceso")


def get_current_user(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> Usuario:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise ApiError(401, "Se requiere un token Bearer.", codigo="no_autenticado")
    try:
        claims = decode_access_token(credentials.credentials)
        usuario_id = UUID(str(claims["sub"]))
    except Exception as exc:
        raise ApiError(401, "Token inválido o expirado.", codigo="no_autenticado") from exc

    usuario = db.get(Usuario, usuario_id)
    if usuario is None or not usuario.activo:
        raise ApiError(401, "Token inválido o expirado.", codigo="no_autenticado")

    # El actor de auditoría se fija por transacción; Nunca es un valor del cliente.
    db.execute(
        text("SELECT set_config('app.usuario_id', :uid, true)"),
        {"uid": str(usuario.id)},
    )
    db.execute(
        text("SELECT set_config('app.tenant_id', :tid, true)"),
        {"tid": str(usuario.tenant_id)},
    )
    return usuario


def require_roles(*roles: str) -> Callable:
    def dependency(usuario: Annotated[Usuario, Depends(get_current_user)]) -> Usuario:
        rol = usuario.rol.value if hasattr(usuario.rol, "value") else str(usuario.rol)
        if rol not in roles:
            raise sin_permiso()
        return usuario

    return dependency


def require_empresa_admin(
    usuario: Annotated[Usuario, Depends(get_current_user)],
) -> Usuario:
    rol = usuario.rol.value if hasattr(usuario.rol, "value") else str(usuario.rol)
    if rol == "super_admin":
        return usuario
    if rol != "empresa" or usuario.subrol != "admin":
        raise sin_permiso()
    return usuario


def require_vendedor(
    usuario: Annotated[Usuario, Depends(get_current_user)],
) -> Usuario:
    rol = usuario.rol.value if hasattr(usuario.rol, "value") else str(usuario.rol)
    if rol != "vendedor":
        raise sin_permiso()
    return usuario


def empresa_actual(db: Session, usuario: Usuario) -> Empresa:
    if usuario.empresa_id is None:
        raise sin_permiso()
    empresa = db.scalar(
        select(Empresa).where(
            Empresa.id == usuario.empresa_id,
            Empresa.tenant_id == usuario.tenant_id,
            Empresa.deleted_at.is_(None) if hasattr(Empresa, "deleted_at") else True,
        )
    )
    if empresa is None:
        raise no_encontrado("Empresa")
    return empresa


def vendedor_actual(db: Session, usuario: Usuario) -> Vendedor:
    if usuario.vendedor_id is None:
        raise sin_permiso()
    vendedor = db.scalar(
        select(Vendedor).where(
            Vendedor.id == usuario.vendedor_id,
            Vendedor.tenant_id == usuario.tenant_id,
            Vendedor.activo.is_(True),
        )
    )
    if vendedor is None:
        raise no_encontrado("Vendedor")
    return vendedor


def tenant_sistema(db: Session) -> Tenant:
    tenant = db.scalar(select(Tenant).where(Tenant.tipo == TenantTipo.SISTEMA))
    if tenant is None:
        tenant = Tenant(
            nombre="Sistema",
            slug=f"sistema-{UUID(int=0).hex[:8]}",
            tipo=TenantTipo.SISTEMA,
            estado=TenantEstado.ACTIVO,
        )
        db.add(tenant)
        db.flush()
    return tenant


UsuarioActual = Annotated[Usuario, Depends(get_current_user)]
EmpresaAdmin = Annotated[Usuario, Depends(require_empresa_admin)]
VendedorActual = Annotated[Usuario, Depends(require_vendedor)]
SuperAdmin = Annotated[Usuario, Depends(require_roles("super_admin"))]
DB = Annotated[Session, Depends(get_db)]
