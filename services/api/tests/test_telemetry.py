import logging
from datetime import datetime, timezone
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from services.api.security import get_current_user
from services.api.routers.telemetry import router
from services.api import telemetry_service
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
persist_telemetry_events_impl = telemetry_service.persist_telemetry_events


@pytest.fixture(autouse=True)
def mock_telemetry_persistence(monkeypatch):
    persisted_batches = []
    monkeypatch.setattr(
        telemetry_service,
        "persist_telemetry_events",
        lambda events: persisted_batches.append(list(events)),
    )
    return persisted_batches


def test_telemetry_endpoint_accepts_valid_batch_and_returns_counts(caplog, mock_telemetry_persistence):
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
    assert body["stored"] == 1
    assert body["rejected"] == 0
    assert len(mock_telemetry_persistence) == 1
    assert mock_telemetry_persistence[0][0].user_id == str(authenticated_user.id)
    assert "Received telemetry batch with 1 events" in caplog.text
    assert "Accepted telemetry event_type=inbound_order_created" in caplog.text


def test_telemetry_uses_authenticated_user_instead_of_payload_user_id(mock_telemetry_persistence):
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
    stored_event = mock_telemetry_persistence[0][0]
    assert stored_event.user_id == str(authenticated_user.id)
    assert stored_event.user_id != event["user_id"]


def test_telemetry_endpoint_accepts_empty_batch():
    response = client.post("/telemetry/events", json={"events": []})

    assert response.status_code == 200
    assert response.json() == {"received": 0, "stored": 0, "rejected": 0}


def test_telemetry_mixed_batch_persists_valid_events_in_one_bulk_call(mock_telemetry_persistence):
    valid_event = {
        "event_id": "00000000-0000-4000-8000-000000000020",
        "timestamp": "2026-12-12T10:30:00Z",
        "session_id": None,
        "user_id": None,
        "event_type": "backoffice_section_viewed",
        "schemaVersion": "1.0.0",
        "requestId": None,
        "properties": {"section": "inventory"},
    }
    invalid_event = {**valid_event, "event_id": "not-a-uuid"}

    response = client.post("/telemetry/events", json={"events": [valid_event, invalid_event]})

    assert response.status_code == 200
    assert response.json() == {"received": 2, "stored": 1, "rejected": 1}
    assert len(mock_telemetry_persistence) == 1
    assert len(mock_telemetry_persistence[0]) == 1
    assert mock_telemetry_persistence[0][0].event_id == UUID(valid_event["event_id"])


def test_telemetry_persistence_maps_properties_to_tags_in_single_bulk_execute(monkeypatch):
    from contextlib import nullcontext

    event = TelemetryEvent.model_validate({
        "event_id": "00000000-0000-4000-8000-000000000021",
        "timestamp": "2026-12-12T10:30:00Z",
        "session_id": "session-1",
        "user_id": str(authenticated_user.id),
        "event_type": "backoffice_section_viewed",
        "schemaVersion": "1.0.0",
        "requestId": "request-1",
        "properties": {"section": "inventory"},
    })
    executions = []

    class FakeConnection:
        def execute(self, statement, rows):
            executions.append((statement, rows))

    class FakeEngine:
        def begin(self):
            return nullcontext(FakeConnection())

    monkeypatch.setattr(telemetry_service, "get_sqlmodel_engine_instance", lambda: FakeEngine())

    persist_telemetry_events_impl([event])

    assert len(executions) == 1
    statement, rows = executions[0]
    assert "INSERT INTO telemetry_events" in str(statement)
    assert len(rows) == 1
    assert rows[0]["event_id"] == str(event.event_id)
    assert rows[0]["timestamp"] == event.timestamp
    assert rows[0]["event_type"] == event.event_type
    assert rows[0]["schema_version"] == event.schemaVersion
    assert rows[0]["request_id"] == event.requestId
    assert rows[0]["tags"] == '{"section":"inventory"}'


def test_telemetry_endpoint_rejects_invalid_event_individually():
    response = client.post("/telemetry/events", json={"events": [{"event_type": "inbound_order_created"}]})

    assert response.status_code == 200
    assert response.json() == {"received": 1, "stored": 0, "rejected": 1}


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

    assert response.status_code == 200
    assert response.json() == {"received": 1, "stored": 0, "rejected": 1}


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
    assert response.json()["stored"] == 1
    assert response.json()["rejected"] == 0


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

    assert response.status_code == 200
    assert response.json()["rejected"] == 1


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
    assert response.status_code == 200
    assert response.json()["rejected"] == 1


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
    assert response.status_code == 200
    assert response.json()["rejected"] == 1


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
    assert response.status_code == 200
    assert response.json()["rejected"] == 1
    event["properties"]["unit_cost"] = 1
    event["timestamp"] = "2026-12-12T10:30:00"
    response = client.post("/telemetry/events", json={"events": [event]})
    assert response.status_code == 200
    assert response.json()["rejected"] == 1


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
    assert response.json()["stored"] == 1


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

    assert response.status_code == 200
    assert response.json()["rejected"] == 1