from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from backend.enrichment.fetch import fetch_source_snippet, infer_company_domain
from backend.enrichment.schema import EnrichmentResult, FactItem, SourceItem
from backend.enrichment.search import is_allowed_source, search_web_links
from backend.providers.anthropic import generate_with_anthropic
from backend.providers.base import GeneratedCopy, ProviderError
from backend.providers.gemini import generate_with_gemini
from backend.providers.ollama import generate_with_ollama
from backend.providers.openai import generate_with_openai
from backend.settings import Settings, load_settings
from backend.tone_specs import get_tone_block, tone_must_differ_line

logger = logging.getLogger(__name__)

settings: Settings = load_settings()
app = FastAPI(title="Outreach Automation API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class Profile(BaseModel):
    name: str
    role: str | None = None
    email: str | None = None
    website: str | None = None
    platform: str | None = None
    voice: str | None = None
    defaultTone: str | None = None
    defaultAngles: list[str] = Field(default_factory=list)


class Recipient(BaseModel):
    recipient_name: str | None = None
    recipient_role: str | None = None
    ask_target: str | None = None
    linkedin_url: str | None = None
    x_handle_or_url: str | None = None
    instagram_handle_or_url: str | None = None


class Outreach(BaseModel):
    company: str
    product: str
    usecase: str
    owned: str | None = None
    whylike: str | None = None
    hook: str | None = None
    extras: str | None = None


class GenerateRequest(BaseModel):
    profile: Profile
    outreach: Outreach
    recipient: Recipient | None = None
    tone: Literal["direct", "warm", "concise", "fan"] = "direct"
    angles: list[str] = Field(default_factory=list)
    channel: Literal[
        "email",
        "instagram_message",
        "x_post",
        "x_dm",
        "whatsapp_message",
        "linkedin_post",
        "linkedin_message",
    ] = "email"
    goal: Literal["acquire", "build_public_proof"] = "acquire"
    ask_type: Literal["product", "opportunity", "access", "intro", "other"] | None = None
    ask_type_other: str | None = None
    reference_links: list[str] = Field(default_factory=list)
    enrichment_mode: Literal["off", "links_only", "links_plus_search"] = "off"


class GenerateResponse(BaseModel):
    subject: str | None
    body: str
    provider: str
    channel: str
    goal: str
    ask_type: str | None
    enrichment: EnrichmentResult
    generated_at: str


_ASK_TYPE_GUIDANCE: dict[str, str] = {
    "product": (
        "Product-focused: review unit, loaner, sample, purchase path, or product collaboration — "
        "reflect this in the body (clear ask if Acquire; credible intent without a hard pitch if BuildPublicProof)."
    ),
    "opportunity": (
        "Opportunity-focused: partnership, project, sponsorship, or similar — reflect this in the body."
    ),
    "access": (
        "Access-focused: programs, channels, people, or stakeholders — reflect this in the body."
    ),
    "intro": "Introduction-focused: warm intro or routing to the right person — reflect this in the body.",
    "other": "Custom ask — follow the expanded Ask type line below.",
}


def _ask_type_guidance(raw_ask_type: str | None) -> str:
    if not raw_ask_type:
        return ""
    return _ASK_TYPE_GUIDANCE.get(raw_ask_type, "")


def _channel_rules(channel: str, goal: str) -> str:
    rules = {
        "email": "Return subject and body. Body uses short paragraphs.",
        "instagram_message": "No subject. Write as concise IG DM, 1-2 screenfuls max.",
        "x_post": "No subject. Public post style. Keep under 280 chars.",
        "x_dm": "No subject. Private short DM. No hashtags.",
        "whatsapp_message": "No subject. Friendly direct WhatsApp style, short lines.",
        "linkedin_post": "No subject. Professional public post with line breaks.",
        "linkedin_message": "No subject. Professional private message, concise.",
    }
    goal_rule = (
        "Goal is BuildPublicProof: avoid direct asks; focus on credibility and intent."
        if goal == "build_public_proof"
        else "Goal is Acquire: include one clear ask."
    )
    return f"{rules[channel]} {goal_rule}"


def _validate_generated_output(result: GeneratedCopy, payload: GenerateRequest) -> None:
    if payload.channel == "email" and not (result.subject or "").strip():
        raise ProviderError("Email output must include a non-empty subject.")
    if payload.channel == "x_post" and len(result.body) > 280:
        raise ProviderError("x_post output exceeded 280 characters.")


def _compose_messages(
    payload: GenerateRequest, enrichment: EnrichmentResult
) -> tuple[str, str]:
    """Return (system_message, user_message) for the LLM call."""
    p = payload.profile
    o = payload.outreach
    r = payload.recipient

    raw_ask_type = payload.ask_type
    ask_type = raw_ask_type
    if ask_type == "other" and payload.ask_type_other:
        ask_type = f"other ({payload.ask_type_other})"
    ask_intent_line = _ask_type_guidance(raw_ask_type)

    wants_subject = payload.channel == "email"
    subject_rule = "Include a subject." if wants_subject else "Set subject to null."

    tone_section = (
        f"TONE (selected: {payload.tone}) — follow these rules strictly; "
        f"they override generic STYLE bullets if they conflict:\n"
        f"{get_tone_block(payload.tone)}\n"
        f"{tone_must_differ_line()}"
    )

    voice_stripped = (p.voice or "").strip()
    voice_rules = ""
    if voice_stripped:
        voice_rules = """
REGISTER_AND_VOICE (surface style only — never content):
The user message may include a VOICE block describing how the sender likes to sound.
- Use it to tune phrasing: sentence length, word choice, contractions, formality — nothing else.
- Do NOT take topics, anecdotes, backstory, brand history, people's names, product names, timelines, or personal history from the VOICE block.
- If something appears in VOICE but not in OUTREACH / RECIPIENT / EXTERNAL FACTS, it must not appear in the output.
"""

    system_message = f"""You are writing outreach copy. Standalone generation — no prior messages; do not refer to earlier drafts or conversation.

{tone_section}

STYLE:
- Never use obvious PR filler.
- Avoid generic flattery.
- No hype adjectives: amazing, incredible, thrilled, passionate, excited, fantastic.
- Every sentence must earn its place — if removing it changes nothing, remove it.
- Brevity wins replies. Stay within the tone's word cap. If you can say it in fewer words, do.
{voice_rules}
OUTREACH FIELD ROLES:
- Product = the product under review or being requested.
- Owned = what the sender already has.
- Hook = binding narrative that fixes story details (e.g. which device films what). If Hook conflicts with a shorter field, follow Hook.
- Do not swap entities between these roles.

OUTPUT:
- Return strict JSON only: {{"subject": string|null, "body": string}}
- {subject_rule}
- If channel is email: subject must be non-null.
- If channel is not email: subject must be null. Respect channel length constraints.
- If a fact is uncertain, do not assert it.
- The body's substance must come only from OUTREACH, RECIPIENT, and EXTERNAL FACTS in the user message.
- Do not contradict OUTREACH Hook.
- Channel rules: {_channel_rules(payload.channel, payload.goal)}
"""

    facts_block = "\n".join(
        f"- {fact.fact} [source: {fact.source_url}]" for fact in enrichment.facts[:8]
    )
    if not facts_block:
        facts_block = "- No external facts available."

    recipient_block = ""
    if r:
        recipient_block = (
            f"RECIPIENT:\n"
            f"- Name: {r.recipient_name or 'unknown'}\n"
            f"- Role: {r.recipient_role or 'unknown'}\n"
            f"- Ask target: {r.ask_target or 'unknown'}\n"
            f"- LinkedIn: {r.linkedin_url or ''}\n"
            f"- X: {r.x_handle_or_url or ''}\n"
            f"- Instagram: {r.instagram_handle_or_url or ''}\n"
        )

    voice_content = ""
    if voice_stripped:
        voice_content = f"\nVOICE (style only — see system instructions):\n{voice_stripped}\n"

    user_message = f"""PROFILE:
- Name: {p.name}
- Role: {p.role or 'software professional'}
- Email: {p.email or ''}
- Website: {p.website or ''}
- Platforms: {p.platform or ''}
- Angles: {", ".join(payload.angles) if payload.angles else "none"}
{voice_content}
OUTREACH:
- Company: {o.company}
- Product: {o.product}
- Use case: {o.usecase}
- Owned: {o.owned or ''}
- Why like: {o.whylike or ''}
- Hook: {o.hook or ''}
- Extras: {o.extras or ''}

{recipient_block}
CHANNEL/GOAL:
- Channel: {payload.channel}
- Goal: {payload.goal}
- Ask type: {ask_type or 'not specified'}
{f"- Ask intent: {ask_intent_line}" if ask_intent_line else ""}
{f"- Ask target (who to address): {r.ask_target}" if r and (r.ask_target or "").strip() else ""}

EXTERNAL FACTS:
{facts_block}"""

    return system_message, user_message


async def _build_enrichment(payload: GenerateRequest) -> EnrichmentResult:
    if payload.enrichment_mode == "off":
        return EnrichmentResult()

    company_domain = infer_company_domain(payload.profile.website)
    sources: list[SourceItem] = []

    for url in payload.reference_links:
        if not is_allowed_source(url, company_domain):
            continue
        sources.append(
            SourceItem(
                url=url,
                source_type="social_or_official",
                title="Reference link",
            )
        )

    if payload.enrichment_mode == "links_plus_search":
        query_parts = [
            payload.outreach.company,
            payload.outreach.product,
            payload.recipient.recipient_name if payload.recipient else "",
            payload.recipient.recipient_role if payload.recipient else "",
        ]
        query = " ".join(x for x in query_parts if x)
        if query.strip():
            search_results = await search_web_links(query, company_domain=company_domain)
            for item in search_results:
                candidate = SourceItem(**item)
                if candidate.url not in {s.url for s in sources}:
                    sources.append(candidate)

    facts: list[FactItem] = []
    for source in sources[:8]:
        fetched = await fetch_source_snippet(source.url)
        if not fetched:
            continue
        snippet = fetched.get("snippet") or ""
        title = (fetched.get("title") or "").strip()
        desc = (fetched.get("description") or "").strip()
        candidate = (desc or title or snippet.split("\n", 1)[0]).strip()[:220]
        if candidate:
            facts.append(
                FactItem(
                    fact=candidate,
                    source_url=fetched["url"],
                    snippet=snippet[:300] if snippet else None,
                )
            )
    summary = " ".join(fact.fact for fact in facts[:3]).strip()
    return EnrichmentResult(summary=summary, facts=facts, sources=sources[:8])


async def _generate_with_provider(
    provider: str, *, system_prompt: str, user_prompt: str
) -> GeneratedCopy:
    if provider == "anthropic":
        return await generate_with_anthropic(
            api_key=settings.anthropic_api_key,
            model=settings.anthropic_model,
            system_prompt=system_prompt,
            prompt=user_prompt,
            timeout_seconds=settings.request_timeout_seconds,
        )
    if provider == "openai":
        return await generate_with_openai(
            api_key=settings.openai_api_key,
            model=settings.openai_model,
            system_prompt=system_prompt,
            prompt=user_prompt,
            timeout_seconds=settings.request_timeout_seconds,
        )
    if provider == "gemini":
        return await generate_with_gemini(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
            system_prompt=system_prompt,
            prompt=user_prompt,
            timeout_seconds=settings.request_timeout_seconds,
        )
    raise ProviderError(f"Unknown provider: {provider}")


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "enabledProviders": settings.enabled_providers}


@app.post("/api/generate", response_model=GenerateResponse)
async def generate(payload: GenerateRequest) -> GenerateResponse:
    if not payload.profile.name.strip():
        raise HTTPException(status_code=400, detail="Profile name is required.")

    if payload.goal == "acquire" and not payload.ask_type:
        raise HTTPException(status_code=400, detail="ask_type is required when goal=acquire.")
    if payload.goal == "acquire" and payload.ask_type == "other" and not (
        payload.ask_type_other or ""
    ).strip():
        raise HTTPException(
            status_code=400, detail="ask_type_other is required when ask_type=other."
        )
    if not settings.enabled_providers and not settings.ollama_model:
        raise HTTPException(status_code=503, detail="No providers configured.")

    enrichment = await _build_enrichment(payload)
    system_prompt, user_prompt = _compose_messages(payload, enrichment)

    errors: list[dict] = []
    for provider in settings.enabled_providers:
        try:
            result = await _generate_with_provider(
                provider, system_prompt=system_prompt, user_prompt=user_prompt
            )
            _validate_generated_output(result, payload)
            if payload.channel != "email":
                result.subject = None
            return GenerateResponse(
                subject=result.subject,
                body=result.body,
                provider=provider,
                channel=payload.channel,
                goal=payload.goal,
                ask_type=payload.ask_type,
                enrichment=enrichment,
                generated_at=datetime.now(tz=timezone.utc).isoformat(),
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Provider %s failed: %s", provider, exc)
            errors.append({"provider": provider, "error": str(exc)})

    if settings.ollama_model:
        try:
            result = await generate_with_ollama(
                base_url=settings.ollama_base_url,
                model=settings.ollama_model,
                system_prompt=system_prompt,
                prompt=user_prompt,
                timeout_seconds=settings.request_timeout_seconds,
            )
            _validate_generated_output(result, payload)
            if payload.channel != "email":
                result.subject = None
            return GenerateResponse(
                subject=result.subject,
                body=result.body,
                provider="ollama",
                channel=payload.channel,
                goal=payload.goal,
                ask_type=payload.ask_type,
                enrichment=enrichment,
                generated_at=datetime.now(tz=timezone.utc).isoformat(),
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Provider ollama failed: %s", exc)
            errors.append({"provider": "ollama", "error": str(exc)})

    raise HTTPException(status_code=502, detail={"message": "All providers failed.", "errors": errors})


WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


@app.get("/")
async def root() -> FileResponse:
    return FileResponse(WORKSPACE_ROOT / "index.html")

@app.get("/favicon.ico")
async def favicon() -> FileResponse:
    return FileResponse(WORKSPACE_ROOT / "favicon.png")