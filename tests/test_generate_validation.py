import pytest
from fastapi.testclient import TestClient

import backend.main as main_mod
from backend.providers.base import GeneratedCopy, ProviderError


@pytest.fixture()
def client():
    return TestClient(main_mod.app)


def base_payload():
    return {
        "profile": {"name": "Vaed", "website": "vaedlabs.com", "email": "hello@vaedlabs.com"},
        "outreach": {"company": "Acme", "product": "Widget", "usecase": "Real use."},
        "tone": "direct",
        "angles": [],
        "channel": "email",
        "goal": "acquire",
        "ask_type": "product",
        "reference_links": [],
        "enrichment_mode": "off",
    }


def test_goal_acquire_requires_ask_type(client):
    payload = base_payload()
    payload["ask_type"] = None
    res = client.post("/api/generate", json=payload)
    assert res.status_code == 400


def test_profile_name_required(client):
    payload = base_payload()
    payload["profile"]["name"] = "   "
    res = client.post("/api/generate", json=payload)
    assert res.status_code == 400
    assert "Profile name is required" in str(res.json().get("detail"))


def test_goal_acquire_other_requires_ask_type_other(client):
    payload = base_payload()
    payload["ask_type"] = "other"
    payload["ask_type_other"] = "   "
    res = client.post("/api/generate", json=payload)
    assert res.status_code == 400
    assert "ask_type_other is required" in str(res.json().get("detail"))


def test_goal_build_public_proof_allows_no_ask_type(client):
    payload = base_payload()
    payload["goal"] = "build_public_proof"
    payload["ask_type"] = None
    res = client.post("/api/generate", json=payload)
    # Validation must pass (not 400); with or without API keys we get 200 or 502
    assert res.status_code in (200, 502)
    assert res.status_code != 400


def test_no_providers_configured_returns_503(client, monkeypatch):
    monkeypatch.setattr(main_mod.settings, "provider_preference", [])
    monkeypatch.setattr(main_mod.settings, "anthropic_api_key", "")
    monkeypatch.setattr(main_mod.settings, "openai_api_key", "")
    monkeypatch.setattr(main_mod.settings, "gemini_api_key", "")
    monkeypatch.setattr(main_mod.settings, "ollama_model", "")

    payload = base_payload()
    res = client.post("/api/generate", json=payload)
    assert res.status_code == 503
    assert "No providers configured" in str(res.json().get("detail"))


def test_non_email_subject_is_cleared(client, monkeypatch):
    async def fake_generate_with_provider(provider, *, system_prompt, user_prompt):  # noqa: ANN001
        return GeneratedCopy(subject="Should disappear", body="Short body")

    monkeypatch.setattr(main_mod.settings, "provider_preference", ["openai"])
    monkeypatch.setattr(main_mod.settings, "openai_api_key", "x")
    monkeypatch.setattr(main_mod.settings, "ollama_model", "")
    monkeypatch.setattr(main_mod, "_generate_with_provider", fake_generate_with_provider)

    payload = base_payload()
    payload["channel"] = "x_dm"
    payload["goal"] = "build_public_proof"
    payload["ask_type"] = None
    res = client.post("/api/generate", json=payload)
    assert res.status_code == 200
    assert res.json()["subject"] is None


def test_email_requires_non_empty_subject(client, monkeypatch):
    async def fake_generate_with_provider(provider, *, system_prompt, user_prompt):  # noqa: ANN001
        return GeneratedCopy(subject=None, body="Body")

    monkeypatch.setattr(main_mod.settings, "provider_preference", ["openai"])
    monkeypatch.setattr(main_mod.settings, "openai_api_key", "x")
    monkeypatch.setattr(main_mod.settings, "ollama_model", "")
    monkeypatch.setattr(main_mod, "_generate_with_provider", fake_generate_with_provider)

    payload = base_payload()
    res = client.post("/api/generate", json=payload)
    assert res.status_code == 502
    detail = res.json()["detail"]
    assert detail["message"] == "All providers failed."
    assert "non-empty subject" in detail["errors"][0]["error"]


def test_x_post_length_limit_enforced(client, monkeypatch):
    async def fake_generate_with_provider(provider, *, system_prompt, user_prompt):  # noqa: ANN001
        return GeneratedCopy(subject=None, body="x" * 281)

    monkeypatch.setattr(main_mod.settings, "provider_preference", ["openai"])
    monkeypatch.setattr(main_mod.settings, "openai_api_key", "x")
    monkeypatch.setattr(main_mod.settings, "ollama_model", "")
    monkeypatch.setattr(main_mod, "_generate_with_provider", fake_generate_with_provider)

    payload = base_payload()
    payload["channel"] = "x_post"
    payload["goal"] = "build_public_proof"
    payload["ask_type"] = None
    res = client.post("/api/generate", json=payload)
    assert res.status_code == 502
    detail = res.json()["detail"]
    assert detail["message"] == "All providers failed."
    assert "280 characters" in detail["errors"][0]["error"]


def test_all_enabled_providers_fail_returns_502_shape(client, monkeypatch):
    async def fake_generate_with_provider(provider, *, system_prompt, user_prompt):  # noqa: ANN001
        raise ProviderError(f"{provider} exploded")

    monkeypatch.setattr(main_mod.settings, "provider_preference", ["openai", "gemini"])
    monkeypatch.setattr(main_mod.settings, "openai_api_key", "x")
    monkeypatch.setattr(main_mod.settings, "gemini_api_key", "y")
    monkeypatch.setattr(main_mod.settings, "ollama_model", "")
    monkeypatch.setattr(main_mod, "_generate_with_provider", fake_generate_with_provider)

    payload = base_payload()
    res = client.post("/api/generate", json=payload)
    assert res.status_code == 502
    detail = res.json()["detail"]
    assert detail["message"] == "All providers failed."
    assert len(detail["errors"]) == 2
    assert {item["provider"] for item in detail["errors"]} == {"openai", "gemini"}

