from __future__ import annotations

import json
import re
from dataclasses import dataclass


class ProviderError(Exception):
    pass


@dataclass(slots=True)
class GeneratedCopy:
    subject: str | None
    body: str


def parse_json_payload(raw_text: str) -> GeneratedCopy:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?", "", cleaned, flags=re.IGNORECASE).strip()
    cleaned = re.sub(r"```$", "", cleaned).strip()

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ProviderError("Provider returned non-JSON content.")

    payload_str = cleaned[start : end + 1]
    try:
        payload = json.loads(payload_str)
    except json.JSONDecodeError as exc:
        raise ProviderError(f"Provider JSON parse failed: {exc}") from exc

    body = (payload.get("body") or "").strip()
    subject = (payload.get("subject") or "").strip() or None
    if not body:
        raise ProviderError("Provider returned empty body.")
    return GeneratedCopy(subject=subject, body=body)
