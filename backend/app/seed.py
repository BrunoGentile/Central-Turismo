"""Seed reproducible del marketplace con ofertas publicadas por las agencias.

Uso:
    python -m app.seed

Lee ``seeds/empresas.csv`` y ``seeds/paquetes.csv``. Es idempotente: los
tenants/empresas/usuarios se buscan por su clave natural y los paquetes por
``empresa_id + source_url``.

Las contraseñas se toman del entorno y nunca se imprimen:
    SEED_ADMIN_PASSWORD   (obligatoria)
    SEED_SELLER_PASSWORD  (opcional; por defecto usa la de admin)
    SEED_SUPER_EMAIL      (opcional)
"""
from __future__ import annotations

import csv
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import func, select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (
    Empresa,
    EmpresaEstado,
    Paquete,
    PaqueteEstado,
    Suscripcion,
    SuscripcionEstado,
    SuscripcionPlan,
    Tenant,
    TenantEstado,
    TenantTipo,
    Usuario,
    UsuarioRol,
    Vendedor,
)

SEEDS_DIR = Path(__file__).resolve().parent.parent / "seeds"
EXTRACCION = datetime(2026, 12, 10, tzinfo=timezone.utc)


def _fecha(valor: str) -> date:
    return date.fromisoformat(valor)


def _entero(valor: str) -> Optional[int]:
    return int(valor) if valor else None


def _decimal(valor: str) -> Optional[float]:
    return float(valor) if valor else None


def _bool(valor: str) -> bool:
    return valor.strip().lower() in {"1", "true", "si", "sí", "yes"}


def _leer_csv(nombre: str) -> list[dict[str, str]]:
    with (SEEDS_DIR / nombre).open(encoding="utf-8-sig", newline="") as archivo:
        return [fila for fila in csv.DictReader(archivo) if any((v or "").strip() for v in fila.values())]


def _password(nombre: str) -> str:
    valor = os.getenv(nombre)
    if not valor or len(valor) < 8:
        raise RuntimeError(f"{nombre} es obligatoria y debe tener al menos 8 caracteres.")
    return valor


def _tenant(db, slug: str, nombre: str, tipo: TenantTipo) -> Tenant:
    tenant = db.scalar(select(Tenant).where(Tenant.slug == slug))
    if tenant is None:
        tenant = Tenant(nombre=nombre, slug=slug, tipo=tipo, estado=TenantEstado.ACTIVO)
        db.add(tenant)
        db.flush()
    return tenant


def _empresa(db, tenant: Tenant, fila: dict[str, str]) -> Empresa:
    empresa = db.scalar(select(Empresa).where(Empresa.tenant_id == tenant.id))
    if empresa is None:
        empresa = Empresa(
            tenant_id=tenant.id,
            nombre=fila["nombre"],
            cuit=fila["cuit"],
            email_contacto=fila["email_contacto"] or None,
            website=fila["website"] or None,
            logo=fila["logo"] or None,
            descripcion=fila["descripcion"] or None,
            habilitacion_numero=fila["habilitacion_numero"] or None,
            estado=EmpresaEstado.APROBADA,
            aprobada_at=EXTRACCION,
        )
        db.add(empresa)
        db.flush()
    else:
        empresa.nombre = fila["nombre"]
        empresa.email_contacto = fila["email_contacto"] or None
        empresa.website = fila["website"] or None
        empresa.logo = fila["logo"] or None
        empresa.descripcion = fila["descripcion"] or None
        empresa.habilitacion_numero = fila["habilitacion_numero"] or None
        empresa.estado = EmpresaEstado.APROBADA
        if empresa.aprobada_at is None:
            empresa.aprobada_at = EXTRACCION
    return empresa


def _usuario(
    db,
    *,
    tenant: Tenant,
    email: str,
    nombre: str,
    rol: UsuarioRol,
    contrasena: str,
    subrol: Optional[str] = None,
    empresa_id=None,
) -> Usuario:
    email = email.strip().lower()
    usuario = db.scalar(select(Usuario).where(func.lower(Usuario.email) == email))
    if usuario is None:
        usuario = Usuario(
            tenant_id=tenant.id,
            email=email,
            password_hash=hash_password(contrasena),
            nombre=nombre,
            rol=rol,
            subrol=subrol,
            empresa_id=empresa_id,
            activo=True,
        )
        db.add(usuario)
        db.flush()
    else:
        usuario.nombre = nombre
        usuario.rol = rol
        usuario.subrol = subrol
        usuario.empresa_id = empresa_id or usuario.empresa_id
        usuario.activo = True
    return usuario


def _paquete(db, empresa: Empresa, fila: dict[str, str]) -> Paquete:
    paquete = db.scalar(
        select(Paquete).where(
            Paquete.empresa_id == empresa.id,
            Paquete.source_url == fila["source_url"],
        )
    )
    hoy = date.today()
    vence = _fecha(fila["vigencia_hasta"])
    salida = _fecha(fila["departure_date"])
    estado = PaqueteEstado.PUBLICADO if min(vence, salida) >= hoy else PaqueteEstado.VENCIDO

    datos = {
        "tenant_id": empresa.tenant_id,
        "empresa_id": empresa.id,
        "name": fila["name"],
        "destination": fila["destination"],
        "region": fila["region"] or None,
        "country": fila["country"] or None,
        "tipo_paquete": fila["tipo_paquete"],
        "departure_date": salida,
        "return_date": _fecha(fila["return_date"]),
        "departure_month": salida.month,
        "departure_year": salida.year,
        "duration_days": _entero(fila["duration_days"]),
        "duration_nights": _entero(fila["duration_nights"]),
        "transport": fila["transport"] or None,
        "price": _decimal(fila["price"]),
        "currency": fila["currency"],
        "price_basis": fila["price_basis"] or "por persona",
        "taxes_fees_note": fila["taxes_fees_note"] or None,
        "hotel": fila["hotel"] or None,
        "meals": fila["meals"] or None,
        "accommodation_type": fila["accommodation_type"] or None,
        "departure_place": fila["departure_place"] or None,
        "financing": fila["financing"] or None,
        "availability": fila["availability"] or None,
        "max_pasajeros": _entero(fila["max_pasajeros"]),
        "description": fila["description"] or None,
        "itinerary": fila["itinerary"] or None,
        "services_included": fila["services_included"] or None,
        "services_not_included": fila["services_not_included"] or None,
        "cancellation_conditions": fila["cancellation_conditions"] or None,
        "vigencia_desde": _fecha(fila["vigencia_desde"]),
        "vigencia_hasta": vence,
        "comision_porcentaje": _decimal(fila["comision_porcentaje"]),
        "image": fila["image"] or None,
        "images": [x.strip() for x in fila["images"].split("|") if x.strip()],
        "source_url": fila["source_url"],
        "featured": _bool(fila["featured"]),
        "discount_verified": _bool(fila["discount_verified"]),
        "habilitacion_numero": fila["habilitacion_numero"] or empresa.habilitacion_numero,
        "status": estado,
        "last_verified_at": EXTRACCION,
        "deleted_at": None,
    }
    if paquete is None:
        paquete = Paquete(**datos)
        db.add(paquete)
    else:
        for clave, valor in datos.items():
            setattr(paquete, clave, valor)
    return paquete


def main() -> int:
    admin_password = _password("SEED_ADMIN_PASSWORD")
    seller_password = os.getenv("SEED_SELLER_PASSWORD") or admin_password
    if len(seller_password) < 8:
        raise RuntimeError("SEED_SELLER_PASSWORD debe tener al menos 8 caracteres.")

    empresas_csv = _leer_csv("empresas.csv")
    paquetes_csv = _leer_csv("paquetes.csv")

    with SessionLocal() as db:
        sistema = _tenant(db, "sistema", "Marketplace", TenantTipo.SISTEMA)
        super_email = os.getenv("SEED_SUPER_EMAIL", "super@marketplace.local")
        _usuario(
            db,
            tenant=sistema,
            email=super_email,
            nombre="Super Admin",
            rol=UsuarioRol.SUPER_ADMIN,
            contrasena=admin_password,
        )

        empresas: dict[str, Empresa] = {}
        for fila in empresas_csv:
            tenant = _tenant(db, fila["slug"], fila["nombre"], TenantTipo.EMPRESA)
            empresa = _empresa(db, tenant, fila)
            _usuario(
                db,
                tenant=tenant,
                email=fila["admin_email"],
                nombre=fila["admin_nombre"],
                rol=UsuarioRol.EMPRESA,
                subrol="admin",
                contrasena=admin_password,
                empresa_id=empresa.id,
            )
            empresas[fila["slug"]] = empresa

        vendedor_tenant = _tenant(db, "vendedor-demo", "Vendedor Demo", TenantTipo.VENDEDOR)
        vendedor_usuario = _usuario(
            db,
            tenant=vendedor_tenant,
            email=os.getenv("SEED_SELLER_EMAIL", "vendedor@demo.local"),
            nombre="Vendedor Demo",
            rol=UsuarioRol.VENDEDOR,
            contrasena=seller_password,
        )
        vendedor = db.scalar(select(Vendedor).where(Vendedor.usuario_id == vendedor_usuario.id))
        if vendedor is None:
            vendedor = Vendedor(
                tenant_id=vendedor_tenant.id,
                usuario_id=vendedor_usuario.id,
                nombre="Vendedor Demo",
                activo=True,
                comision_default_porcentaje=10,
            )
            db.add(vendedor)
            db.flush()
        vendedor_usuario.vendedor_id = vendedor.id

        suscripcion = db.scalar(
            select(Suscripcion).where(Suscripcion.vendedor_id == vendedor.id)
        )
        if suscripcion is None:
            db.add(
                Suscripcion(
                    tenant_id=vendedor_tenant.id,
                    vendedor_id=vendedor.id,
                    plan=SuscripcionPlan.PRO,
                    estado=SuscripcionEstado.ACTIVA,
                    renovacion=date.today() + timedelta(days=30),
                )
            )
        else:
            suscripcion.plan = SuscripcionPlan.PRO
            suscripcion.estado = SuscripcionEstado.ACTIVA
            suscripcion.renovacion = date.today() + timedelta(days=30)

        publicados = 0
        for fila in paquetes_csv:
            empresa = empresas[fila["empresa_slug"]]
            paquete = _paquete(db, empresa, fila)
            if paquete.status == PaqueteEstado.PUBLICADO:
                publicados += 1

        db.commit()

    print(f"Seed OK: {len(empresas_csv)} empresas, {len(paquetes_csv)} paquetes ({publicados} publicados).")
    print("Usuarios demo:")
    print(f"  super: {super_email}")
    for fila in empresas_csv:
        print(f"  {fila['slug']}: {fila['admin_email']}")
    print(f"  vendedor: {os.getenv('SEED_SELLER_EMAIL', 'vendedor@demo.local')}")
    print("Las contraseñas provienen de SEED_ADMIN_PASSWORD / SEED_SELLER_PASSWORD.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
