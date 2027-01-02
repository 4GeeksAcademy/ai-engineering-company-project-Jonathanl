import pytest

from services.api import settings


def test_load_settings_reads_dotenv_file(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "SECRET_KEY=test-secret\n"
        "ACCESS_TOKEN_EXPIRE_MINUTES=45\n"
        "RESEND_API_KEY=test-resend-key\n"
        "RESEND_FROM_EMAIL=verified@example.com\n"
        "TELEMETRY_ENDPOINT=https://telemetry.example.test/events\n"
    )
    monkeypatch.setattr(settings, "ENV_FILE", env_file)
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("ACCESS_TOKEN_EXPIRE_MINUTES", raising=False)
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.delenv("RESEND_FROM_EMAIL", raising=False)
    monkeypatch.delenv("KIT_COST_VARIANCE_THRESHOLD_PERCENT", raising=False)

    result = settings.load_settings()

    assert result.secret_key == "test-secret"
    assert result.access_token_expire_minutes == 45
    assert result.resend_api_key == "test-resend-key"
    assert result.resend_from_email == "verified@example.com"
    assert result.telemetry_endpoint == "https://telemetry.example.test/events"
    assert result.kit_cost_variance_threshold_percent is None


def test_load_settings_accepts_explicit_variance_threshold(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "SECRET_KEY=test-secret\n"
        "ACCESS_TOKEN_EXPIRE_MINUTES=45\n"
        "KIT_COST_VARIANCE_THRESHOLD_PERCENT=12.5\n"
    )
    monkeypatch.setattr(settings, "ENV_FILE", env_file)
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("ACCESS_TOKEN_EXPIRE_MINUTES", raising=False)
    monkeypatch.delenv("KIT_COST_VARIANCE_THRESHOLD_PERCENT", raising=False)

    assert settings.load_settings().kit_cost_variance_threshold_percent == 12.5


@pytest.mark.parametrize("value", ["-1", "nan", "inf", "not-a-number"])
def test_load_settings_rejects_invalid_variance_threshold(tmp_path, monkeypatch, value):
    monkeypatch.setattr(settings, "ENV_FILE", tmp_path / "missing.env")
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "45")
    monkeypatch.setenv("KIT_COST_VARIANCE_THRESHOLD_PERCENT", value)

    with pytest.raises(RuntimeError):
        settings.load_settings()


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