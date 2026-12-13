from uuid import UUID

from services.api.models import Asset, AssetEntry


def test_product_id_is_generated_as_opaque_uuid():
    first = Asset(name="Kit", sku="KIT-1", category="training_materials", office="Valencia")
    second = Asset(name="Kit", sku="KIT-1", category="training_materials", office="Valencia")

    assert first.product_id
    UUID(first.product_id)
    assert first.product_id != first.name
    assert first.product_id != second.product_id


def test_legacy_telemetry_dimensions_are_nullable():
    asset = Asset(name="Legacy", sku="LEG-1", category="hardware", office="Miami", product_id=None)
    entry = AssetEntry(
        asset_id=1,
        quantity=2,
        supplier="Legacy supplier",
        office="Miami",
        user_uuid="opaque-user",
        supplier_id=None,
        unit_cost=None,
    )

    assert asset.product_id is None
    assert asset.product_category is None
    assert asset.programme_id is None
    assert asset.minimum_stock is None
    assert entry.supplier_id is None
    assert entry.unit_cost is None
