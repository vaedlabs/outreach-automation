from __future__ import annotations

TONE_KEYS = ("direct", "warm", "concise", "fan")

_TONE_BLOCKS: dict[str, str] = {
    "direct": """Structure and voice for DIRECT:
- No opener. No "Hi", no "I hope", no "I wanted to". The first word is not a greeting.
- Lead with the single hardest fact available: if they own a product from this brand, that is line one. If not, the specific use case is line one.
- 2–3 paragraphs. One ask. Nothing decorative.
- Write like someone who thought about exactly what they wanted to say before opening the compose window. Plain words, specific details, no hedging.
- Must read noticeably more stripped-back than WARM — no emotional softening, no personal colour unless it is a concrete fact.
- Hard cap: 80–100 words for the body.""",

    "warm": """Structure and voice for WARM:
- One short personal opener that is grounded in something real — not "I hope this finds you well", but something specific to this brand or this product.
- More "I" statements than DIRECT, but zero marketing filler. Warmth comes from specificity, not from more words.
- 2–4 short paragraphs. One ask. Still concise — just less abrupt than DIRECT.
- Should feel like an email from someone who has thought about this brand genuinely, not someone performing enthusiasm.
- Must read warmer than DIRECT but must not drift into flattery. Specific honest detail is the only warmth allowed.
- Hard cap: 90–120 words for the body.""",

    "concise": """Structure and voice for ULTRA-SHORT:
- Hard cap: 5–6 sentences total for the body.
- One concrete fact. One ask. Nothing else.
- No setup, no context paragraphs, no transition sentences. If a sentence is not doing essential work, cut it.
- Must be noticeably shorter and denser than DIRECT and WARM for the same inputs.
- For non-email channels: respect the channel constraint (e.g. under 280 characters for X) and use the fewest words that still carry the ask and the one fact.
- Hard cap: 50–75 words for the body.""",

    "fan": """Structure and voice for FAN-LED:
- Open with the genuine reason this brand or product was chosen — grounded in the OUTREACH fields (owned / why like / hook). Not generic praise, not "I love what you do". A specific honest reason.
- Then the use case. Then the ask. Then the hook if there is one.
- No hype adjectives. "Amazing", "incredible", "passionate" are banned. Emotional specificity beats adjectives every time — if there is no specific fact to anchor the feeling, do not write the feeling.
- Must feel structurally different from DIRECT: the opening is relationship-first, not fact-first. The reader should feel that this person chose the brand before they ever thought about reaching out.
- Hard cap: 90–120 words for the body.""",
}


def get_tone_block(tone: str) -> str:
    """Return full tone instructions; unknown tones fall back to direct."""
    return _TONE_BLOCKS.get(tone.strip().lower(), _TONE_BLOCKS["direct"])


def tone_must_differ_line() -> str:
    return (
        "The selected tone must materially change the opening move, paragraph count, and rhythm of the email. "
        "A different tone is not the same email with different adjectives — it is a structurally different piece of writing."
    )