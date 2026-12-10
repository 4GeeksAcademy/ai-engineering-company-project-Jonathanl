import pytest
from pydantic import ValidationError

from services.api.schemas_inventory import AssetExitRequest


def test_asset_exit_request_accepts_consistent_allocation():
    request = AssetExitRequest(
        asset_id=1,
        quantity=1,
        exit_type="allocation",
        assigned_to="Persona Demo",
        office="Valencia",
    )

    assert request.exit_type == "allocation"


@pytest.mark.parametrize(
    "overrides",
    [
        {"assigned_to": None},
        {"exit_type": "consumption", "assigned_to": "Persona Demo"},
        {"office": "Madrid"},
        {"unexpected": "value"},
    ],
)
def test_asset_exit_request_rejects_invalid_payload(overrides):
    payload = {
        "asset_id": 1,
        "quantity": 1,
        "exit_type": "allocation",
        "assigned_to": "Persona Demo",
        "office": "Valencia",
    }
    payload.update(overrides)

    with pytest.raises(ValidationError):
        AssetExitRequest.model_validate(payload)