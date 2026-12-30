import logging
from datetime import datetime, timezone
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from services.api.security import get_current_user
from services.api.routers.telemetry import router
from services.api.telemetry_service import TelemetryEvent
from services.api.user_models import User, UserRole


app = FastAPI()
app.include_router(router)
authenticated_user = User(
    id=UUID("00000000-0000-4000-8000-000000000099"),
    email="telemetry-test@example.com",
    hashed_password="not-a-real-password-hash",
    is_active=True,
    role=UserRole.USER,
    created_at=datetime(2026, 12, 12, tzinfo=timezone.utc),
)
app.dependency_overrides[get_current_user] = lambda: authenticated_user
client = TestClient(app)


def test_telemetry_endpoint_accepts_valid_batch_and_returns_count(caplog):
    caplog.set_level(logging.INFO)
    response = client.post(
        "/telemetry/events",
        json={
            "events": [
                {
                    "event_id": "00000000-0000-4000-8000-000000000001",
                    "timestamp": "2026-12-12T10:30:00Z",
                    "session_id": None,
                    "user_id": None,
                    "event_type": "inbound_order_created",
                    "schemaVersion": "1.0.0",
                    "requestId": None,
                    "properties": {
                        "office": "valencia", "product_id": "training-kit-01",
                        "product_category": "training_kit", "programme_id": "onboarding",
                        "quantity": 2, "currency": "EUR", "order_id": "entry-1",
                        "supplier_id": "00000000-0000-4000-8000-000000000002",
                        "unit_cost": 10.5, "total_cost": 21,
                    },
                }
            ]
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["received"] == 1
    assert body["events"][0]["user_id"] == str(authenticated_user.id)
    assert body["events"][0]["event_type"] == "inbound_order_created"
    assert "Received telemetry batch with 1 events" in caplog.text
    assert "Received telemetry event_type=inbound_order_created" in caplog.text


def test_telemetry_uses_authenticated_user_instead_of_payload_user_id(caplog):
    caplog.set_level(logging.INFO)
    event = {
        "event_id": "00000000-0000-4000-8000-000000000008",
        "timestamp": "2026-12-12T10:30:00Z", "session_id": None,
        "user_id": "00000000-0000-4000-8000-000000000001",
        "event_type": "inbound_order_created", "schemaVersion": "1.0.0", "requestId": None,
        "properties": {
            "office": "valencia", "product_id": "p1", "product_category": "training_kit",
            "programme_id": "onboarding", "quantity": 1, "currency": "EUR", "order_id": "o1",
            "supplier_id": "s1", "unit_cost": 1, "total_cost": 1,
        },
    }
    response = client.post("/telemetry/events", json={"events": [event]})

    assert response.status_code == 200
    returned_event = response.json()["events"][0]
    assert returned_event["user_id"] == str(authenticated_user.id)
    assert returned_event["user_id"] != event["user_id"]
    assert "00000000-0000-4000-8000-000000000001" not in caplog.text


def test_telemetry_endpoint_accepts_empty_batch():
    response = client.post("/telemetry/events", json={"events": []})

    assert response.status_code == 200
    assert response.json() == {"received": 0, "events": []}


def test_telemetry_endpoint_rejects_invalid_envelope():
    response = client.post("/telemetry/events", json={"events": [{"event_type": "inbound_order_created"}]})

    assert response.status_code == 422


def test_telemetry_rejects_unknown_event_type():
    event = {
        "event_id": "00000000-0000-4000-8000-000000000010",
        "timestamp": "2026-12-12T10:30:00Z",
        "session_id": "session-1",
        "user_id": None,
        "event_type": "unapproved_event",
        "schemaVersion": "1.0.0",
        "requestId": None,
        "properties": {"anything": "goes"},
    }

    response = client.post("/telemetry/events", json={"events": [event]})

    assert response.status_code == 422


def test_telemetry_accepts_backoffice_technical_event():
    event = {
        "event_id": "00000000-0000-4000-8000-000000000011",
        "timestamp": "2026-12-12T10:30:00Z",
        "session_id": "session-1",
        "user_id": None,
        "event_type": "api_latency_recorded",
        "schemaVersion": "1.0.0",
        "requestId": "request-1",
        "properties": {
            "route_group": "inventory",
            "method": "GET",
            "status_class": "2xx",
            "duration_ms": 12.5,
        },
    }

    response = client.post("/telemetry/events", json={"events": [event]})

    assert response.status_code == 200
    assert response.json()["received"] == 1
    assert response.json()["events"][0]["event_type"] == "api_latency_recorded"


def test_telemetry_rejects_personal_data_outside_allowlist():
    event = {
        "event_id": "00000000-0000-4000-8000-000000000012",
        "timestamp": "2026-12-12T10:30:00Z",
        "session_id": None,
        "user_id": None,
        "event_type": "auth_login_attempted",
        "schemaVersion": "1.0.0",
        "requestId": None,
        "properties": {
            "result": "success",
            "reason_code": "authenticated",
            "email": "person@example.test",
        },
    }

    response = client.post("/telemetry/events", json={"events": [event]})

    assert response.status_code == 422


def test_telemetry_event_model_is_exported_from_canonical_service():
    event = {
        "event_id": "00000000-0000-4000-8000-000000000013",
        "timestamp": "2026-12-12T10:30:00Z",
        "session_id": None,
        "user_id": None,
        "event_type": "backoffice_section_viewed",
        "schemaVersion": "1.0.0",
        "requestId": None,
        "properties": {"section": "reports"},
    }

    assert TelemetryEvent.model_validate(event).event_type == "backoffice_section_viewed"
    with pytest.raises(ValidationError):
        TelemetryEvent.model_validate({**event, "properties": {"section": "reports", "email": "x@example.test"}})


def test_telemetry_rejects_unknown_properties_and_wrong_currency():
    event = {
        "event_id": "00000000-0000-4000-8000-000000000003",
        "timestamp": "2026-12-12T10:30:00Z", "session_id": None, "user_id": None,
        "event_type": "outbound_order_created", "schemaVersion": "1.0.0",
        "requestId": None,
        "properties": {
            "office": "valencia", "product_id": "p1", "product_category": "training_kit",
            "programme_id": "onboarding", "quantity": 1, "currency": "USD",
            "order_id": "o1", "delivery_type": "allocation", "assigned_to": "private",
        },
    }
    response = client.post("/telemetry/events", json={"events": [event]})
    assert response.status_code == 422


def test_telemetry_rejects_threshold_without_downward_crossing():
    event = {
        "event_id": "00000000-0000-4000-8000-000000000004",
        "timestamp": "2026-12-12T10:30:00Z", "session_id": None, "user_id": None,
        "event_type": "stock_threshold_triggered", "schemaVersion": "1.0.0",
        "requestId": None,
        "properties": {
            "office": "miami", "product_id": "p1", "product_category": "certification",
            "programme_id": "training", "quantity": 8, "currency": "USD",
            "stock_before": 7, "minimum_stock": 5, "triggering_order_id": "o2",
        },
    }
    response = client.post("/telemetry/events", json={"events": [event]})
    assert response.status_code == 422


def test_telemetry_rejects_nonfinite_cost_and_naive_timestamp():
    event = {
        "event_id": "00000000-0000-4000-8000-000000000005",
        "timestamp": "2026-12-12T10:30:00Z", "session_id": None, "user_id": None,
        "event_type": "inbound_order_created", "schemaVersion": "1.0.0", "requestId": None,
        "properties": {
            "office": "valencia", "product_id": "p1", "product_category": "training_kit",
            "programme_id": "onboarding", "quantity": 1, "currency": "EUR", "order_id": "o1",
            "supplier_id": "s1", "unit_cost": 1, "total_cost": 1,
        },
    }
    event["properties"]["unit_cost"] = "Infinity"
    response = client.post("/telemetry/events", json={"events": [event]})
    assert response.status_code == 422
    event["properties"]["unit_cost"] = 1
    event["timestamp"] = "2026-12-12T10:30:00"
    response = client.post("/telemetry/events", json={"events": [event]})
    assert response.status_code == 422


def test_telemetry_accepts_valid_kit_cost_variance():
    response = client.post(
        "/telemetry/events",
        json={
            "events": [{
                "event_id": "00000000-0000-4000-8000-000000000006",
                "timestamp": "2026-12-12T10:30:00Z",
                "session_id": "session-1",
                "user_id": None,
                "event_type": "kit_cost_variance_detected",
                "schemaVersion": "1.0.0",
                "requestId": "request-1",
                "properties": {
                    "office": "valencia", "product_id": "p1",
                    "product_category": "training_kit", "programme_id": "programme-1",
                    "quantity": 2, "currency": "EUR", "order_id": "entry-2",
                    "supplier_id": "opaque-supplier-id", "unit_cost": 12,
                    "historical_unit_cost": 10, "variance_percent": 20,
                    "threshold_percent": 10,
                },
            }]
        },
    )

    assert response.status_code == 200
    assert response.json()["received"] == 1
    assert response.json()["events"][0]["user_id"] == str(authenticated_user.id)


def test_telemetry_rejects_kit_cost_variance_without_exceeding_threshold():
    event = {
        "event_id": "00000000-0000-4000-8000-000000000007",
        "timestamp": "2026-12-12T10:30:00Z", "session_id": None, "user_id": None,
        "event_type": "kit_cost_variance_detected", "schemaVersion": "1.0.0",
        "requestId": None,
        "properties": {
            "office": "valencia", "product_id": "p1",
            "product_category": "training_kit", "programme_id": "programme-1",
            "quantity": 1, "currency": "EUR", "order_id": "entry-3",
            "supplier_id": "opaque-supplier-id", "unit_cost": 10.5,
            "historical_unit_cost": 10, "variance_percent": 5,
            "threshold_percent": 10,
        },
    }

    response = client.post("/telemetry/events", json={"events": [event]})

    assert response.status_code == 422