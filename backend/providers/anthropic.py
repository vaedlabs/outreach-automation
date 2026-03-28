from __future__ import annotations

import httpx

from backend.providers.base import GeneratedCopy, ProviderError, parse_json_payload

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"


async def generate_with_anthropic(
    *,
    api_key: str,
    model: str,
    system_prompt: str,
    prompt: str,
    timeout_seconds: float,
) -> GeneratedCopy:
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    payload = {
        "model": model,
        "max_tokens": 1200,
        "system": system_prompt,
        "messages": [{"role": "user", "content": prompt}],
    }
    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        try:
            resp = await client.post(ANTHROPIC_URL, headers=headers, json=payload)
        except httpx.RequestError as exc:
            raise ProviderError(f"Anthropic request failed: {exc}") from exc
    if resp.status_code >= 400:
        raise ProviderError(f"Anthropic HTTP {resp.status_code}: {resp.text[:300]}")

    try:
        data = resp.json()
    except ValueError as exc:
        raise ProviderError(f"Anthropic returned invalid JSON payload: {resp.text[:300]!r}") from exc
    raw = "".join(block.get("text", "") for block in data.get("content", []))
    if not raw.strip():
        raise ProviderError("Anthropic returned empty text content.")
    return parse_json_payload(raw)
