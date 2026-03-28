import pytest

from backend.settings import load_settings


def test_load_settings_rejects_invalid_timeout(monkeypatch):
    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "not-a-number")
    with pytest.raises(ValueError, match="REQUEST_TIMEOUT_SECONDS"):
        load_settings()


def test_load_settings_rejects_non_positive_timeout(monkeypatch):
    monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "0")
    with pytest.raises(ValueError, match="positive finite"):
        load_settings()
