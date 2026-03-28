from __future__ import annotations

import httpx

from backend.providers.base import GeneratedCopy, ProviderError, parse_json_payload

OPENAI_URL = "https://api.openai.com/v1/responses"


async def generate_with_openai(
    *,
    api_key: str,
    model: str,
    system_prompt: str,
    prompt: str,
    timeout_seconds: float,
) -> GeneratedCopy:
    headers = {"authorization": f"Bearer {api_key}", "content-type": "application/json"}
    payload = {
        "model": model,
        "input": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "store": False,
        "text": {
            "format": {
                "type": "json_schema",
                "name": "outreach_output",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "subject": {"type": ["string", "null"]},
                        "body": {"type": "string"},
                    },
                    "required": ["subject", "body"],
                    "additionalProperties": False,
                },
            }
        },
        "temperature": 0.7,
    }
    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        try:
            resp = await client.post(OPENAI_URL, headers=headers, json=payload)
        except httpx.RequestError as exc:
            raise ProviderError(f"OpenAI request failed: {exc}") from exc
    if resp.status_code >= 400:
        raise ProviderError(f"OpenAI HTTP {resp.status_code}: {resp.text[:300]}")

    try:
        data = resp.json()
    except ValueError as exc:
        raise ProviderError(f"OpenAI returned invalid JSON payload: {resp.text[:300]!r}") from exc
    raw = ""
    output_blocks = data.get("output") or []
    for item in output_blocks:
        for content in item.get("content") or []:
            if content.get("type") == "output_text" and content.get("text"):
                raw += content["text"]
    if not raw.strip():
        raise ProviderError("OpenAI returned no output_text content.")
    return parse_json_payload(raw)
