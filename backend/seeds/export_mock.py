"""Genera el JSON del mock del frontend desde el CSV canónico del seed.

Uso (desde la raíz del repo):
    python backend/seeds/export_mock.py

El CSV es la fuente de verdad de la demo. No se edita el JSON a mano.
"""
from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEEDS = ROOT / "backend" / "seeds"
DESTINO = ROOT / "frontend" / "mocks" / "paquetes.json"

EMPRESA_MOCK = {
    "noche-y-dia": "emp-noche-y-dia",
    "pedraza": "emp-pedraza",
    "meridiano": "emp-meridiano",
    "oeste": "emp-oeste",
}
VERIFICADO = "2026-12-10T00:00:00Z"


def _num(valor: str):
    return float(valor) if valor else None


def _int(valor: str):
    return int(valor) if valor else None


def _bool(valor: str) -> bool:
    return valor.strip().lower() in {"1", "true", "si", "sí", "yes"}


def main() -> int:
    hoy = date.today()
    with (SEEDS / "paquetes.csv").open(encoding="utf-8-sig", newline="") as archivo:
        filas = [f for f in csv.DictReader(archivo) if f.get("mock_id")]

    paquetes = []
    for fila in filas:
        vence = date.fromisoformat(fila["vigencia_hasta"])
        salida = date.fromisoformat(fila["departure_date"])
        activo = vence >= hoy and salida >= hoy
        paquetes.append(
            {
                "id": fila["mock_id"],
                "empresa_id": EMPRESA_MOCK[fila["empresa_slug"]],
                "name": fila["name"],
                "destination": fila["destination"],
                "region": fila["region"] or None,
                "country": fila["country"] or None,
                "tipo_paquete": fila["tipo_paquete"],
                "departure_month": salida.month,
                "departure_year": salida.year,
                "departure_date": fila["departure_date"],
                "return_date": fila["return_date"],
                "duration_days": _int(fila["duration_days"]),
                "duration_nights": _int(fila["duration_nights"]),
                "transport": fila["transport"] or None,
                "price": _num(fila["price"]),
                "currency": fila["currency"],
                "price_basis": fila["price_basis"] or "por persona",
                "taxes_fees_note": fila["taxes_fees_note"] or None,
                "hotel": fila["hotel"] or None,
                "meals": fila["meals"] or None,
                "accommodation_type": fila["accommodation_type"] or None,
                "departure_place": fila["departure_place"] or None,
                "financing": fila["financing"] or None,
                "availability": fila["availability"] or None,
                "max_pasajeros": _int(fila["max_pasajeros"]),
                "description": fila["description"] or None,
                "itinerary": fila["itinerary"] or None,
                "services_included": fila["services_included"] or None,
                "services_not_included": fila["services_not_included"] or None,
                "cancellation_conditions": fila["cancellation_conditions"] or None,
                "vigencia_desde": fila["vigencia_desde"],
                "vigencia_hasta": fila["vigencia_hasta"],
                "comision_porcentaje": _num(fila["comision_porcentaje"]),
                "image": fila["image"] or None,
                "images": [x.strip() for x in fila["images"].split("|") if x.strip()],
                "source_url": fila["source_url"],
                "status": "active" if activo else "vencido",
                "featured": _bool(fila["featured"]),
                "discount_verified": _bool(fila["discount_verified"]),
                "last_verified_at": VERIFICADO,
                "created_at": VERIFICADO,
                "updated_at": VERIFICADO,
            }
        )

    DESTINO.write_text(
        json.dumps(paquetes, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"{DESTINO}: {len(paquetes)} paquetes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
