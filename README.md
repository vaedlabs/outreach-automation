# Outreach Automation

Single-page outreach generator with a FastAPI backend and multi-provider LLM fallback chain. Generates cold outreach copy across multiple channels using structured prompts with tone control, voice matching, and optional web enrichment.

## Environment

- Conda env: `outreach-automation` (use this; do not use a project-local `venv` / `.venv`).
- Activate: `conda activate outreach-automation`

## Setup

1. Copy env file and fill in your API keys:
   ```bash
   cp .env.example .env
   ```
2. Install dependencies (with conda env active):
   ```bash
   pip install -r requirements.txt
   pip install -r requirements-dev.txt   # lint + tests
   ```

## Run

```bash
uvicorn backend.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000)

## Architecture

```
index.html          Single-page frontend (vanilla HTML/JS)
backend/
  main.py           FastAPI app, prompt composition, generate endpoint
  settings.py       Settings dataclass, reads .env
  tone_specs.py     Per-tone prompt blocks + word-count caps
  providers/
    anthropic.py    Claude Messages API
    openai.py       OpenAI Responses API (structured JSON output)
    gemini.py       Gemini generateContent
    ollama.py       Ollama (OpenAI-compatible, local last-resort fallback)
    base.py         GeneratedCopy model, ProviderError
  enrichment/
    search.py       Web search for reference links
    fetch.py        Source snippet fetcher
    schema.py       EnrichmentResult, FactItem, SourceItem
tests/
  test_tone_specs.py
  test_generate_validation.py
  test_enrichment_guards.py
  test_parse_json_payload.py
  test_provider_guards.py
  test_settings_validation.py
  conftest.py
```

## Provider Fallback

Providers are tried in `PROVIDER_PREFERENCE` order (default: `anthropic,openai,gemini`). Only providers with configured API keys are used. If all cloud providers fail and `OLLAMA_MODEL` is set, Ollama on `localhost:11434` is tried as a last resort.

## Prompt Structure

Each generation builds two messages:

- **System message** — behavioural rules: tone block, style constraints, voice/register rules, output format, channel rules. Static per request.
- **User message** — content: profile, outreach fields, recipient, enrichment facts, voice sample. Dynamic per request.

This separation prevents the model from treating style guidance as factual content.

## Tones

| Tone | Style | Word cap |
|------|-------|----------|
| `direct` | No opener, fact-first, stripped-back | 80-100 |
| `warm` | Specific personal opener, less abrupt | 90-120 |
| `concise` | Ultra-short, 5-6 sentences max | 50-75 |
| `fan` | Relationship-first opening, then use case | 90-120 |

## Channels

`email`, `instagram_message`, `x_post`, `x_dm`, `whatsapp_message`, `linkedin_post`, `linkedin_message`

Email generates `subject` + `body`. All other channels return `subject: null` and respect platform length constraints.

Sign-off is **not** generated — the email client handles that.

## Goals and Ask Types

- **acquire** — includes a clear ask. Requires `ask_type`: `product`, `opportunity`, `access`, `intro`, or `other`.
- **build_public_proof** — no direct ask; focuses on credibility and intent.
- If `ask_type=other` for `acquire`, `ask_type_other` is required.

## Runtime Safety Checks

- Email output must include a non-empty subject.
- `x_post` output must be `<= 280` characters.
- If no cloud provider is enabled and `OLLAMA_MODEL` is unset, `/api/generate` returns `503`.
- Provider failures are normalized and surfaced through the fallback chain.

## Enrichment

Three modes controlled by `enrichment_mode`:

- `off` — no enrichment (default)
- `links_only` — fetch snippets from user-provided reference links
- `links_plus_search` — also run a web search for additional context

Enrichment facts are injected into the user message as `EXTERNAL FACTS`.
- Empty search queries are skipped.
- Source classification uses strict domain boundary matching (`host == domain` or subdomain).
- HTML fetches are capped to avoid oversized responses.

## Configuration

See [`.env.example`](.env.example) for all available settings:

| Variable | Default | Purpose |
|----------|---------|---------|
| `PROVIDER_PREFERENCE` | `anthropic,openai,gemini` | Cloud provider try-order |
| `ANTHROPIC_API_KEY` | — | Anthropic API key |
| `OPENAI_API_KEY` | — | OpenAI API key |
| `GEMINI_API_KEY` | — | Gemini API key |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-20250514` | Anthropic model |
| `OPENAI_MODEL` | `gpt-4.1` | OpenAI model |
| `GEMINI_MODEL` | `gemini-2.5-pro` | Gemini model |
| `OLLAMA_MODEL` | `llama3.1:8b` | Ollama model (local fallback) |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama endpoint |
| `REQUEST_TIMEOUT_SECONDS` | `25` | Per-provider timeout (must be positive finite number; Ollama uses 4x) |

## Debug

```bash
ruff check .       # lint
pytest             # tests
```

## Stateless Generations

Each request is standalone — no conversation history. The prompt explicitly states there are no prior messages.

- **Anthropic** ([Messages API](https://docs.anthropic.com/en/api/messages)): single user message per call.
- **OpenAI** ([Responses API](https://platform.openai.com/docs/guides/conversation-state?api-mode=responses)): `store: false`, no server-side thread retention.
- **Gemini**: single `generateContent` call.
- **Ollama**: single completion via OpenAI-compatible endpoint.
