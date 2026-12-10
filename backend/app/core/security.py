"""Hashing de contraseñas, JWT y hashes de refresh token.

Se usa PBKDF2-HMAC-SHA256 de la stdlib para no incorporar Dependencias nativas
adicionales. Los valores secretos nunca se loguean.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from typing import Any

import jwt

from app.core.config import settings

ITERACIONES = 310_000


def hash_password(contrasena: str) -> str:
    salt = secrets.token_bytes(16)
    derivada = hashlib.pbkdf2_hmac(
        "sha256", contrasena.encode("utf-8"), salt, ITERACIONES
    )
    return f"pbkdf2_sha256${ITERACIONES}${salt.hex()}${derivada.hex()}"


def verify_password(almacenado: str, contrasena: str) -> bool:
    try:
        algoritmo, iteraciones, salt_hex, hash_hex = almacenado.split("$", 3)
        if algoritmo != "pbkdf2_sha256":
            return False
        derivada = hashlib.pbkdf2_hmac(
            "sha256", contrasena.encode("utf-8"), bytes.fromhex(salt_hex), int(iteraciones)
        )
        return hmac.compare_digest(derivada.hex(), hash_hex)
    except (ValueError, TypeError):
        return False


def _claims_base(usuario: Any) -> dict[str, Any]:
    ahora = int(time.time())
    return {
        "sub": str(usuario.id),
        "tenant_id": str(usuario.tenant_id),
        "rol": usuario.rol.value if hasattr(usuario.rol, "value") else str(usuario.rol),
        "subrol": usuario.subrol,
        "empresa_id": str(usuario.empresa_id) if usuario.empresa_id else None,
        "vendedor_id": str(usuario.vendedor_id) if usuario.vendedor_id else None,
        "iat": ahora,
    }


def create_access_token(usuario: Any) -> str:
    claims = _claims_base(usuario)
    claims["exp"] = int(time.time()) + settings.access_ttl
    claims["jti"] = secrets.token_hex(16)
    return jwt.encode(claims, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])


def nuevo_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
