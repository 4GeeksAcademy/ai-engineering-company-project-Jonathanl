from datetime import datetime, timezone
from uuid import UUID

from fastapi.testclient import TestClient
from sqlmodel import SQLModel, Session, create_engine

from services.api.app import create_app
from services.api.database import get_db_session
from services.api.models import Asset, AssetEntry
from services.api.routers.inventory import _orders_cache, _products_cache
from services.api.security import get_current_user
from services.api.user_models import User, UserRole


def make_user(user_id: str) -> User:
    return User(
        id=UUID(user_id),
        email=f"{user_id[-1]}@example.com",
        hashed_password="not-used",
        is_active=True,
        role=UserRole.ADMIN,
        created_at=datetime.now(timezone.utc),
    )


def test_inventory_reads_are_user_scoped_and_write_invalidates(tmp_path, monkeypatch):
    monkeypatch.setattr("services.api.app.initialize_sqlmodel_engine", lambda: None)
    engine = create_engine(f"sqlite:///{tmp_path / 'inventory.sqlite3'}")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        asset = Asset(name="Laptop", sku="LAP-1", category="hardware", office="Valencia")
        session.add(asset)
        session.commit()
        session.refresh(asset)
        asset_id = asset.id

    def get_session():
        with Session(engine) as session:
            yield session

    app = create_app(tmp_path / "runtime.json", seed_incidents_on_startup=False)
    app.dependency_overrides[get_db_session] = get_session
    active_user = make_user("00000000-0000-0000-0000-000000000001")
    other_user = make_user("00000000-0000-0000-0000-000000000002")
    app.dependency_overrides[get_current_user] = lambda: active_user
    _products_cache.invalidate()
    _orders_cache.invalidate()

    with TestClient(app) as client:
        first_products = client.get("/inventory/products")
        assert first_products.status_code == 200
        assert first_products.json()[0]["current_stock"] == 0

        # Cache keys include the authenticated user even for globally shared inventory.
        app.dependency_overrides[get_current_user] = lambda: other_user
        other_products = client.get("/inventory/products")
        assert other_products.status_code == 200
        assert other_products.json() == first_products.json()
        assert len(_products_cache._entries) == 2

        app.dependency_overrides[get_current_user] = lambda: active_user
        entry = client.post(
            "/inventory/orders/inbound",
            json={"asset_id": asset_id, "quantity": 7, "supplier": "Local", "office": "Valencia"},
        )
        assert entry.status_code == 201

        refreshed_products = client.get("/inventory/products")
        assert refreshed_products.status_code == 200
        assert refreshed_products.json()[0]["current_stock"] == 7

        orders = client.get("/inventory/orders")
        assert orders.status_code == 200
        assert len(orders.json()) == 1

        # Direct DB writes are not part of supported app flows, but TTL bounds
        # staleness if another process changes the same tables.
        with Session(engine) as session:
            session.add(AssetEntry(
                asset_id=asset_id,
                quantity=2,
                supplier="Second",
                office="Miami",
                user_uuid=str(active_user.id),
            ))
            session.commit()
        still_cached = client.get("/inventory/products").json()
        assert still_cached[0]["current_stock"] == 7


def test_ttl_cache_expires_and_returns_copies(monkeypatch):
    from services.api.cache import TTLCache
    import services.api.cache as cache_module

    now = [100.0]
    monkeypatch.setattr(cache_module, "monotonic", lambda: now[0])
    cache = TTLCache[list[int]](ttl_seconds=5)
    original = [1]
    cache.set("key", original)
    original.append(2)
    cached = cache.get("key")
    assert cached == [1]
    cached.append(3)
    assert cache.get("key") == [1]
    now[0] = 105.0
    assert cache.get("key") is None