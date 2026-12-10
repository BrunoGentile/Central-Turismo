"""Esquema inicial multi-tenant.

Revision ID: 0001
Revises:
Create Date: 2026-11-28
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


UUID = pg.UUID(as_uuid=True)
TZ = sa.DateTime(timezone=True)

ENUM_VALUES = {
    "tenant_tipo": ["sistema", "empresa", "vendedor"],
    "tenant_estado": ["activo", "suspendido"],
    "usuario_rol": ["super_admin", "empresa", "vendedor", "cliente"],
    "empresa_estado": ["pendiente", "aprobada", "rechazada", "suspendida"],
    "paquete_estado": ["borrador", "publicado", "pausado", "vencido"],
    "tipo_paquete": ["aventura", "playa", "crucero", "naturaleza", "cultural"],
    "cotizacion_estado": ["borrador", "enviada"],
    "venta_estado": ["pendiente_validacion", "validada", "rechazada"],
    "comision_estado": ["generada", "pagada", "anulada"],
    "suscripcion_plan": ["free", "pro"],
    "suscripcion_estado": ["activa", "prueba", "vencida", "suspendida"],
    "auditoria_accion": [
        "registrada", "validada", "rechazada",
        "generada", "pagada", "anulada",
    ],
}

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


def enumc(column: str, key: str, nullable: bool = False, default=None):
    return sa.Column(
        column,
        sa.Enum(*ENUM_VALUES[key], name=key, native_enum=True, create_type=False),
        nullable=nullable,
        server_default=default,
    )


def plain(name, type_, nullable=True, default=None):
    return sa.Column(name, type_, nullable=nullable, server_default=default)


def strc(name, length, nullable=True, default=None):
    return plain(name, sa.String(length), nullable=nullable, default=default)


def textc(name, nullable=True):
    return plain(name, sa.Text(), nullable=nullable)


def intc(name, nullable=True):
    return plain(name, sa.Integer(), nullable=nullable)


def numc(name, precision=14, scale=2, nullable=True, default=None):
    return plain(name, sa.Numeric(precision, scale), nullable=nullable, default=default)


def boolc(name, default=False):
    return plain(name, sa.Boolean(), nullable=False, default=sa.text("true" if default else "false"))


def datec(name, nullable=True):
    return plain(name, sa.Date(), nullable=nullable)


def tsc(name, nullable=True, default_now=False):
    return plain(name, TZ, nullable=nullable, default=sa.func.now() if default_now else None)


def jsonc(name, default="[]"):
    return plain(name, pg.JSONB(), nullable=False, default=sa.text(f"'{default}'::jsonb"))


def fkc(name, target, constraint, nullable=False, ondelete="RESTRICT"):
    return sa.Column(
        name,
        UUID,
        sa.ForeignKey(target, ondelete=ondelete, name=constraint),
        nullable=nullable,
    )


def tenantc(table):
    return fkc("tenant_id", "tenants.id", f"fk_{table}_tenant_id_tenants")


def base_cols(table, with_tenant=True, with_timestamps=True):
    cols = [
        plain("id", UUID, nullable=False, default=sa.text("gen_random_uuid()")),
    ]
    if with_tenant:
        cols.append(tenantc(table))
    if with_timestamps:
        cols.extend([tsc("created_at", nullable=False, default_now=True),
                     tsc("updated_at", nullable=False, default_now=True)])
    return cols


def pk(table):
    return sa.PrimaryKeyConstraint("id", name=f"pk_{table}")


def upgrade() -> None:
    bind = op.get_bind()
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    for name, values in ENUM_VALUES.items():
        pg.ENUM(*values, name=name).create(bind, checkfirst=False)

    # ─── Raíz de aislamiento y usuarios ───────────────────────────────────
    op.create_table(
        "tenants",
        *base_cols("tenants", with_tenant=False),
        strc("nombre", 200, nullable=False),
        strc("slug", 80, nullable=False),
        enumc("tipo", "tenant_tipo", nullable=False),
        enumc("estado", "tenant_estado", nullable=False),
        pk("tenants"),
        sa.UniqueConstraint("slug", name="uq_tenants_slug"),
    )

    op.create_table(
        "usuarios",
        *base_cols("usuarios"),
        strc("email", 320, nullable=False),
        textc("password_hash", nullable=False),
        strc("nombre", 200, nullable=False),
        enumc("rol", "usuario_rol", nullable=False),
        strc("subrol", 20),
        plain("empresa_id", UUID),            # FK circular, se agrega al final
        plain("vendedor_id", UUID),           # FK circular, se agrega al final
        boolc("activo", default=True),
        pk("usuarios"),
    )
    op.create_index("ix_usuarios_tenant_id", "usuarios", ["tenant_id"])
    op.create_index("ix_usuarios_tenant_id_rol", "usuarios", ["tenant_id", "rol"])
    op.execute("CREATE UNIQUE INDEX ix_usuarios_email_lower ON usuarios (lower(email))")

    op.create_table(
        "refresh_tokens",
        *base_cols("refresh_tokens", with_timestamps=False),
        fkc("usuario_id", "usuarios.id", "fk_refresh_tokens_usuario_id_usuarios",
            ondelete="CASCADE"),
        strc("token_hash", 64, nullable=False),
        tsc("expires_at", nullable=False),
        tsc("revoked_at"),
        tsc("created_at", nullable=False, default_now=True),
        pk("refresh_tokens"),
        sa.UniqueConstraint("token_hash", name="uq_refresh_tokens_token_hash"),
    )
    op.create_index("ix_refresh_tokens_tenant_id", "refresh_tokens", ["tenant_id"])
    op.create_index("ix_refresh_tokens_usuario_id", "refresh_tokens", ["usuario_id"])

    op.create_table(
        "empresas",
        *base_cols("empresas"),
        strc("nombre", 200, nullable=False),
        strc("cuit", 20, nullable=False),
        strc("email_contacto", 320),
        strc("website", 500),
        strc("logo", 500),
        textc("descripcion"),
        strc("habilitacion_numero", 80),
        enumc("estado", "empresa_estado", nullable=False),
        plain("aprobada_por", UUID),          # FK circular, se agrega al final
        tsc("aprobada_at"),
        pk("empresas"),
        sa.UniqueConstraint("tenant_id", name="uq_empresas_tenant_id"),
        sa.UniqueConstraint("cuit", name="uq_empresas_cuit"),
    )
    op.create_index("ix_empresas_tenant_id", "empresas", ["tenant_id"])

    op.create_table(
        "vendedores",
        *base_cols("vendedores"),
        plain("usuario_id", UUID, nullable=False),  # FK circular, se agrega al final
        strc("nombre", 200, nullable=False),
        boolc("activo", default=True),
        numc("comision_default_porcentaje", 5, 2, nullable=False, default=sa.text("10")),
        pk("vendedores"),
        sa.UniqueConstraint("tenant_id", name="uq_vendedores_tenant_id"),
        sa.UniqueConstraint("usuario_id", name="uq_vendedores_usuario_id"),
    )
    op.create_index("ix_vendedores_tenant_id", "vendedores", ["tenant_id"])

    # ─── Clientes y paquetes ──────────────────────────────────────────────
    op.create_table(
        "clientes",
        *base_cols("clientes"),
        fkc("vendedor_id", "vendedores.id", "fk_clientes_vendedor_id_vendedores"),
        strc("nombre", 200, nullable=False),
        strc("email", 320),
        strc("telefono", 60),
        textc("notas"),
        boolc("activo", default=True),
        pk("clientes"),
    )
    op.create_index("ix_clientes_tenant_id", "clientes", ["tenant_id"])
    op.create_index("ix_clientes_tenant_vendedor", "clientes", ["tenant_id", "vendedor_id"])

    op.create_table(
        "paquetes",
        *base_cols("paquetes"),
        fkc("empresa_id", "empresas.id", "fk_paquetes_empresa_id_empresas"),
        strc("habilitacion_numero", 80),
        strc("name", 300, nullable=False),
        strc("destination", 300, nullable=False),
        strc("region", 150),
        strc("country", 100),
        enumc("tipo_paquete", "tipo_paquete", nullable=False),
        datec("departure_date"),
        datec("return_date"),
        intc("departure_month"),
        intc("departure_year"),
        intc("duration_days"),
        intc("duration_nights"),
        strc("transport", 150),
        numc("price"),
        strc("currency", 3),
        strc("price_basis", 60, nullable=False, default=sa.text("'por persona'")),
        textc("taxes_fees_note"),
        strc("hotel", 200),
        strc("meals", 200),
        strc("accommodation_type", 120),
        strc("departure_place", 200),
        textc("financing"),
        strc("availability", 120),
        intc("max_pasajeros"),
        textc("description"),
        textc("itinerary"),
        textc("services_included"),
        textc("services_not_included"),
        textc("cancellation_conditions"),
        datec("vigencia_desde"),
        datec("vigencia_hasta"),
        numc("comision_porcentaje", 5, 2),
        strc("image", 500),
        jsonc("images", "[]"),
        strc("source_url", 500),
        enumc("status", "paquete_estado", nullable=False, default=sa.text("'borrador'")),
        boolc("featured"),
        boolc("discount_verified"),
        tsc("last_verified_at"),
        tsc("deleted_at"),
        pk("paquetes"),
        sa.CheckConstraint(
            PUBLICACION_COMPLETA_SQL, name="publicacion_completa"
        ),
    )
    op.create_index("ix_paquetes_tenant_id", "paquetes", ["tenant_id"])
    op.create_index("ix_paquetes_status", "paquetes", ["status"])
    op.create_index(
        "ix_paquetes_estado_vigencia",
        "paquetes",
        ["status", "vigencia_desde", "vigencia_hasta"],
    )
    op.create_index("ix_paquetes_estado_salida", "paquetes", ["status", "departure_date"])
    op.create_index("ix_paquetes_empresa_estado", "paquetes", ["empresa_id", "status"])
    op.execute("CREATE INDEX ix_paquetes_destino_lower ON paquetes (lower(destination))")

    op.create_table(
        "leads",
        *base_cols("leads"),
        strc("nombre", 200, nullable=False),
        strc("email", 320, nullable=False),
        textc("mensaje", nullable=False),
        fkc("paquete_id", "paquetes.id", "fk_leads_paquete_id_paquetes",
            nullable=True, ondelete="SET NULL"),
        fkc("empresa_id", "empresas.id", "fk_leads_empresa_id_empresas",
            nullable=True, ondelete="SET NULL"),
        pk("leads"),
    )
    op.create_index("ix_leads_tenant_id", "leads", ["tenant_id"])

    # ─── Cotizaciones ─────────────────────────────────────────────────────
    op.create_table(
        "cotizaciones",
        *base_cols("cotizaciones"),
        fkc("vendedor_id", "vendedores.id", "fk_cotizaciones_vendedor_id_vendedores"),
        fkc("cliente_id", "clientes.id", "fk_cotizaciones_cliente_id_clientes",
            nullable=True, ondelete="SET NULL"),
        strc("cliente_nombre", 200, nullable=False),
        strc("cliente_email", 320),
        strc("cliente_telefono", 60),
        plain("paquetes", pg.ARRAY(UUID), nullable=False, default=sa.text("'{}'::uuid[]")),
        jsonc("paquetes_snapshot", "[]"),
        strc("token_publico", 64, nullable=False),
        textc("link", nullable=False),
        numc("total_estimado"),
        strc("moneda", 3),
        enumc("estado", "cotizacion_estado", nullable=False),
        textc("notas"),
        pk("cotizaciones"),
        sa.UniqueConstraint("token_publico", name="uq_cotizaciones_token_publico"),
    )
    op.create_index("ix_cotizaciones_tenant_id", "cotizaciones", ["tenant_id"])
    op.create_index(
        "ix_cotizaciones_tenant_vendedor", "cotizaciones", ["tenant_id", "vendedor_id"]
    )

    # ─── Ventas, auditoría y comisiones ───────────────────────────────────
    op.create_table(
        "ventas",
        *base_cols("ventas"),
        fkc("empresa_tenant_id", "tenants.id", "fk_ventas_empresa_tenant_id_tenants"),
        fkc("vendedor_id", "vendedores.id", "fk_ventas_vendedor_id_vendedores"),
        fkc("empresa_id", "empresas.id", "fk_ventas_empresa_id_empresas"),
        fkc("paquete_id", "paquetes.id", "fk_ventas_paquete_id_paquetes"),
        fkc("cliente_id", "clientes.id", "fk_ventas_cliente_id_clientes",
            nullable=True, ondelete="SET NULL"),
        fkc("cotizacion_id", "cotizaciones.id", "fk_ventas_cotizacion_id_cotizaciones",
            nullable=True, ondelete="SET NULL"),
        strc("cliente_nombre_snapshot", 200),
        numc("monto", nullable=False),
        strc("moneda", 3, nullable=False),
        enumc("estado", "venta_estado", nullable=False),
        textc("notas"),
        fkc("validada_por", "usuarios.id", "fk_ventas_validada_por_usuarios",
            nullable=True, ondelete="SET NULL"),
        tsc("validada_at"),
        pk("ventas"),
    )
    op.create_index("ix_ventas_tenant_id", "ventas", ["tenant_id"])
    op.create_index("ix_ventas_tenant_vendedor", "ventas", ["tenant_id", "vendedor_id"])
    op.create_index("ix_ventas_empresa_estado", "ventas", ["empresa_id", "estado"])

    op.create_table(
        "venta_auditoria",
        *base_cols("venta_auditoria", with_timestamps=False),
        fkc("venta_id", "ventas.id", "fk_venta_auditoria_venta_id_ventas",
            ondelete="CASCADE"),
        plain("empresa_id", UUID, nullable=False),   # denormalizado, sin FK
        plain("actor_usuario_id", UUID),
        enumc("accion", "auditoria_accion", nullable=False),
        strc("estado_anterior", 40),
        strc("estado_nuevo", 40),
        jsonc("detalle", "{}"),
        tsc("created_at", nullable=False, default_now=True),
        pk("venta_auditoria"),
    )
    op.create_index(
        "ix_venta_auditoria_venta_id", "venta_auditoria", ["venta_id", "created_at"]
    )

    op.create_table(
        "comisiones",
        *base_cols("comisiones"),
        fkc("vendedor_id", "vendedores.id", "fk_comisiones_vendedor_id_vendedores"),
        fkc("empresa_id", "empresas.id", "fk_comisiones_empresa_id_empresas"),
        fkc("venta_id", "ventas.id", "fk_comisiones_venta_id_ventas"),
        fkc("paquete_id", "paquetes.id", "fk_comisiones_paquete_id_paquetes"),
        numc("monto_venta", nullable=False),
        strc("moneda", 3, nullable=False),
        numc("porcentaje", 5, 2, nullable=False),
        numc("monto_comision", nullable=False),
        strc("mes", 7, nullable=False),
        enumc("estado", "comision_estado", nullable=False),
        tsc("generada_at", nullable=False, default_now=True),
        tsc("pagada_at"),
        pk("comisiones"),
        sa.UniqueConstraint("venta_id", name="uq_comisiones_venta_id"),
    )
    op.create_index("ix_comisiones_tenant_id", "comisiones", ["tenant_id"])
    op.create_index("ix_comisiones_tenant_mes", "comisiones", ["tenant_id", "mes"])
    op.create_index("ix_comisiones_vendedor_mes", "comisiones", ["vendedor_id", "mes"])

    op.create_table(
        "comision_auditoria",
        *base_cols("comision_auditoria", with_timestamps=False),
        fkc("comision_id", "comisiones.id", "fk_comision_auditoria_comision_id_comisiones",
            ondelete="CASCADE"),
        plain("actor_usuario_id", UUID),
        enumc("accion", "auditoria_accion", nullable=False),
        strc("estado_anterior", 40),
        strc("estado_nuevo", 40),
        numc("monto_comision", nullable=False),
        jsonc("detalle", "{}"),
        tsc("created_at", nullable=False, default_now=True),
        pk("comision_auditoria"),
    )
    op.create_index(
        "ix_comision_auditoria_comision_id",
        "comision_auditoria",
        ["comision_id", "created_at"],
    )

    op.create_table(
        "suscripciones",
        *base_cols("suscripciones"),
        fkc("vendedor_id", "vendedores.id", "fk_suscripciones_vendedor_id_vendedores",
            ondelete="CASCADE"),
        enumc("plan", "suscripcion_plan", nullable=False),
        enumc("estado", "suscripcion_estado", nullable=False),
        datec("renovacion"),
        pk("suscripciones"),
        sa.UniqueConstraint("vendedor_id", name="uq_suscripciones_vendedor_id"),
    )
    op.create_index("ix_suscripciones_tenant_id", "suscripciones", ["tenant_id"])

    op.create_table(
        "pagos_stub",
        *base_cols("pagos_stub", with_timestamps=False),
        fkc("actor_usuario_id", "usuarios.id", "fk_pagos_stub_actor_usuario_id_usuarios",
            nullable=True, ondelete="SET NULL"),
        fkc("vendedor_id", "vendedores.id", "fk_pagos_stub_vendedor_id_vendedores",
            nullable=True, ondelete="SET NULL"),
        strc("concepto", 200, nullable=False),
        numc("monto", nullable=False),
        strc("moneda", 3, nullable=False),
        strc("proveedor", 40, nullable=False, default=sa.text("'stub'")),
        strc("estado", 40, nullable=False, default=sa.text("'simulado'")),
        tsc("created_at", nullable=False, default_now=True),
        pk("pagos_stub"),
    )
    op.create_index("ix_pagos_stub_tenant_id", "pagos_stub", ["tenant_id"])

    # ─── FKs circulares (usuario ↔ empresa ↔ vendedor) ────────────────────
    op.create_foreign_key(
        "fk_usuarios_empresa_id_empresas", "usuarios", "empresas",
        ["empresa_id"], ["id"], ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_usuarios_vendedor_id_vendedores", "usuarios", "vendedores",
        ["vendedor_id"], ["id"], ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_empresas_aprobada_por_usuarios", "empresas", "usuarios",
        ["aprobada_por"], ["id"], ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_vendedores_usuario_id_usuarios", "vendedores", "usuarios",
        ["usuario_id"], ["id"], ondelete="CASCADE",
    )

    # ─── Auditoría automática (sin PII en detalle) ────────────────────────
    op.execute(
        """
        CREATE OR REPLACE FUNCTION fn_venta_auditoria() RETURNS trigger AS $$
        DECLARE
          actor uuid;
          accion_text text;
        BEGIN
          actor := NULLIF(current_setting('app.usuario_id', true), '')::uuid;

          IF TG_OP = 'INSERT' THEN
            accion_text := 'registrada';
          ELSIF NEW.estado IS DISTINCT FROM OLD.estado THEN
            accion_text := CASE NEW.estado::text
              WHEN 'validada' THEN 'validada'
              WHEN 'rechazada' THEN 'rechazada'
              ELSE 'registrada'
            END;
          ELSE
            RETURN NEW;
          END IF;

          INSERT INTO venta_auditoria (
            id, tenant_id, venta_id, empresa_id, actor_usuario_id,
            accion, estado_anterior, estado_nuevo, detalle
          ) VALUES (
            gen_random_uuid(), NEW.tenant_id, NEW.id, NEW.empresa_id, actor,
            accion_text::auditoria_accion,
            CASE WHEN TG_OP = 'INSERT' THEN NULL ELSE OLD.estado::text END,
            NEW.estado::text,
            jsonb_build_object(
              'vendedor_id', NEW.vendedor_id,
              'paquete_id', NEW.paquete_id,
              'moneda', NEW.moneda
            )
          );
          RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        "CREATE TRIGGER trg_venta_auditoria AFTER INSERT OR UPDATE OF estado ON ventas "
        "FOR EACH ROW EXECUTE FUNCTION fn_venta_auditoria()"
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION fn_comision_auditoria() RETURNS trigger AS $$
        DECLARE
          actor uuid;
          accion_text text;
        BEGIN
          actor := NULLIF(current_setting('app.usuario_id', true), '')::uuid;

          IF TG_OP = 'INSERT' THEN
            accion_text := 'generada';
          ELSIF NEW.estado IS DISTINCT FROM OLD.estado THEN
            accion_text := CASE NEW.estado::text
              WHEN 'pagada' THEN 'pagada'
              WHEN 'anulada' THEN 'anulada'
              ELSE 'generada'
            END;
          ELSE
            RETURN NEW;
          END IF;

          INSERT INTO comision_auditoria (
            id, tenant_id, comision_id, actor_usuario_id, accion,
            estado_anterior, estado_nuevo, monto_comision, detalle
          ) VALUES (
            gen_random_uuid(), NEW.tenant_id, NEW.id, actor,
            accion_text::auditoria_accion,
            CASE WHEN TG_OP = 'INSERT' THEN NULL ELSE OLD.estado::text END,
            NEW.estado::text,
            NEW.monto_comision,
            jsonb_build_object('venta_id', NEW.venta_id, 'mes', NEW.mes)
          );
          RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        "CREATE TRIGGER trg_comision_auditoria AFTER INSERT OR UPDATE OF estado "
        "ON comisiones FOR EACH ROW EXECUTE FUNCTION fn_comision_auditoria()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_comision_auditoria ON comisiones")
    op.execute("DROP TRIGGER IF EXISTS trg_venta_auditoria ON ventas")
    op.execute("DROP FUNCTION IF EXISTS fn_comision_auditoria()")
    op.execute("DROP FUNCTION IF EXISTS fn_venta_auditoria()")

    for name, table in [
        ("ix_pagos_stub_tenant_id", "pagos_stub"),
        ("ix_suscripciones_tenant_id", "suscripciones"),
        ("ix_comision_auditoria_comision_id", "comision_auditoria"),
        ("ix_comisiones_vendedor_mes", "comisiones"),
        ("ix_comisiones_tenant_mes", "comisiones"),
        ("ix_comisiones_tenant_id", "comisiones"),
        ("ix_venta_auditoria_venta_id", "venta_auditoria"),
        ("ix_ventas_empresa_estado", "ventas"),
        ("ix_ventas_tenant_vendedor", "ventas"),
        ("ix_ventas_tenant_id", "ventas"),
        ("ix_cotizaciones_tenant_vendedor", "cotizaciones"),
        ("ix_cotizaciones_tenant_id", "cotizaciones"),
        ("ix_leads_tenant_id", "leads"),
        ("ix_paquetes_empresa_estado", "paquetes"),
        ("ix_paquetes_estado_salida", "paquetes"),
        ("ix_paquetes_estado_vigencia", "paquetes"),
        ("ix_paquetes_status", "paquetes"),
        ("ix_paquetes_tenant_id", "paquetes"),
        ("ix_clientes_tenant_vendedor", "clientes"),
        ("ix_clientes_tenant_id", "clientes"),
        ("ix_vendedores_tenant_id", "vendedores"),
        ("ix_empresas_tenant_id", "empresas"),
        ("ix_usuarios_tenant_id_rol", "usuarios"),
        ("ix_usuarios_tenant_id", "usuarios"),
        ("ix_refresh_tokens_usuario_id", "refresh_tokens"),
        ("ix_refresh_tokens_tenant_id", "refresh_tokens"),
    ]:
        op.drop_index(name, table_name=table)

    op.execute("DROP INDEX IF EXISTS ix_paquetes_destino_lower")
    op.execute("DROP INDEX IF EXISTS ix_usuarios_email_lower")

    for constraint, table in [
        ("fk_vendedores_usuario_id_usuarios", "vendedores"),
        ("fk_empresas_aprobada_por_usuarios", "empresas"),
        ("fk_usuarios_vendedor_id_vendedores", "usuarios"),
        ("fk_usuarios_empresa_id_empresas", "usuarios"),
    ]:
        op.drop_constraint(constraint, table, type_="foreignkey")

    for tabla in [
        "pagos_stub",
        "suscripciones",
        "comision_auditoria",
        "comisiones",
        "venta_auditoria",
        "ventas",
        "cotizaciones",
        "leads",
        "paquetes",
        "clientes",
        "vendedores",
        "empresas",
        "refresh_tokens",
        "usuarios",
        "tenants",
    ]:
        op.drop_table(tabla)

    for name in reversed(list(ENUM_VALUES)):
        pg.ENUM(name=name).drop(bind=op.get_bind(), checkfirst=True)
