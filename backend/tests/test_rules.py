"""Reglas de dominio que no requieren PostgreSQL."""
from datetime import date, timedelta
from uuid import uuid4

from app.api.helpers import (
    estado_publico,
    paquete_publicable,
    proximo_mes,
    vencido,
)
from app.api.routers.busqueda import _sin_acentos
from app.core.security import hash_password, verify_password
from app.models import Paquete, PaqueteEstado


def paquete_completo(**cambios) -> Paquete:
    hoy = date.today()
    datos = dict(
        empresa_id=uuid4(),
        name="Bariloche",
        destination="Bariloche",
        departure_date=hoy + timedelta(days=20),
        return_date=hoy + timedelta(days=25),
        duration_days=6,
        duration_nights=5,
        price=100000,
        currency="ARS",
        services_included="Aéreo y hotel",
        services_not_included="Bebidas",
        cancellation_conditions="Consultar condiciones",
        vigencia_desde=hoy - timedelta(days=1),
        vigencia_hasta=hoy + timedelta(days=10),
        habilitacion_numero="EVT TEST",
        status=PaqueteEstado.PUBLICADO,
        deleted_at=None,
    )
    datos.update(cambios)
    paquete = Paquete()
    for clave, valor in datos.items():
        setattr(paquete, clave, valor)
    return paquete


def test_busqueda_normaliza_mayusculas_y_acentos():
    assert _sin_acentos("Villa Carlos Paz") == "villa carlos paz"
    assert _sin_acentos("MENDOZA") == "mendoza"
    assert _sin_acentos("Río Negro") == "rio negro"


def test_publicacion_bloqueada_si_faltan_obligatorios():
    paquete = paquete_completo(destination="", cancellation_conditions=None)
    faltantes = {item["campo"] for item in paquete_publicable(paquete)}
    assert {"destination", "cancellation_conditions"} <= faltantes


def test_publicacion_rechaza_regreso_anterior_a_salida():
    hoy = date.today()
    paquete = paquete_completo(
        departure_date=hoy + timedelta(days=10),
        return_date=hoy + timedelta(days=9),
    )
    faltantes = {item["campo"] for item in paquete_publicable(paquete)}
    assert "return_date" in faltantes


def test_paquete_completo_es_publicable():
    assert paquete_publicable(paquete_completo()) == []


def test_estado_publico_exige_publicado_y_vigente():
    paquete = paquete_completo()
    assert estado_publico(paquete) is True

    paquete.status = PaqueteEstado.PAUSADO
    assert estado_publico(paquete) is False


def test_vencido_por_fecha():
    ayer = date.today() - timedelta(days=1)
    paquete = paquete_completo(vigencia_hasta=ayer)
    assert vencido(paquete) is True
    assert estado_publico(paquete) is False


def test_vencido_por_fecha_de_salida_aunque_la_vigencia_siga_abierta():
    ayer = date.today() - timedelta(days=1)
    paquete = paquete_completo(departure_date=ayer, return_date=ayer)
    assert vencido(paquete) is True
    assert estado_publico(paquete) is False


def test_proximo_mes_usa_mes_actual():
    referencia = date(2027, 2, 15)
    assert proximo_mes(referencia) == "2027-02"


def test_hash_de_password_no_guarda_texto_plano():
    almacenado = hash_password("una-clave-segura")
    assert almacenado != "una-clave-segura"
    assert almacenado.startswith("pbkdf2_sha256$")
    assert verify_password(almacenado, "una-clave-segura") is True
    assert verify_password(almacenado, "otra-clave") is False
