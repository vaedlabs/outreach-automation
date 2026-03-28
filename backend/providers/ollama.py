from __future__ import annotations

import httpx

from backend.providers.base import GeneratedCopy, ProviderError, parse_json_payload

OLLAMA_TIMEOUT_MULTIPLIER = 4


async def generate_with_ollama(
    *,
    base_url: str,
    model: str,
    system_prompt: str,
    prompt: str,
    timeout_seconds: float,
) -> GeneratedCopy:
    url = f"{base_url.rstrip('/')}/v1/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.7,
        "response_format": {"type": "json_object"},
    }
    ollama_timeout = timeout_seconds * OLLAMA_TIMEOUT_MULTIPLIER
    async with httpx.AsyncClient(timeout=ollama_timeout) as client:
        try:
            resp = await client.post(url, json=payload)
        except httpx.TimeoutException as exc:
            raise ProviderError(
                f"Ollama timed out after {ollama_timeout:.0f}s ({base_url}): {exc}"
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderError(f"Ollama request failed ({base_url}): {exc}") from exc
    if resp.status_code >= 400:
        raise ProviderError(f"Ollama HTTP {resp.status_code}: {resp.text[:300]}")

    try:
        data = resp.json()
    except ValueError as exc:
        raise ProviderError(f"Ollama returned invalid JSON payload: {resp.text[:300]!r}") from exc
    choices = data.get("choices") or []
    if not choices:
        raise ProviderError("Ollama returned no choices.")
    raw = choices[0].get("message", {}).get("content", "")
    if not raw.strip():
        raise ProviderError("Ollama returned empty text content.")
    return parse_json_payload(raw)
