"""Seed synthetic inventory data and benchmark inventory GET endpoints locally.

The script accepts only a new SQLite database path. It never uses DATABASE_URL
from the environment, connects to PostgreSQL, or overwrites an existing file.
"""

from __future__ import annotations

import argparse
import math
import os
import statistics
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from fastapi.testclient import TestClient
from sqlmodel import Session, select


CATEGORIES = ("hardware", "peripherals", "office_supplies", "training_materials")
OFFICES = ("Valencia", "Miami")
PRODUCT_NAMES = (
    "Business laptop",
    "Ergonomic mouse",
    "USB-C docking hub",
    "A4 recycled paper",
    "Leadership workbook",
    "Noise-cancelling headset",
    "Portable monitor",
    "Wireless keyboard",
)
DEMO_USER_ID = UUID("00000000-0000-0000-0000-000000000001")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db-path",
        type=Path,
        required=True,
        help="Path to a NEW local SQLite file, e.g. /tmp/nexova-inventory-benchmark.sqlite3",
    )
    parser.add_argument("--assets", type=int, default=200, help="Synthetic assets to create (default: 200)")
    parser.add_argument("--entries", type=int, default=1000, help="Inbound movements (default: 1000)")
    parser.add_argument("--exits", type=int, default=1000, help="Outbound movements (default: 1000)")
    parser.add_argument("--repetitions", type=int, default=15, help="Timed requests per endpoint and stage (default: 15)")
    args = parser.parse_args()

    if not args.db_path.is_absolute():
        parser.error("--db-path debe ser una ruta absoluta local.")
    if args.db_path.suffix.lower() not in {".db", ".sqlite", ".sqlite3"}:
        parser.error("--db-path debe terminar en .db, .sqlite o .sqlite3.")
    if args.db_path.exists():
        parser.error("El archivo ya existe; el script no lo modificará. Elige una ruta SQLite nueva.")
    if min(args.assets, args.entries, args.exits, args.repetitions) < 1:
        parser.error("assets, entries, exits y repetitions deben ser mayores que cero.")
    return args


def create_synthetic_inventory(session: Session, asset_count: int, entry_count: int, exit_count: int) -> None:
    """Insert varied, internally consistent synthetic data into an empty DB."""
    from services.api.models import Asset, AssetEntry, AssetExit

    if session.exec(select(Asset)).first() or session.exec(select(AssetEntry)).first() or session.exec(select(AssetExit)).first():
        raise RuntimeError("La base SQLite no está vacía; no se insertarán datos adicionales.")

    assets = [
        Asset(
            name=f"{PRODUCT_NAMES[index % len(PRODUCT_NAMES)]} model {index % 17 + 1}",
            sku=f"LOAD-{index:06d}",
            category=CATEGORIES[index % len(CATEGORIES)],
            office=OFFICES[index % len(OFFICES)],
        )
        for index in range(asset_count)
    ]
    session.add_all(assets)
    session.commit()
    assets = session.exec(select(Asset).order_by(Asset.id)).all()

    base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
    entries = [
        AssetEntry(
            asset_id=assets[index % asset_count].id,
            quantity=10 + index % 11,
            supplier=f"Synthetic Supplier {index % 23:02d}",
            office=OFFICES[index % len(OFFICES)],
            created_at=base_time + timedelta(hours=index * 7),
            user_uuid=str(DEMO_USER_ID),
        )
        for index in range(entry_count)
    ]
    exits = [
        AssetExit(
            asset_id=assets[index % asset_count].id,
            quantity=1 + index % 3,
            exit_type="allocation" if index % 2 == 0 else "consumption",
            assigned_to=f"Demo Assignee {index % 37:02d}" if index % 2 == 0 else None,
            office=OFFICES[(index + 1) % len(OFFICES)],
            created_at=base_time + timedelta(hours=index * 9 + 3),
            user_uuid=str(DEMO_USER_ID),
        )
        for index in range(exit_count)
    ]
    session.add_all(entries)
    session.add_all(exits)
    session.commit()


def percentile_95(samples_ms: list[float]) -> float:
    ordered = sorted(samples_ms)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


def measure_endpoint(
    client: TestClient,
    path: str,
    repetitions: int,
    *,
    force_cache_miss: bool = False,
) -> tuple[float, float]:
    from services.api.routers.inventory import invalidate_inventory_cache

    def request_once() -> None:
        if force_cache_miss:
            # Invalidation is intentionally outside the timed interval. Every
            # request then executes the endpoint's uncached database path.
            invalidate_inventory_cache()
        response = client.get(path)
        if response.status_code != 200:
            raise RuntimeError(f"GET {path} devolvió HTTP {response.status_code}.")

    for _ in range(2):
        request_once()

    samples_ms: list[float] = []
    for _ in range(repetitions):
        if force_cache_miss:
            invalidate_inventory_cache()
        started = time.perf_counter()
        response = client.get(path)
        samples_ms.append((time.perf_counter() - started) * 1000)
        if response.status_code != 200:
            raise RuntimeError(f"GET {path} devolvió HTTP {response.status_code}.")
    return statistics.median(samples_ms), percentile_95(samples_ms)


def main() -> None:
    args = parse_args()
    db_path = args.db_path.resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        raise SystemExit(f"Refusing to use existing database: {db_path}")
    temp_root = Path(tempfile.gettempdir()).resolve()
    if os.path.commonpath((str(temp_root), str(db_path))) != str(temp_root):
        raise SystemExit(f"La base debe permanecer dentro del directorio temporal {temp_root}.")

    runtime_path = db_path.with_name(f"{db_path.stem}-runtime.json")
    if runtime_path.exists():
        raise SystemExit(f"El archivo auxiliar ya existe; el script no lo modificará: {runtime_path}")

    repo_root = Path(__file__).resolve().parents[1]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    # Explicitly set a local SQLite URL; never inherit a Supabase URL from .env.
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    os.environ["SECRET_KEY"] = "local-inventory-benchmark-only-not-for-production"
    os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "5"

    from services.api.app import create_app
    from services.api.database import get_sqlmodel_engine_instance
    from services.api.routers.inventory import invalidate_inventory_cache
    from services.api.security import get_current_user
    from services.api.user_models import User, UserRole

    app = create_app(
        supplier_db_path=runtime_path,
        seed_incidents_on_startup=False,
    )
    app.dependency_overrides[get_current_user] = lambda: User(
        id=DEMO_USER_ID,
        email="benchmark@example.com",
        hashed_password="not-used-by-this-benchmark",
        is_active=True,
        role=UserRole.ADMIN,
        created_at=datetime.now(timezone.utc),
    )

    endpoints = ("/inventory/products", "/inventory/orders")
    with TestClient(app) as client:
        engine = get_sqlmodel_engine_instance()
        from services.api.models import Asset, AssetEntry, AssetExit

        with Session(engine) as session:
            before_counts = {
            "assets": len(session.exec(select(Asset)).all()),
            "entries": len(session.exec(select(AssetEntry)).all()),
            "exits": len(session.exec(select(AssetExit)).all()),
            }
        if any(before_counts.values()):
            raise RuntimeError("La base SQLite recién creada no está vacía; se cancela el benchmark.")

        before = {
            path: measure_endpoint(client, path, args.repetitions, force_cache_miss=True)
            for path in endpoints
        }
        with Session(engine) as session:
            create_synthetic_inventory(session, args.assets, args.entries, args.exits)
        # Seeding writes directly to the database, outside API mutation handlers.
        # Drop the empty-database entries before measuring the populated read path.
        invalidate_inventory_cache()
        after_cold = {
            path: measure_endpoint(client, path, args.repetitions, force_cache_miss=True)
            for path in endpoints
        }
        after_warm = {
            path: measure_endpoint(client, path, args.repetitions)
            for path in endpoints
        }

        with Session(engine) as session:
            counts = {
                "assets": len(session.exec(select(Asset)).all()),
                "entries": len(session.exec(select(AssetEntry)).all()),
                "exits": len(session.exec(select(AssetExit)).all()),
            }

    print(f"SQLite aislado: {db_path}")
    print(f"Repeticiones cronometradas por endpoint/etapa: {args.repetitions} (más 2 calentamientos)")
    print(f"Filas antes del seed: {before_counts}")
    print(f"Filas después del seed: {counts}")
    print("Latencias HTTP observadas (ms, incluye TestClient y middleware):")
    print("endpoint                         vacío miss med/p95   poblado miss med/p95   poblado hit med/p95")
    for path in endpoints:
        before_median, before_p95 = before[path]
        cold_median, cold_p95 = after_cold[path]
        warm_median, warm_p95 = after_warm[path]
        print(
            f"{path:<32} {before_median:>7.2f}/{before_p95:<7.2f}"
            f" {cold_median:>10.2f}/{cold_p95:<7.2f}"
            f" {warm_median:>10.2f}/{warm_p95:<7.2f}"
        )
    print(
        "Nota: antes/después miss invalida la caché antes de cada muestra; "
        "hit calienta la entrada antes de medir. TestClient/local sintético, "
        "no representa tráfico real ni se conecta a Supabase."
    )


if __name__ == "__main__":
    main()
