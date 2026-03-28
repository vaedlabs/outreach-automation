from backend.enrichment.schema import EnrichmentResult
from backend.main import GenerateRequest, Outreach, Profile, Recipient, _compose_messages
from backend.tone_specs import TONE_KEYS, get_tone_block, tone_must_differ_line


def test_each_tone_block_non_trivial():
    for key in TONE_KEYS:
        block = get_tone_block(key)
        assert len(block) > 80
        assert key in block.lower() or "structure" in block.lower()


def test_unknown_tone_falls_back_to_direct():
    assert "direct" in get_tone_block("bogus").lower()


def test_tone_must_differ_line_nonempty():
    assert len(tone_must_differ_line()) > 40


def test_compose_messages_returns_tuple():
    req = GenerateRequest(
        profile=Profile(name="A", email="a@b.com", website="b.com"),
        outreach=Outreach(company="C", product="P", usecase="U"),
        tone="warm",
    )
    result = _compose_messages(req, EnrichmentResult())
    assert isinstance(result, tuple)
    assert len(result) == 2


def test_system_message_contains_rules_not_content():
    req = GenerateRequest(
        profile=Profile(name="A", email="a@b.com", website="b.com"),
        outreach=Outreach(company="C", product="P", usecase="U"),
        tone="warm",
    )
    sys_msg, user_msg = _compose_messages(req, EnrichmentResult())
    assert "TONE (selected: warm)" in sys_msg
    assert "STYLE:" in sys_msg
    assert "OUTPUT:" in sys_msg
    assert "OUTREACH FIELD ROLES:" in sys_msg
    assert "Company: C" not in sys_msg
    assert "Product: P" not in sys_msg


def test_user_message_contains_content_not_rules():
    req = GenerateRequest(
        profile=Profile(name="A", email="a@b.com", website="b.com"),
        outreach=Outreach(company="C", product="P", usecase="U"),
        tone="warm",
    )
    sys_msg, user_msg = _compose_messages(req, EnrichmentResult())
    assert "PROFILE:" in user_msg
    assert "Name: A" in user_msg
    assert "Company: C" in user_msg
    assert "Product: P" in user_msg
    assert "OUTREACH:" in user_msg
    assert "EXTERNAL FACTS:" in user_msg


def test_compose_messages_hook_in_user_roles_in_system():
    hook = "Shoot the B review using the A camera only."
    req = GenerateRequest(
        profile=Profile(name="A", email="a@b.com", website="b.com"),
        outreach=Outreach(
            company="C",
            product="Product B",
            usecase="Real use.",
            hook=hook,
        ),
        tone="direct",
    )
    sys_msg, user_msg = _compose_messages(req, EnrichmentResult())
    assert hook in user_msg
    assert "Hook: " in user_msg
    assert "Do not contradict OUTREACH Hook." in sys_msg
    assert "OUTREACH FIELD ROLES:" in sys_msg
    assert "Hook = binding narrative" in sys_msg


def test_compose_messages_ask_intent_and_ask_target():
    req = GenerateRequest(
        profile=Profile(name="A", email="a@b.com", website="b.com"),
        outreach=Outreach(company="C", product="P", usecase="U"),
        recipient=Recipient(ask_target="pr_team"),
        tone="direct",
        goal="build_public_proof",
        ask_type="product",
    )
    sys_msg, user_msg = _compose_messages(req, EnrichmentResult())
    assert "Ask intent:" in user_msg
    assert "Product-focused" in user_msg
    assert "Ask target (who to address): pr_team" in user_msg


def test_compose_messages_voice_split():
    req = GenerateRequest(
        profile=Profile(
            name="A",
            email="a@b.com",
            website="b.com",
            voice="Short sentences. No hype.",
        ),
        outreach=Outreach(company="C", product="P", usecase="U"),
        tone="direct",
    )
    sys_msg, user_msg = _compose_messages(req, EnrichmentResult())
    assert "REGISTER_AND_VOICE" in sys_msg
    assert "surface style only" in sys_msg
    assert "Short sentences. No hype." in user_msg
    assert "VOICE" in user_msg
    assert "- Voice:" not in user_msg


def test_compose_messages_no_signoff():
    req = GenerateRequest(
        profile=Profile(name="Ved", email="ved@b.com", website="b.com"),
        outreach=Outreach(company="C", product="P", usecase="U"),
        tone="direct",
        channel="email",
    )
    sys_msg, user_msg = _compose_messages(req, EnrichmentResult())
    assert "SIGN-OFF" not in user_msg
    assert "sign-off" not in sys_msg.lower()
