from __future__ import annotations

from pydantic import BaseModel, Field


class SourceItem(BaseModel):
    url: str
    title: str | None = None
    source_type: str | None = None


class FactItem(BaseModel):
    fact: str
    source_url: str
    snippet: str | None = None


class EnrichmentResult(BaseModel):
    summary: str = ""
    facts: list[FactItem] = Field(default_factory=list)
    sources: list[SourceItem] = Field(default_factory=list)
