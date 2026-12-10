import pytest

from services.api import settings


def test_load_settings_reads_dotenv_file(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "SECRET_KEY=test-secret\n"
        "ACCESS_TOKEN_EXPIRE_MINUTES=45\n"
        "RESEND_API_KEY=test-resend-key\n"
        "RESEND_FROM_EMAIL=verified@example.com\n"
        "TELEMETRY_ENDPOINT=http://localhost:8000/telemetry/events\n"
    )
    monkeypatch.setattr(settings, "ENV_FILE", env_file)
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("ACCESS_TOKEN_EXPIRE_MINUTES", raising=False)
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.delenv("RESEND_FROM_EMAIL", raising=False)
    monkeypatch.delenv("TELEMETRY_ENDPOINT", raising=False)

    result = settings.load_settings()

    assert result.secret_key == "test-secret"
    assert result.access_token_expire_minutes == 45
    assert result.resend_api_key == "test-resend-key"
    assert result.resend_from_email == "verified@example.com"
    assert result.telemetry_endpoint == "http://localhost:8000/telemetry/events"


@pytest.mark.parametrize(
    "environment",
    [
        {},
        {"SECRET_KEY": "test-secret"},
        {"ACCESS_TOKEN_EXPIRE_MINUTES": "45"},
        {"SECRET_KEY": "test-secret", "ACCESS_TOKEN_EXPIRE_MINUTES": "0"},
        {"SECRET_KEY": "test-secret", "ACCESS_TOKEN_EXPIRE_MINUTES": "invalid"},
    ],
)
def test_load_settings_rejects_missing_or_invalid_values(tmp_path, monkeypatch, environment):
    monkeypatch.setattr(settings, "ENV_FILE", tmp_path / "missing.env")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("ACCESS_TOKEN_EXPIRE_MINUTES", raising=False)
    for key, value in environment.items():
        monkeypatch.setenv(key, value)

    with pytest.raises(RuntimeError):
        settings.load_settings()