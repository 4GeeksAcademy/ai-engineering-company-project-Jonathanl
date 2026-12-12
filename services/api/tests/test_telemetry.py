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
                    "properties": {"office": "valencia", "product_id": "training-kit-01"},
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