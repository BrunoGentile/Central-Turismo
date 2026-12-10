"""Modelo SQLAlchemy 2.0 derivado de /contracts/openapi.yaml.

Reglas reflejadas en el esquema:
- Toda tabla de negocio tiene `tenant_id` NOT NULL.
- Los estados son enums nativos de PostgreSQL alineados con el contrato.
- Un paquete no puede estar `publicado` sin sus campos obligatorios
  (CHECK `ck_paquetes_ck_publicacion_completa`).
- Las auditorías de ventas/comisiones se pueblan con triggers en la migración.
"""
from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy import Enum as SaEnum
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID as PgUUID
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from app.db.base import Base


UUID_TYPE = PgUUID(as_uuid=True)


# ─── Enums (coinciden con los creados en la migración 0001) ───────────────
class TenantTipo(str, Enum):
    SISTEMA = "sistema"
    EMPRESA = "empresa"
    VENDEDOR = "vendedor"


class TenantEstado(str, Enum):
    ACTIVO = "activo"
    SUSPENDIDO = "suspendido"


class UsuarioRol(str, Enum):
    SUPER_ADMIN = "super_admin"
    EMPRESA = "empresa"
    VENDEDOR = "vendedor"
    CLIENTE = "cliente"


class EmpresaEstado(str, Enum):
    PENDIENTE = "pendiente"
    APROBADA = "aprobada"
    RECHAZADA = "rechazada"
    SUSPENDIDA = "suspendida"


class PaqueteEstado(str, Enum):
    BORRADOR = "borrador"
    PUBLICADO = "publicado"
    PAUSADO = "pausado"
    VENCIDO = "vencido"


class TipoPaquete(str, Enum):
    AVENTURA = "aventura"
    PLAYA = "playa"
    CRUCERO = "crucero"
    NATURALEZA = "naturaleza"
    CULTURAL = "cultural"


class CotizacionEstado(str, Enum):
    BORRADOR = "borrador"
    ENVIADA = "enviada"


class VentaEstado(str, Enum):
    PENDIENTE_VALIDACION = "pendiente_validacion"
    VALIDADA = "validada"
    RECHAZADA = "rechazada"


class ComisionEstado(str, Enum):
    GENERADA = "generada"
    PAGADA = "pagada"
    ANULADA = "anulada"


class SuscripcionPlan(str, Enum):
    FREE = "free"
    PRO = "pro"


class SuscripcionEstado(str, Enum):
    ACTIVA = "activa"
    PRUEBA = "prueba"
    VENCIDA = "vencida"
    SUSPENDIDA = "suspendida"


class AuditoriaAccion(str, Enum):
    REGISTRADA = "registrada"
    VALIDADA = "validada"
    RECHAZADA = "rechazada"
    GENERADA = "generada"
    PAGADA = "pagada"
    ANULADA = "anulada"


def enum_col(tipo: type[Enum], nombre: str):
    """Enum nativo ya creado por la migración; no intenta crearlo de nuevo."""
    return mapped_column(
        SaEnum(tipo, name=nombre, native_enum=True, create_type=False),
        nullable=False,
    )


# ─── Mixins ──────────────────────────────────────────────────────────────
class UUIDPkMixin:
    id: Mapped[UUID] = mapped_column(UUID_TYPE, primary_key=True, default=uuid4)


class TenantMixin:
    @declared_attr
    def tenant_id(cls):
        return mapped_column(
            UUID_TYPE,
            ForeignKey("tenants.id", ondelete="RESTRICT"),
            nullable=False,
            index=True,
        )


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


# ─── Tablas ──────────────────────────────────────────────────────────────
class Tenant(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "tenants"

    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    tipo = enum_col(TenantTipo, "tenant_tipo")
    estado = enum_col(TenantEstado, "tenant_estado")


class Usuario(TenantMixin, UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        Index("ix_usuarios_email_lower", text("lower(email)"), unique=True),
        Index("ix_usuarios_tenant_id_rol", "tenant_id", "rol"),
    )

    email: Mapped[str] = mapped_column(String(320), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    rol = enum_col(UsuarioRol, "usuario_rol")
    subrol: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    empresa_id: Mapped[Optional[UUID]] = mapped_column(
        UUID_TYPE, ForeignKey("empresas.id", ondelete="SET NULL"), nullable=True
    )
    vendedor_id: Mapped[Optional[UUID]] = mapped_column(
        UUID_TYPE, ForeignKey("vendedores.id", ondelete="SET NULL"), nullable=True
    )
    activo: Mapped[bool] = mapped_column(
        nullable=False, default=True, server_default=text("true")
    )


class RefreshToken(TenantMixin, UUIDPkMixin, Base):
    __tablename__ = "refresh_tokens"

    usuario_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Empresa(TenantMixin, UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "empresas"
    __table_args__ = (UniqueConstraint("tenant_id", name="uq_empresas_tenant_id"),)

    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    cuit: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    email_contacto: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    logo: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    descripcion: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    habilitacion_numero: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    estado = enum_col(EmpresaEstado, "empresa_estado")
    aprobada_por: Mapped[Optional[UUID]] = mapped_column(
        UUID_TYPE, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    aprobada_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class Vendedor(TenantMixin, UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "vendedores"
    __table_args__ = (
        UniqueConstraint("tenant_id", name="uq_vendedores_tenant_id"),
        UniqueConstraint("usuario_id", name="uq_vendedores_usuario_id"),
    )

    usuario_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    activo: Mapped[bool] = mapped_column(
        nullable=False, default=True, server_default=text("true")
    )
    comision_default_porcentaje: Mapped[float] = mapped_column(
        Numeric(5, 2), nullable=False, default=10, server_default=text("10")
    )


class Lead(TenantMixin, UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "leads"

    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    mensaje: Mapped[str] = mapped_column(Text, nullable=False)
    paquete_id: Mapped[Optional[UUID]] = mapped_column(
        UUID_TYPE, ForeignKey("paquetes.id", ondelete="SET NULL"), nullable=True
    )
    empresa_id: Mapped[Optional[UUID]] = mapped_column(
        UUID_TYPE, ForeignKey("empresas.id", ondelete="SET NULL"), nullable=True
    )


class Cliente(TenantMixin, UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "clientes"
    __table_args__ = (Index("ix_clientes_tenant_vendedor", "tenant_id", "vendedor_id"),)

    vendedor_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("vendedores.id", ondelete="RESTRICT"), nullable=False
    )
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
    telefono: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    notas: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    activo: Mapped[bool] = mapped_column(
        nullable=False, default=True, server_default=text("true")
    )


PUBLICACION_COMPLETA_SQL = """
status <> 'publicado' OR (
    empresa_id IS NOT NULL
    AND destination IS NOT NULL AND btrim(destination) <> ''
    AND departure_date IS NOT NULL
    AND return_date IS NOT NULL AND return_date >= departure_date
    AND duration_days IS NOT NULL AND duration_days > 0
    AND price IS NOT NULL AND price >= 0
    AND currency IS NOT NULL AND btrim(currency) <> ''
    AND services_included IS NOT NULL AND btrim(services_included) <> ''
    AND services_not_included IS NOT NULL AND btrim(services_not_included) <> ''
    AND cancellation_conditions IS NOT NULL AND btrim(cancellation_conditions) <> ''
    AND vigencia_desde IS NOT NULL
    AND vigencia_hasta IS NOT NULL AND vigencia_hasta >= vigencia_desde
    AND habilitacion_numero IS NOT NULL AND btrim(habilitacion_numero) <> ''
)
"""


class Paquete(TenantMixin, UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "paquetes"
    __table_args__ = (
        CheckConstraint(PUBLICACION_COMPLETA_SQL, name="publicacion_completa"),
        Index("ix_paquetes_estado_vigencia", "status", "vigencia_desde", "vigencia_hasta"),
        Index("ix_paquetes_estado_salida", "status", "departure_date"),
        Index("ix_paquetes_empresa_estado", "empresa_id", "status"),
        Index("ix_paquetes_destino_lower", text("lower(destination)")),
    )

    empresa_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("empresas.id", ondelete="RESTRICT"), nullable=False
    )
    habilitacion_numero: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    destination: Mapped[str] = mapped_column(String(300), nullable=False)
    region: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    tipo_paquete = enum_col(TipoPaquete, "tipo_paquete")
    departure_date: Mapped[Optional[date]] = mapped_column(nullable=True)
    return_date: Mapped[Optional[date]] = mapped_column(nullable=True)
    departure_month: Mapped[Optional[int]] = mapped_column(nullable=True)
    departure_year: Mapped[Optional[int]] = mapped_column(nullable=True)
    duration_days: Mapped[Optional[int]] = mapped_column(nullable=True)
    duration_nights: Mapped[Optional[int]] = mapped_column(nullable=True)
    transport: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    price: Mapped[Optional[float]] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)
    price_basis: Mapped[str] = mapped_column(
        String(60), nullable=False, default="por persona", server_default="por persona"
    )
    taxes_fees_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    hotel: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    meals: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    accommodation_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    departure_place: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    financing: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    availability: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    max_pasajeros: Mapped[Optional[int]] = mapped_column(nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    itinerary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    services_included: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    services_not_included: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancellation_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    vigencia_desde: Mapped[Optional[date]] = mapped_column(nullable=True)
    vigencia_hasta: Mapped[Optional[date]] = mapped_column(nullable=True)
    comision_porcentaje: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    image: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    images: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    source_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status = mapped_column(
        SaEnum(PaqueteEstado, name="paquete_estado", native_enum=True, create_type=False),
        nullable=False,
        default=PaqueteEstado.BORRADOR,
        server_default="borrador",
        index=True,
    )
    featured: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=text("false")
    )
    discount_verified: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=text("false")
    )
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class Cotizacion(TenantMixin, UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "cotizaciones"
    __table_args__ = (
        UniqueConstraint("token_publico", name="uq_cotizaciones_token_publico"),
        Index("ix_cotizaciones_tenant_vendedor", "tenant_id", "vendedor_id"),
    )

    vendedor_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("vendedores.id", ondelete="RESTRICT"), nullable=False
    )
    cliente_id: Mapped[Optional[UUID]] = mapped_column(
        UUID_TYPE, ForeignKey("clientes.id", ondelete="SET NULL"), nullable=True
    )
    cliente_nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    cliente_email: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
    cliente_telefono: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    paquetes: Mapped[list] = mapped_column(
        ARRAY(UUID_TYPE), nullable=False, default=list, server_default=text("'{}'::uuid[]")
    )
    paquetes_snapshot: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    token_publico: Mapped[str] = mapped_column(String(64), nullable=False)
    link: Mapped[str] = mapped_column(Text, nullable=False)
    total_estimado: Mapped[Optional[float]] = mapped_column(Numeric(14, 2), nullable=True)
    moneda: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)
    estado = enum_col(CotizacionEstado, "cotizacion_estado")
    notas: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class Venta(TenantMixin, UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "ventas"
    __table_args__ = (
        Index("ix_ventas_tenant_vendedor", "tenant_id", "vendedor_id"),
        Index("ix_ventas_empresa_estado", "empresa_id", "estado"),
    )

    # `tenant_id` es el vendedor que registra; `empresa_tenant_id` permite al
    # tenant empresa consultar sus ventas sin mezclar con las de otros vendedores.
    empresa_tenant_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("tenants.id", ondelete="RESTRICT"), nullable=False
    )
    vendedor_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("vendedores.id", ondelete="RESTRICT"), nullable=False
    )
    empresa_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("empresas.id", ondelete="RESTRICT"), nullable=False
    )
    paquete_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("paquetes.id", ondelete="RESTRICT"), nullable=False
    )
    cliente_id: Mapped[Optional[UUID]] = mapped_column(
        UUID_TYPE, ForeignKey("clientes.id", ondelete="SET NULL"), nullable=True
    )
    cotizacion_id: Mapped[Optional[UUID]] = mapped_column(
        UUID_TYPE, ForeignKey("cotizaciones.id", ondelete="SET NULL"), nullable=True
    )
    cliente_nombre_snapshot: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    monto: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    moneda: Mapped[str] = mapped_column(String(3), nullable=False)
    estado = enum_col(VentaEstado, "venta_estado")
    notas: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    validada_por: Mapped[Optional[UUID]] = mapped_column(
        UUID_TYPE, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    validada_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class VentaAuditoria(UUIDPkMixin, Base):
    __tablename__ = "venta_auditoria"
    __table_args__ = (Index("ix_venta_auditoria_venta_id", "venta_id", "created_at"),)

    tenant_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("tenants.id", ondelete="RESTRICT"), nullable=False
    )
    venta_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("ventas.id", ondelete="CASCADE"), nullable=False
    )
    empresa_id: Mapped[UUID] = mapped_column(UUID_TYPE, nullable=False)
    actor_usuario_id: Mapped[Optional[UUID]] = mapped_column(UUID_TYPE, nullable=True)
    accion = enum_col(AuditoriaAccion, "auditoria_accion")
    estado_anterior: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    estado_nuevo: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    detalle: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Comision(TenantMixin, UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "comisiones"
    __table_args__ = (
        UniqueConstraint("venta_id", name="uq_comisiones_venta_id"),
        Index("ix_comisiones_tenant_mes", "tenant_id", "mes"),
        Index("ix_comisiones_vendedor_mes", "vendedor_id", "mes"),
    )

    vendedor_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("vendedores.id", ondelete="RESTRICT"), nullable=False
    )
    empresa_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("empresas.id", ondelete="RESTRICT"), nullable=False
    )
    venta_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("ventas.id", ondelete="RESTRICT"), nullable=False
    )
    paquete_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("paquetes.id", ondelete="RESTRICT"), nullable=False
    )
    monto_venta: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    moneda: Mapped[str] = mapped_column(String(3), nullable=False)
    porcentaje: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    monto_comision: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    mes: Mapped[str] = mapped_column(String(7), nullable=False)
    estado = enum_col(ComisionEstado, "comision_estado")
    generada_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    pagada_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class ComisionAuditoria(UUIDPkMixin, Base):
    __tablename__ = "comision_auditoria"
    __table_args__ = (Index("ix_comision_auditoria_comision_id", "comision_id", "created_at"),)

    tenant_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("tenants.id", ondelete="RESTRICT"), nullable=False
    )
    comision_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("comisiones.id", ondelete="CASCADE"), nullable=False
    )
    actor_usuario_id: Mapped[Optional[UUID]] = mapped_column(UUID_TYPE, nullable=True)
    accion = enum_col(AuditoriaAccion, "auditoria_accion")
    estado_anterior: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    estado_nuevo: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    monto_comision: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    detalle: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Suscripcion(TenantMixin, UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "suscripciones"
    __table_args__ = (UniqueConstraint("vendedor_id", name="uq_suscripciones_vendedor_id"),)

    vendedor_id: Mapped[UUID] = mapped_column(
        UUID_TYPE, ForeignKey("vendedores.id", ondelete="CASCADE"), nullable=False
    )
    plan = enum_col(SuscripcionPlan, "suscripcion_plan")
    estado = enum_col(SuscripcionEstado, "suscripcion_estado")
    renovacion: Mapped[Optional[date]] = mapped_column(nullable=True)


class PagoStub(TenantMixin, UUIDPkMixin, Base):
    __tablename__ = "pagos_stub"

    actor_usuario_id: Mapped[Optional[UUID]] = mapped_column(
        UUID_TYPE, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    vendedor_id: Mapped[Optional[UUID]] = mapped_column(
        UUID_TYPE, ForeignKey("vendedores.id", ondelete="SET NULL"), nullable=True
    )
    concepto: Mapped[str] = mapped_column(String(200), nullable=False)
    monto: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    moneda: Mapped[str] = mapped_column(String(3), nullable=False)
    proveedor: Mapped[str] = mapped_column(
        String(40), nullable=False, default="stub", server_default="stub"
    )
    estado: Mapped[str] = mapped_column(
        String(40), nullable=False, default="simulado", server_default="simulado"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
