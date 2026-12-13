import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.api.routers.telemetry import router


app = FastAPI()
app.include_router(router)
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
    assert response.json() == {"received": 1}
    assert "Received telemetry batch with 1 events" in caplog.text
    assert "Received telemetry event_type=inbound_order_created" in caplog.text


def test_telemetry_endpoint_accepts_empty_batch():
    response = client.post("/telemetry/events", json={"events": []})

    assert response.status_code == 200
    assert response.json() == {"received": 0}


def test_telemetry_endpoint_rejects_invalid_envelope():
    response = client.post("/telemetry/events", json={"events": [{"event_type": "inbound_order_created"}]})

    assert response.status_code == 422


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