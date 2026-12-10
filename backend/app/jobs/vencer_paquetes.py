"""Vencimiento diario de paquetes.

Un paquete publicado deja de ser público cuando:
  * su ``vigencia_hasta`` ya pasó, o
  * su fecha de salida ya pasó.

El job no toca paquetes pausados, borradores ni ya vencidos.

Uso:
    python -m app.jobs.vencer_paquetes
    python -m app.jobs.vencer_paquetes --loop --interval 86400
"""
from __future__ import annotations

import argparse
import time
from datetime import date

from sqlalchemy import or_, update

from app.db.session import SessionLocal
from app.models import Paquete, PaqueteEstado


def vencer_paquetes(db, referencia: date | None = None) -> int:
    """Marca como vencidos los paquetes publicados fuera de fecha."""
    referencia = referencia or date.today()
    resultado = db.execute(
        update(Paquete)
        .where(
            Paquete.status == PaqueteEstado.PUBLICADO,
            Paquete.deleted_at.is_(None),
            or_(
                Paquete.vigencia_hasta < referencia,
                Paquete.departure_date < referencia,
            ),
        )
        .values(status=PaqueteEstado.VENCIDO)
    )
    db.commit()
    return int(resultado.rowcount or 0)


def main() -> int:
    parser = argparse.ArgumentParser(description="Vence paquetes fuera de fecha.")
    parser.add_argument("--loop", action="store_true", help="Ejecutar en bucle.")
    parser.add_argument(
        "--interval",
        type=int,
        default=86400,
        help="Segundos entre ejecuciones en modo --loop (default: 86400).",
    )
    args = parser.parse_args()

    while True:
        with SessionLocal() as db:
            cantidad = vencer_paquetes(db)
        print(f"Paquetes vencidos: {cantidad}", flush=True)
        if not args.loop:
            return 0
        time.sleep(max(60, args.interval))


if __name__ == "__main__":
    raise SystemExit(main())
