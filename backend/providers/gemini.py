from __future__ import annotations

import httpx

from backend.providers.base import GeneratedCopy, ProviderError, parse_json_payload


async def generate_with_gemini(
    *,
    api_key: str,
    model: str,
    system_prompt: str,
    prompt: str,
    timeout_seconds: float,
) -> GeneratedCopy:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
        f":generateContent?key={api_key}"
    )
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.7,
            "responseMimeType": "application/json",
            "responseJsonSchema": {
                "type": "object",
                "properties": {
                    "subject": {"type": ["string", "null"]},
                    "body": {"type": "string"},
                },
                "required": ["body"],
                "additionalProperties": False,
            },
        },
    }
    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        try:
            resp = await client.post(url, json=payload)
        except httpx.RequestError as exc:
            raise ProviderError(f"Gemini request failed: {exc}") from exc
    if resp.status_code >= 400:
        raise ProviderError(f"Gemini HTTP {resp.status_code}: {resp.text[:300]}")

    try:
        data = resp.json()
    except ValueError as exc:
        raise ProviderError(f"Gemini returned invalid JSON payload: {resp.text[:300]!r}") from exc

    prompt_feedback = data.get("promptFeedback") or {}
    block_reason = prompt_feedback.get("blockReason")
    if block_reason:
        raise ProviderError(f"Gemini blocked prompt: {block_reason}")

    candidates = data.get("candidates") or []
    if not candidates:
        raise ProviderError("Gemini returned no candidates.")
    first_candidate = candidates[0]
    finish_reason = first_candidate.get("finishReason")
    if finish_reason and finish_reason not in {"STOP", "MAX_TOKENS"}:
        raise ProviderError(f"Gemini stopped without usable output: {finish_reason}")
    parts = first_candidate.get("content", {}).get("parts", [])
    raw = "".join((part.get("text") or "") for part in parts)
    if not raw.strip():
        raise ProviderError("Gemini returned empty text content.")
    try:
        return parse_json_payload(raw)
    except ProviderError as exc:
        raise ProviderError(f"Gemini returned invalid JSON: {str(exc)} | raw={raw[:300]!r}") from exc
