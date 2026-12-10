"""Auth: login, refresh, logout, sesión y roles."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select

from app.api.deps import DB, UsuarioActual
from app.api.helpers import usuario_out
from app.core.config import settings
from app.core.errors import ApiError, campo
from app.core.security import (
    create_access_token,
    hash_token,
    nuevo_refresh_token,
    verify_password,
)
from app.models import RefreshToken, Usuario
from app.schemas import LoginIn, Rol, TokenPar, UsuarioOut

router = APIRouter(prefix="/auth", tags=["Auth"])


def _cookie_dep(request: Request) -> Optional[str]:
    return request.cookies.get("refresh_token")


ROLES = [
    Rol(codigo="super_admin", descripcion="Administrador global"),
    Rol(codigo="empresa_admin", descripcion="Administrador de empresa"),
    Rol(codigo="empresa_usuario", descripcion="Usuario de empresa"),
    Rol(codigo="vendedor", descripcion="Vendedor freelance"),
    Rol(codigo="cliente", descripcion="Usuario final por link"),
]


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key="refresh_token",
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api/auth",
        max_age=settings.refresh_ttl,
    )


@router.post("/login", response_model=TokenPar)
def login(body: LoginIn, response: Response, db: DB):
    usuario = db.scalar(
        select(Usuario).where(func.lower(Usuario.email) == body.email.strip().lower())
    )
    if usuario is None or not usuario.activo or not verify_password(
        usuario.password_hash, body.contrasena
    ):
        raise ApiError(401, "Email o contraseña inválidos.", codigo="credenciales_invalidas")

    access = create_access_token(usuario)
    refresh = nuevo_refresh_token()
    db.add(
        RefreshToken(
            tenant_id=usuario.tenant_id,
            usuario_id=usuario.id,
            token_hash=hash_token(refresh),
            expires_at=datetime.now(timezone.utc)
            + timedelta(seconds=settings.refresh_ttl),
        )
    )
    db.commit()
    _set_refresh_cookie(response, refresh)
    return TokenPar(
        access_token=access,
        token=access,
        expires_in=settings.access_ttl,
        refresh_expires_in=settings.refresh_ttl,
        usuario=usuario_out(usuario),
    )


@router.post("/refresh", response_model=TokenPar)
def refresh(
    response: Response,
    db: DB,
    refresh_token: Optional[str] = Depends(_cookie_dep),
):
    if not refresh_token:
        raise ApiError(401, "No hay refresh token.", codigo="no_autenticado")
    token_hash = hash_token(refresh_token)
    fila = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == token_hash,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > datetime.now(timezone.utc),
        )
    )
    if fila is None:
        raise ApiError(401, "Refresh token inválido o expirado.", codigo="no_autenticado")
    usuario = db.get(Usuario, fila.usuario_id)
    if usuario is None or not usuario.activo:
        raise ApiError(401, "Refresh token inválido o expirado.", codigo="no_autenticado")

    fila.revoked_at = datetime.now(timezone.utc)
    nuevo = nuevo_refresh_token()
    db.add(
        RefreshToken(
            tenant_id=usuario.tenant_id,
            usuario_id=usuario.id,
            token_hash=hash_token(nuevo),
            expires_at=datetime.now(timezone.utc)
            + timedelta(seconds=settings.refresh_ttl),
        )
    )
    db.commit()
    _set_refresh_cookie(response, nuevo)
    access = create_access_token(usuario)
    return TokenPar(
        access_token=access,
        token=access,
        expires_in=settings.access_ttl,
        refresh_expires_in=settings.refresh_ttl,
        usuario=usuario_out(usuario),
    )


@router.post("/logout", status_code=204)
def logout(
    response: Response,
    usuario: UsuarioActual,
    db: DB,
    refresh_token: Optional[str] = Depends(_cookie_dep),
):
    ahora = datetime.now(timezone.utc)
    if refresh_token:
        fila = db.scalar(
            select(RefreshToken).where(
                RefreshToken.token_hash == hash_token(refresh_token),
                RefreshToken.usuario_id == usuario.id,
                RefreshToken.revoked_at.is_(None),
            )
        )
        if fila:
            fila.revoked_at = ahora
    else:
        for fila in db.scalars(
            select(RefreshToken).where(
                RefreshToken.usuario_id == usuario.id,
                RefreshToken.revoked_at.is_(None),
            )
        ):
            fila.revoked_at = ahora
    db.commit()
    response.delete_cookie("refresh_token", path="/api/auth")


@router.get("/me", response_model=UsuarioOut)
def me(usuario: UsuarioActual):
    return usuario_out(usuario)


@router.get("/roles", response_model=list[Rol])
def roles():
    return ROLES
