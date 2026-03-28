import pytest

from backend.providers import gemini, ollama, openai
from backend.providers.base import ProviderError


class _FakeResponse:
    def __init__(self, status_code=200, text="", payload=None):
        self.status_code = status_code
        self.text = text
        self._payload = payload or {}

    def json(self):
        return self._payload


class _FakeClient:
    def __init__(self, response=None, error=None):
        self._response = response
        self._error = error

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, *args, **kwargs):  # noqa: ANN002, ANN003
        if self._error:
            raise self._error
        return self._response


@pytest.mark.asyncio
async def test_openai_request_errors_are_wrapped(monkeypatch):
    error = openai.httpx.RequestError("boom")
    monkeypatch.setattr(openai.httpx, "AsyncClient", lambda timeout: _FakeClient(error=error))

    with pytest.raises(ProviderError, match="OpenAI request failed"):
        await openai.generate_with_openai(
            api_key="x",
            model="gpt-4.1",
            system_prompt="sys",
            prompt="user",
            timeout_seconds=5,
        )


@pytest.mark.asyncio
async def test_gemini_block_reason_is_explicit(monkeypatch):
    response = _FakeResponse(payload={"promptFeedback": {"blockReason": "SAFETY"}})
    monkeypatch.setattr(gemini.httpx, "AsyncClient", lambda timeout: _FakeClient(response=response))

    with pytest.raises(ProviderError, match="Gemini blocked prompt"):
        await gemini.generate_with_gemini(
            api_key="x",
            model="gemini-2.5-pro",
            system_prompt="sys",
            prompt="user",
            timeout_seconds=5,
        )


@pytest.mark.asyncio
async def test_ollama_empty_content_is_rejected(monkeypatch):
    response = _FakeResponse(payload={"choices": [{"message": {"content": "   "}}]})
    monkeypatch.setattr(ollama.httpx, "AsyncClient", lambda timeout: _FakeClient(response=response))

    with pytest.raises(ProviderError, match="empty text content"):
        await ollama.generate_with_ollama(
            base_url="http://localhost:11434",
            model="llama3.1:8b",
            system_prompt="sys",
            prompt="user",
            timeout_seconds=5,
        )
