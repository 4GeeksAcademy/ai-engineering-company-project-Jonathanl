from datetime import datetime, timezone
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.api.security import get_current_user
from services.api.routers import telemetry as telemetry_router_module
from services.api.routers.telemetry import router
from services.api.user_models import User, UserRole
from services.telemetry import analysis


user = User(
    id=UUID("00000000-0000-4000-8000-000000000099"),
    email="report-test@example.com",
    hashed_password="not-a-real-password-hash",
    is_active=True,
    role=UserRole.USER,
    created_at=datetime(2026, 12, 12, tzinfo=timezone.utc),
)
app = FastAPI()
app.include_router(router)
app.dependency_overrides[get_current_user] = lambda: user
client = TestClient(app)


def test_report_endpoint_returns_aggregates_and_window(monkeypatch):
    captured = {}

    def fake_analyze(start_at, end_at):
        captured["start"] = start_at
        captured["end"] = end_at
        return {"totals": {"events": 2}}

    monkeypatch.setattr(telemetry_router_module, "analyze_telemetry", fake_analyze)
    response = client.get(
        "/telemetry/report",
        params={"start": "2026-12-12T00:00:00Z", "end": "2026-12-13T00:00:00Z"},
    )

    assert response.status_code == 200
    assert response.json() == {"totals": {"events": 2}}
    assert captured["start"] == datetime(2026, 12, 12, tzinfo=timezone.utc)
    assert captured["end"] == datetime(2026, 12, 13, tzinfo=timezone.utc)


def test_report_endpoint_rejects_naive_or_reversed_window(monkeypatch):
    monkeypatch.setattr(telemetry_router_module, "analyze_telemetry", lambda *_: pytest.fail("not called"))

    naive = client.get("/telemetry/report", params={"start": "2026-12-12T00:00:00", "end": "2026-12-13T00:00:00Z"})
    reversed_window = client.get(
        "/telemetry/report",
        params={"start": "2026-12-13T00:00:00Z", "end": "2026-12-12T00:00:00Z"},
    )

    assert naive.status_code == 422
    assert reversed_window.status_code == 422


class FakeResult:
    def mappings(self):
        return self

    def all(self):
        return [
            {
                "event_type": "inbound_order_created", "event_count": 2,
                "inbound_units": 7, "outbound_units": 0,
                "inbound_cost_eur": 123.45, "inbound_cost_usd": 0,
                "avg_latency_ms": 0, "max_latency_ms": 0,
                "login_successes": 0, "login_failures": 0, "frontend_errors": 0,
            },
            {
                "event_type": "api_latency_recorded", "event_count": 2,
                "inbound_units": 0, "outbound_units": 0,
                "inbound_cost_eur": 0, "inbound_cost_usd": 0,
                "avg_latency_ms": 25.5, "max_latency_ms": 40,
                "login_successes": 0, "login_failures": 0, "frontend_errors": 0,
            },
            {
                "event_type": "auth_login_attempted", "event_count": 2,
                "inbound_units": 0, "outbound_units": 0,
                "inbound_cost_eur": 0, "inbound_cost_usd": 0,
                "avg_latency_ms": 0, "max_latency_ms": 0,
                "login_successes": 1, "login_failures": 1, "frontend_errors": 0,
            },
        ]


class FakeConnection:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, *_args, **_kwargs):
        return FakeResult()


class FakeEngine:
    def connect(self):
        return FakeConnection()


def test_analysis_shapes_aggregates_without_exposing_events(monkeypatch):
    monkeypatch.setattr(analysis, "get_sqlmodel_engine_instance", lambda: FakeEngine())
    report = analysis.analyze_telemetry(
        datetime(2026, 12, 12, tzinfo=timezone.utc),
        datetime(2026, 12, 13, tzinfo=timezone.utc),
    )

    assert report["totals"]["events"] == 6
    assert report["totals"]["inbound_orders"] == 2
    assert report["totals"]["inbound_units"] == 7
    assert report["totals"]["inbound_cost_by_currency"] == {"EUR": 123.45, "USD": 0.0}
    assert report["totals"]["avg_api_latency_ms"] == 25.5
    assert report["totals"]["login_attempts"] == 2
    assert report["totals"]["login_failures"] == 1
    assert report["events_by_type"]["inbound_order_created"]["count"] == 2
    assert "user_id" not in str(report)
    assert "event_id" not in str(report)


def test_analysis_rejects_invalid_window():
    with pytest.raises(ValueError, match="timezone"):
        analysis.analyze_telemetry(datetime(2026, 12, 12), datetime(2026, 12, 13, tzinfo=timezone.utc))
