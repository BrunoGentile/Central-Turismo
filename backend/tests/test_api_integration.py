"""Tests de integración contra PostgreSQL.

Se saltan si no existe TEST_DATABASE_URL. La base indicada debe ser descartable:
el fixture recrea el esquema público y ejecuta la migración 0001.
"""
from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.jobs.vencer_paquetes import vencer_paquetes
from app.main import app
from app.models import (
    Cliente,
    Empresa,
    EmpresaEstado,
    Paquete,
    PaqueteEstado,
    Tenant,
    TenantEstado,
    TenantTipo,
    TipoPaquete,
    Usuario,
    UsuarioRol,
    Vendedor,
)

BACKEND = Path(__file__).resolve().parents[1]
PASSWORD = "testpass123"
PASSWORD_HASH = hash_password(PASSWORD)

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.getenv("TEST_DATABASE_URL"),
        reason="Definí TEST_DATABASE_URL para correr los tests de integración.",
    ),
]


@pytest.fixture(scope="session")
def test_engine():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL no está definida.")
    os.environ["DATABASE_URL"] = url

    engine = create_engine(url, pool_pre_ping=True)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))

    from alembic import command
    from alembic.config import Config

    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    command.upgrade(config, "head")

    yield engine
    engine.dispose()


@pytest.fixture
def db(test_engine):
    Session = sessionmaker(bind=test_engine, expire_on_commit=False)
    with Session() as session:
        yield session
        session.rollback()
    tablas = ", ".join(f'"{tabla.name}"' for tabla in Base.metadata.sorted_tables)
    with test_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tablas} RESTART IDENTITY CASCADE"))


@pytest.fixture
def client(db):
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as cliente:
        yield cliente
    app.dependency_overrides.clear()


def _empresa(db, slug: str, nombre: str, cuit: str, estado: EmpresaEstado):
    tenant = Tenant(
        nombre=nombre,
        slug=slug,
        tipo=TenantTipo.EMPRESA,
        estado=TenantEstado.ACTIVO,
    )
    db.add(tenant)
    db.flush()
    empresa = Empresa(
        tenant_id=tenant.id,
        nombre=nombre,
        cuit=cuit,
        website=f"https://{slug}.example",
        habilitacion_numero=f"LEG-{slug}",
        estado=estado,
    )
    db.add(empresa)
    db.flush()
    return tenant, empresa


def _admin(db, tenant: Tenant, empresa: Empresa, email: str):
    usuario = Usuario(
        tenant_id=tenant.id,
        email=email,
        password_hash=PASSWORD_HASH,
        nombre=f"Admin {empresa.nombre}",
        rol=UsuarioRol.EMPRESA,
        subrol="admin",
        empresa_id=empresa.id,
        activo=True,
    )
    db.add(usuario)
    db.flush()
    return usuario


@pytest.fixture
def datos(db):
    tenant_a, empresa_a = _empresa(db, "empresa-a", "Agencia A", "CUIT-A", EmpresaEstado.APROBADA)
    tenant_b, empresa_b = _empresa(db, "empresa-b", "Agencia B", "CUIT-B", EmpresaEstado.APROBADA)
    tenant_c, empresa_c = _empresa(db, "empresa-c", "Agencia C", "CUIT-C", EmpresaEstado.SUSPENDIDA)
    admin_a = _admin(db, tenant_a, empresa_a, "admin.a@test.local")
    admin_b = _admin(db, tenant_b, empresa_b, "admin.b@test.local")

    tenant_v = Tenant(
        nombre="Vendedor Test",
        slug="vendedor-test",
        tipo=TenantTipo.VENDEDOR,
        estado=TenantEstado.ACTIVO,
    )
    db.add(tenant_v)
    db.flush()
    usuario_v = Usuario(
        tenant_id=tenant_v.id,
        email="vendedor@test.local",
        password_hash=PASSWORD_HASH,
        nombre="Vendedor Test",
        rol=UsuarioRol.VENDEDOR,
        activo=True,
    )
    db.add(usuario_v)
    db.flush()
    vendedor = Vendedor(
        tenant_id=tenant_v.id,
        usuario_id=usuario_v.id,
        nombre="Vendedor Test",
        activo=True,
        comision_default_porcentaje=10,
    )
    db.add(vendedor)
    db.flush()
    usuario_v.vendedor_id = vendedor.id
    cliente = Cliente(
        tenant_id=tenant_v.id,
        vendedor_id=vendedor.id,
        nombre="Cliente Test",
        email="cliente@test.local",
        activo=True,
    )
    db.add(cliente)
    db.commit()
    return SimpleNamespace(
        db=db,
        tenant_a=tenant_a,
        empresa_a=empresa_a,
        tenant_b=tenant_b,
        empresa_b=empresa_b,
        tenant_c=tenant_c,
        empresa_c=empresa_c,
        admin_a=admin_a,
        admin_b=admin_b,
        vendedor=vendedor,
        cliente=cliente,
    )


def crear_paquete(
    db,
    empresa: Empresa,
    *,
    status: PaqueteEstado = PaqueteEstado.PUBLICADO,
    precio: float = 100000,
    destino: str = "Bariloche",
    **cambios,
) -> Paquete:
    hoy = date.today()
    datos = dict(
        tenant_id=empresa.tenant_id,
        empresa_id=empresa.id,
        name=f"Paquete {destino}",
        destination=destino,
        region="Patagonia",
        country="Argentina",
        tipo_paquete=TipoPaquete.NATURALEZA,
        departure_date=hoy + timedelta(days=30),
        return_date=hoy + timedelta(days=35),
        departure_month=(hoy + timedelta(days=30)).month,
        departure_year=(hoy + timedelta(days=30)).year,
        duration_days=6,
        duration_nights=5,
        transport="Bus",
        price=precio,
        currency="ARS",
        price_basis="por persona",
        availability="Disponible",
        services_included="Alojamiento y transporte",
        services_not_included="Bebidas",
        cancellation_conditions="Consultar condiciones",
        vigencia_desde=hoy - timedelta(days=1),
        vigencia_hasta=hoy + timedelta(days=20),
        habilitacion_numero=empresa.habilitacion_numero,
        comision_porcentaje=10,
        source_url=f"https://{empresa.nombre.lower().replace(' ', '-')}.example/{uuid4().hex}",
        status=status,
        images=[],
    )
    datos.update(cambios)
    paquete = Paquete(**datos)
    db.add(paquete)
    db.commit()
    db.refresh(paquete)
    return paquete


def login(client: TestClient, email: str) -> str:
    respuesta = client.post(
        "/api/auth/login",
        json={"email": email, "contrasena": PASSWORD},
    )
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["token"]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_aislamiento_entre_empresas(client, datos):
    paquete_b = crear_paquete(datos.db, datos.empresa_b)
    token_a = login(client, "admin.a@test.local")
    token_b = login(client, "admin.b@test.local")

    ajeno = client.get(f"/api/empresa/paquetes/{paquete_b.id}", headers=auth(token_a))
    propio = client.get(f"/api/empresa/paquetes/{paquete_b.id}", headers=auth(token_b))

    assert ajeno.status_code == 404
    assert propio.status_code == 200
    assert propio.json()["empresa_id"] == str(datos.empresa_b.id)


def test_publicacion_bloqueada_y_luego_habilitada(client, datos):
    incompleto = Paquete(
        tenant_id=datos.tenant_a.id,
        empresa_id=datos.empresa_a.id,
        name="Incompleto",
        destination="Bariloche",
        tipo_paquete=TipoPaquete.NATURALEZA,
        price_basis="por persona",
        status=PaqueteEstado.BORRADOR,
    )
    datos.db.add(incompleto)
    datos.db.commit()

    token = login(client, "admin.a@test.local")
    bloqueado = client.post(
        f"/api/empresa/paquetes/{incompleto.id}/publicar", headers=auth(token)
    )
    assert bloqueado.status_code == 422
    assert "campos" in bloqueado.json()
    datos.db.expire_all()
    assert datos.db.get(Paquete, incompleto.id).status == PaqueteEstado.BORRADOR

    completo = crear_paquete(
        datos.db, datos.empresa_a, status=PaqueteEstado.BORRADOR
    )
    publicado = client.post(
        f"/api/empresa/paquetes/{completo.id}/publicar", headers=auth(token)
    )
    assert publicado.status_code == 200
    assert publicado.json()["status"] == "publicado"


def test_busqueda_publica_filtra_empresa_aprobada_y_vigencia(client, datos):
    valido = crear_paquete(datos.db, datos.empresa_a, precio=100000)
    crear_paquete(datos.db, datos.empresa_a, status=PaqueteEstado.BORRADOR)
    crear_paquete(
        datos.db,
        datos.empresa_b,
        status=PaqueteEstado.PUBLICADO,
        vigencia_desde=date.today() - timedelta(days=10),
        vigencia_hasta=date.today() - timedelta(days=1),
    )
    crear_paquete(datos.db, datos.empresa_c, status=PaqueteEstado.PUBLICADO)

    respuesta = client.get("/api/paquetes", params={"destino": "bariloche"})
    assert respuesta.status_code == 200
    ids = {item["id"] for item in respuesta.json()}
    assert ids == {str(valido.id)}


def test_comparacion_limita_y_omite_no_publicados(client, datos):
    p1 = crear_paquete(datos.db, datos.empresa_a, precio=300000)
    p2 = crear_paquete(datos.db, datos.empresa_a, precio=100000)
    p3 = crear_paquete(datos.db, datos.empresa_b, precio=200000)
    borrador = crear_paquete(datos.db, datos.empresa_b, status=PaqueteEstado.BORRADOR)

    respuesta = client.get(
        "/api/comparacion",
        params={"ids": f"{p1.id},{p2.id},{p3.id},{borrador.id}"},
    )
    assert respuesta.status_code == 422

    respuesta = client.get(
        "/api/comparacion", params={"ids": f"{p1.id},{p2.id},{borrador.id}"}
    )
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["solicitados"] == 3
    assert cuerpo["devueltos"] == 2
    assert cuerpo["ids_omitidos"] == [str(borrador.id)]


def test_comision_solo_existe_despues_de_validar_venta(client, datos):
    paquete = crear_paquete(datos.db, datos.empresa_a, precio=100000)
    token_v = login(client, "vendedor@test.local")
    token_a = login(client, "admin.a@test.local")

    venta = client.post(
        "/api/ventas",
        headers=auth(token_v),
        json={
            "paquete_id": str(paquete.id),
            "cliente_id": str(datos.cliente.id),
            "monto": 100000,
            "moneda": "ARS",
        },
    )
    assert venta.status_code == 201, venta.text
    venta_id = venta.json()["id"]

    sin_comision = client.get(
        "/api/vendedores/me/comisiones", headers=auth(token_v)
    )
    assert sin_comision.status_code == 200
    assert sin_comision.json() == []

    validada = client.post(
        f"/api/empresas/me/ventas/{venta_id}/validar", headers=auth(token_a)
    )
    assert validada.status_code == 200, validada.text
    cuerpo = validada.json()
    assert cuerpo["venta"]["estado"] == "validada"
    assert float(cuerpo["comision"]["monto_comision"]) == 10000.0

    comisiones = client.get(
        "/api/vendedores/me/comisiones", headers=auth(token_v)
    )
    assert len(comisiones.json()) == 1


def test_roles_sin_permiso_responden_403(client, datos):
    token_v = login(client, "vendedor@test.local")
    token_a = login(client, "admin.a@test.local")

    panel = client.get("/api/empresa/paquetes", headers=auth(token_v))
    ventas = client.get("/api/vendedores/me/ventas", headers=auth(token_a))

    assert panel.status_code == 403
    assert ventas.status_code == 403


def test_job_diario_vence_paquetes_fuera_de_fecha(db, datos):
    hoy = date.today()
    vencido = crear_paquete(
        datos.db,
        datos.empresa_a,
        vigencia_desde=hoy - timedelta(days=10),
        vigencia_hasta=hoy - timedelta(days=1),
    )
    vigente = crear_paquete(datos.db, datos.empresa_a)

    cantidad = vencer_paquetes(db, hoy)
    db.expire_all()

    assert cantidad == 1
    assert db.get(Paquete, vencido.id).status == PaqueteEstado.VENCIDO
    assert db.get(Paquete, vigente.id).status == PaqueteEstado.PUBLICADO
