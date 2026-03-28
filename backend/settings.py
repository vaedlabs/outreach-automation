from __future__ import annotations

import math
import os
from dataclasses import dataclass
from typing import List

from dotenv import load_dotenv


@dataclass(slots=True)
class Settings:
    provider_preference: List[str]
    anthropic_api_key: str
    openai_api_key: str
    gemini_api_key: str
    anthropic_model: str
    openai_model: str
    gemini_model: str
    ollama_model: str
    ollama_base_url: str
    request_timeout_seconds: float

    @property
    def enabled_providers(self) -> List[str]:
        enabled = []
        for provider in self.provider_preference:
            if provider == "anthropic" and self.anthropic_api_key:
                enabled.append(provider)
            elif provider == "openai" and self.openai_api_key:
                enabled.append(provider)
            elif provider == "gemini" and self.gemini_api_key:
                enabled.append(provider)
        return enabled


def load_settings() -> Settings:
    load_dotenv()

    pref_raw = os.getenv("PROVIDER_PREFERENCE", "anthropic,openai,gemini")
    preference = [p.strip().lower() for p in pref_raw.split(",") if p.strip()]
    timeout_raw = os.getenv("REQUEST_TIMEOUT_SECONDS", "25").strip()
    try:
        timeout_seconds = float(timeout_raw)
    except ValueError as exc:
        raise ValueError("REQUEST_TIMEOUT_SECONDS must be a positive number.") from exc
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("REQUEST_TIMEOUT_SECONDS must be a positive finite number.")

    return Settings(
        provider_preference=preference,
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", "").strip(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        anthropic_model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514").strip(),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4.1").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-pro").strip(),
        ollama_model=os.getenv("OLLAMA_MODEL", "llama3.1:8b").strip(),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip(),
        request_timeout_seconds=timeout_seconds,
    )
