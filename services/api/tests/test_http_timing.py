import logging

from fastapi.testclient import TestClient

from services.api.app import create_app


def test_http_timing_logs_path_status_and_duration_without_query_string(
    tmp_path, monkeypatch, caplog
):
    monkeypatch.setattr("services.api.app.initialize_sqlmodel_engine", lambda: None)
    app = create_app(
        tmp_path / "runtime" / "timing.json",
        seed_incidents_on_startup=False,
    )

    with caplog.at_level(logging.INFO, logger="services.api.app"):
        with TestClient(app, follow_redirects=False) as client:
            response = client.get("/", params={"token": "must-not-be-logged"})

    assert response.status_code == 302
    timing_records = [
        record.getMessage()
        for record in caplog.records
        if record.name == "services.api.app" and "duration_ms=" in record.getMessage()
    ]
    assert len(timing_records) == 1
    assert timing_records[0].startswith("HTTP method=GET path=/ status=302 duration_ms=")
    assert "token" not in timing_records[0]
    assert "must-not-be-logged" not in timing_records[0]
