
from pydantic import ValidationError
import pytest

from app.config import Settings


def test_settings_load_valid_configuration():
    settings = Settings(
        GEMINI_API_KEY="test-api-key",
        GEMINI_MODEL="gemini-3.5-flash-lite",
    )

    assert settings.gemini_api_key.get_secret_value() == "test-api-key"
    assert settings.gemini_model == "gemini-3.5-flash-lite"
    assert settings.gemini_timeout == 20.0


def test_settings_reject_missing_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
        
def test_settings_reject_invalid_timeout():
    with pytest.raises(ValidationError):
        Settings(
            GEMINI_API_KEY="test-api-key",
            gemini_timeout=0,
        )
