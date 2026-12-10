from fastapi.testclient import TestClient

from services.api import app as app_module
from services.api.app import create_app


def event_payload(**overrides):
    event = {
        "event_id": "a08d0d9f-90ee-4f7b-8d9a-0642d1f1284e",
        "timestamp": "2026-12-10T12:00:00Z",
        "session_id": "sess-demo-001",
        "user_id": "user-demo-042",
        "event_type": "inbound_order_created",
        "schemaVersion": "1.0.0",
        "requestId": "req-demo-7c12",
        "properties": {"office": "valencia", "quantity": 12},
    }
    event.update(overrides)
    return event


def test_telemetry_stub_accepts_batch_logs_types_and_returns_count(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(app_module, "initialize_sqlmodel_engine", lambda: None)
    app = create_app(tmp_path / "runtime" / "suppliers.json", seed_incidents_on_startup=False)

    with TestClient(app) as client:
        response = client.post(
            "/telemetry/events",
            json={"events": [event_payload(), event_payload(event_type="pageview")]},
        )

    assert response.status_code == 200
    assert response.json() == {"received": 2}
    assert "count=2" in caplog.text
    assert "inbound_order_created" in caplog.text
    assert "pageview" in caplog.text


def test_telemetry_stub_validates_envelope_and_batch_shape(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "initialize_sqlmodel_engine", lambda: None)
    app = create_app(tmp_path / "runtime" / "suppliers.json", seed_incidents_on_startup=False)

    with TestClient(app) as client:
        invalid_event = event_payload()
        del invalid_event["requestId"]
        missing_field = client.post("/telemetry/events", json={"events": [invalid_event]})
        wrong_shape = client.post("/telemetry/events", json={"event": event_payload()})

    assert missing_field.status_code == 422
    assert wrong_shape.status_code == 422