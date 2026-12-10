"""Integridad del dataset real y de su espejo para el frontend."""
import csv
import json
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSV_PAQUETES = ROOT / "backend" / "seeds" / "paquetes.csv"
CSV_EMPRESAS = ROOT / "backend" / "seeds" / "empresas.csv"
MOCK_PAQUETES = ROOT / "frontend" / "mocks" / "paquetes.json"

DOMINIOS = (
    "https://nocheydiaturismo.com/",
    "https://pedraza.com.ar/",
    "https://www.meridianoturismo.com.ar/",
    "https://www.oesteviajes.com/",
)


def leer_csv(ruta: Path) -> list[dict[str, str]]:
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        return [fila for fila in csv.DictReader(archivo) if fila.get("mock_id") or fila.get("slug")]


def test_dataset_tiene_doce_ofertas_reales_y_equilibradas():
    paquetes = leer_csv(CSV_PAQUETES)
    assert len(paquetes) == 12

    destinos = Counter(p["destination"] for p in paquetes)
    agencias = Counter(p["empresa_slug"] for p in paquetes)
    assert destinos == {
        "Bariloche": 4,
        "Mendoza": 4,
        "Villa Carlos Paz": 4,
    }
    assert set(agencias.values()) == {3}
    assert set(agencias) == {"noche-y-dia", "pedraza", "meridiano", "oeste"}


def test_todas_las_ofertas_tienen_fuente_y_campos_de_publicacion():
    paquetes = leer_csv(CSV_PAQUETES)
    obligatorios = (
        "name",
        "destination",
        "tipo_paquete",
        "departure_date",
        "return_date",
        "duration_days",
        "price",
        "currency",
        "availability",
        "services_included",
        "services_not_included",
        "cancellation_conditions",
        "vigencia_desde",
        "vigencia_hasta",
        "habilitacion_numero",
        "source_url",
    )
    for fila in paquetes:
        assert all(fila[campo].strip() for campo in obligatorios), fila["mock_id"]
        assert fila["source_url"].startswith(DOMINIOS), fila["source_url"]
        assert float(fila["price"]) > 0
        assert date.fromisoformat(fila["return_date"]) >= date.fromisoformat(fila["departure_date"])
        assert date.fromisoformat(fila["vigencia_hasta"]) >= date.fromisoformat(fila["vigencia_desde"])


def test_empresas_tienen_sitio_y_habilitacion_publicada():
    empresas = leer_csv(CSV_EMPRESAS)
    assert len(empresas) == 4
    for fila in empresas:
        assert fila["website"].startswith(DOMINIOS)
        assert fila["habilitacion_numero"].strip()


def test_mock_es_espejo_del_csv_y_conserva_la_fuente():
    paquetes = leer_csv(CSV_PAQUETES)
    mock = json.loads(MOCK_PAQUETES.read_text(encoding="utf-8"))
    assert len(mock) == len(paquetes) == 12
    assert {p["mock_id"] for p in paquetes} == {p["id"] for p in mock}
    assert {p["source_url"] for p in paquetes} == {p["source_url"] for p in mock}
    assert all(p["status"] in {"active", "vencido"} for p in mock)
    assert not any("Llao Llao" in (p.get("hotel") or "") for p in mock)
    assert not any(p["id"] in {"paq-brc-1", "paq-mdz-1", "paq-vcp-1"} for p in mock)
