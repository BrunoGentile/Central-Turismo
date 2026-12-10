"""Schemas Pydantic derivados de /contracts/openapi.yaml."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.models import (
    CotizacionEstado,
    EmpresaEstado,
    PaqueteEstado,
    SuscripcionEstado,
    SuscripcionPlan,
    TipoPaquete,
    VentaEstado,
)


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class CampoFaltante(BaseModel):
    campo: str
    etiqueta: str


class ErrorResponse(BaseModel):
    mensaje: str
    codigo: Optional[str] = None
    campos_faltantes: list[CampoFaltante] = Field(default_factory=list)
    detalle: Optional[dict[str, Any]] = None


class Health(ORMModel):
    ok: bool
    hora: datetime


class Rol(ORMModel):
    codigo: str
    descripcion: str


class UsuarioOut(ORMModel):
    id: UUID
    tenant_id: UUID
    email: str
    nombre: str
    rol: str
    subrol: Optional[str] = None
    roles: list[str] = Field(default_factory=list)
    empresa_id: Optional[UUID] = None
    vendedor_id: Optional[UUID] = None
    activo: bool


class LoginIn(BaseModel):
    email: str
    contrasena: str


class TokenPar(BaseModel):
    access_token: str
    token: str
    token_type: str = "Bearer"
    expires_in: int
    refresh_expires_in: Optional[int] = None
    usuario: UsuarioOut


class EmpresaCreate(BaseModel):
    nombre: str = Field(min_length=2)
    cuit: str
    email_contacto: str
    website: Optional[str] = None
    logo: Optional[str] = None
    descripcion: Optional[str] = None
    habilitacion_numero: Optional[str] = None


class EmpresaUpdate(BaseModel):
    nombre: Optional[str] = Field(default=None, min_length=2)
    website: Optional[str] = None
    logo: Optional[str] = None
    descripcion: Optional[str] = None
    habilitacion_numero: Optional[str] = None
    email_contacto: Optional[str] = None


class EmpresaOut(ORMModel):
    id: UUID
    tenant_id: UUID
    nombre: str
    cuit: str
    email_contacto: Optional[str] = None
    website: Optional[str] = None
    logo: Optional[str] = None
    descripcion: Optional[str] = None
    habilitacion_numero: Optional[str] = None
    estado: EmpresaEstado
    aprobada_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class EmpresaPublicaOut(ORMModel):
    id: UUID
    nombre: str
    website: Optional[str] = None
    logo: Optional[str] = None
    descripcion: Optional[str] = None
    estado: EmpresaEstado


class EmpresaUsuarioCreate(BaseModel):
    nombre: str = Field(min_length=2)
    email: str
    contrasena: str = Field(min_length=8)
    rol: str = Field(pattern="^(empresa_admin|empresa_usuario)$")


class EmpresaUsuarioUpdate(BaseModel):
    nombre: Optional[str] = None
    contrasena: Optional[str] = Field(default=None, min_length=8)
    rol: Optional[str] = Field(default=None, pattern="^(empresa_admin|empresa_usuario)$")
    activo: Optional[bool] = None


class EmpresaUsuarioOut(ORMModel):
    id: UUID
    tenant_id: UUID
    empresa_id: UUID
    nombre: str
    email: str
    rol: str
    activo: bool
    created_at: datetime


class PaqueteCreate(BaseModel):
    name: str = Field(min_length=2)
    destination: str = Field(min_length=2)
    tipo_paquete: TipoPaquete
    departure_date: date
    return_date: date
    duration_days: int = Field(gt=0)
    price: float = Field(ge=0)
    currency: str = Field(min_length=3, max_length=3)
    availability: str
    services_included: str
    services_not_included: str
    cancellation_conditions: str
    vigencia_desde: date
    vigencia_hasta: date
    habilitacion_numero: str
    comision_porcentaje: float = Field(ge=0, le=100)
    region: Optional[str] = None
    country: Optional[str] = None
    duration_nights: Optional[int] = None
    transport: Optional[str] = None
    price_basis: str = "por persona"
    taxes_fees_note: Optional[str] = None
    hotel: Optional[str] = None
    meals: Optional[str] = None
    accommodation_type: Optional[str] = None
    departure_place: Optional[str] = None
    financing: Optional[str] = None
    max_pasajeros: Optional[int] = None
    description: Optional[str] = None
    itinerary: Optional[str] = None
    image: Optional[str] = None
    images: list[str] = Field(default_factory=list)
    source_url: Optional[str] = None
    status: Optional[str] = None
    featured: bool = False
    discount_verified: bool = False


class PaqueteUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2)
    destination: Optional[str] = Field(default=None, min_length=2)
    tipo_paquete: Optional[TipoPaquete] = None
    departure_date: Optional[date] = None
    return_date: Optional[date] = None
    duration_days: Optional[int] = Field(default=None, gt=0)
    price: Optional[float] = Field(default=None, ge=0)
    currency: Optional[str] = None
    availability: Optional[str] = None
    services_included: Optional[str] = None
    services_not_included: Optional[str] = None
    cancellation_conditions: Optional[str] = None
    vigencia_desde: Optional[date] = None
    vigencia_hasta: Optional[date] = None
    habilitacion_numero: Optional[str] = None
    comision_porcentaje: Optional[float] = None
    region: Optional[str] = None
    country: Optional[str] = None
    duration_nights: Optional[int] = None
    transport: Optional[str] = None
    price_basis: Optional[str] = None
    taxes_fees_note: Optional[str] = None
    hotel: Optional[str] = None
    meals: Optional[str] = None
    accommodation_type: Optional[str] = None
    departure_place: Optional[str] = None
    financing: Optional[str] = None
    max_pasajeros: Optional[int] = None
    description: Optional[str] = None
    itinerary: Optional[str] = None
    image: Optional[str] = None
    images: Optional[list[str]] = None
    source_url: Optional[str] = None
    featured: Optional[bool] = None
    discount_verified: Optional[bool] = None


class PaqueteOut(ORMModel):
    id: UUID
    tenant_id: UUID
    empresa_id: UUID
    name: str
    destination: str
    tipo_paquete: TipoPaquete
    departure_date: Optional[date] = None
    return_date: Optional[date] = None
    duration_days: Optional[int] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    availability: Optional[str] = None
    services_included: Optional[str] = None
    services_not_included: Optional[str] = None
    cancellation_conditions: Optional[str] = None
    vigencia_desde: Optional[date] = None
    vigencia_hasta: Optional[date] = None
    habilitacion_numero: Optional[str] = None
    comision_porcentaje: Optional[float] = None
    status: PaqueteEstado
    images: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class PaquetePublicoOut(ORMModel):
    id: UUID
    empresa_id: UUID
    name: str
    destination: str
    tipo_paquete: TipoPaquete
    departure_date: Optional[date] = None
    return_date: Optional[date] = None
    duration_days: Optional[int] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    price_basis: Optional[str] = None
    taxes_fees_note: Optional[str] = None
    hotel: Optional[str] = None
    meals: Optional[str] = None
    accommodation_type: Optional[str] = None
    departure_place: Optional[str] = None
    financing: Optional[str] = None
    availability: Optional[str] = None
    max_pasajeros: Optional[int] = None
    description: Optional[str] = None
    itinerary: Optional[str] = None
    services_included: Optional[str] = None
    services_not_included: Optional[str] = None
    cancellation_conditions: Optional[str] = None
    vigencia_desde: Optional[date] = None
    vigencia_hasta: Optional[date] = None
    habilitacion_numero: Optional[str] = None
    image: Optional[str] = None
    images: list[str] = Field(default_factory=list)
    source_url: Optional[str] = None
    status: PaqueteEstado
    featured: bool = False
    discount_verified: bool = False
    created_at: datetime
    updated_at: datetime


class ImportacionError(BaseModel):
    fila: int
    campos_faltantes: list[CampoFaltante]


class ImportacionOut(BaseModel):
    importados: int
    errores: list[ImportacionError]


class ComparacionOut(BaseModel):
    paquetes: list[PaquetePublicoOut]
    solicitados: int
    devueltos: int
    ids_omitidos: list[UUID]


class LeadIn(BaseModel):
    nombre: str = Field(min_length=2)
    email: str
    mensaje: str = Field(min_length=5)
    paquete_id: Optional[UUID] = None


class LeadOut(BaseModel):
    ok: bool
    id: UUID


class ClienteCreate(BaseModel):
    nombre: str = Field(min_length=2)
    email: Optional[str] = None
    telefono: Optional[str] = None
    notas: Optional[str] = None


class ClienteUpdate(BaseModel):
    nombre: Optional[str] = Field(default=None, min_length=2)
    email: Optional[str] = None
    telefono: Optional[str] = None
    notas: Optional[str] = None
    activo: Optional[bool] = None


class ClienteOut(ORMModel):
    id: UUID
    tenant_id: UUID
    vendedor_id: UUID
    nombre: str
    email: Optional[str] = None
    telefono: Optional[str] = None
    notas: Optional[str] = None
    activo: bool
    created_at: datetime
    updated_at: datetime


class CotizacionCreate(BaseModel):
    cliente_nombre: str = Field(min_length=2)
    paquetes: list[UUID] = Field(min_length=1, max_length=3)
    estado: CotizacionEstado
    cliente_id: Optional[UUID] = None
    cliente_email: Optional[str] = None
    cliente_telefono: Optional[str] = None
    notas: Optional[str] = None
    total_estimado: Optional[float] = None
    moneda: Optional[str] = None


class PaqueteSnapshot(BaseModel):
    id: UUID
    name: str
    destination: str
    empresa_id: Optional[UUID] = None
    habilitacion_numero: Optional[str] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    departure_date: Optional[date] = None
    return_date: Optional[date] = None
    vigencia_desde: Optional[date] = None
    vigencia_hasta: Optional[date] = None
    estado_al_momento: PaqueteEstado


class CotizacionOut(ORMModel):
    id: UUID
    tenant_id: UUID
    vendedor_id: UUID
    cliente_id: Optional[UUID] = None
    cliente_nombre: str
    cliente_email: Optional[str] = None
    cliente_telefono: Optional[str] = None
    paquetes: list[UUID]
    paquetes_snapshot: list[dict[str, Any]]
    notas: Optional[str] = None
    total_estimado: Optional[float] = None
    moneda: Optional[str] = None
    estado: CotizacionEstado
    token_publico: str
    link: str
    created_at: datetime
    updated_at: datetime


class CotizacionPublicaOut(ORMModel):
    id: UUID
    cliente_nombre: str
    paquetes: list[dict[str, Any]]
    notas: Optional[str] = None
    total_estimado: Optional[float] = None
    moneda: Optional[str] = None
    estado: CotizacionEstado
    link: str
    created_at: datetime


class VentaCreate(BaseModel):
    paquete_id: UUID
    cliente_id: UUID
    monto: float = Field(ge=0)
    moneda: str = Field(min_length=3, max_length=3)
    cotizacion_id: Optional[UUID] = None
    notas: Optional[str] = None


class VentaLegacyRequest(BaseModel):
    cliente_nombre: str = Field(min_length=2)
    cliente_email: Optional[str] = None
    monto: float = Field(ge=0)
    moneda: str = Field(min_length=3, max_length=3)


class VentaValidacion(BaseModel):
    notas: Optional[str] = None
    acepta_comision_porcentaje: Optional[float] = Field(default=None, ge=0, le=100)


class VentaOut(ORMModel):
    id: UUID
    tenant_id: UUID
    vendedor_id: UUID
    empresa_id: UUID
    paquete_id: UUID
    cliente_id: Optional[UUID] = None
    cotizacion_id: Optional[UUID] = None
    cliente_nombre_snapshot: Optional[str] = None
    monto: float
    moneda: str
    estado: VentaEstado
    notas: Optional[str] = None
    validada_en: Optional[datetime] = Field(
        default=None,
        validation_alias=AliasChoices("validada_en", "validada_at"),
    )
    validada_por: Optional[UUID] = None
    created_at: datetime


class ComisionOut(ORMModel):
    id: UUID
    tenant_id: UUID
    vendedor_id: UUID
    empresa_id: UUID
    venta_id: UUID
    paquete_id: UUID
    monto_venta: float
    moneda: str
    porcentaje: float
    monto_comision: float
    mes: str
    estado: str
    generada_en: datetime = Field(
        validation_alias=AliasChoices("generada_en", "generada_at")
    )
    pagada_en: Optional[datetime] = Field(
        default=None,
        validation_alias=AliasChoices("pagada_en", "pagada_at"),
    )


class VentaValidadaResponse(BaseModel):
    venta: VentaOut
    comision: ComisionOut


class SuscripcionOut(ORMModel):
    id: UUID
    tenant_id: UUID
    vendedor_id: UUID
    plan: SuscripcionPlan
    estado: SuscripcionEstado
    renovacion: Optional[date] = None
    created_at: datetime
    updated_at: datetime


class SuscripcionUpdate(BaseModel):
    plan: Optional[SuscripcionPlan] = None
    estado: Optional[SuscripcionEstado] = None
    renovacion: Optional[date] = None


class PagoStubIn(BaseModel):
    concepto: str = Field(min_length=2)
    monto: float = Field(ge=0)
    moneda: str = Field(min_length=3, max_length=3)


class PagoStubOut(BaseModel):
    id: UUID
    proveedor: str
    estado: str
    mensaje: str
    created_at: datetime
