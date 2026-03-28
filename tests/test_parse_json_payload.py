import pytest

from backend.providers.base import ProviderError, parse_json_payload


def test_parse_json_payload_plain_json():
    out = parse_json_payload('{"subject":"hi","body":"there"}')
    assert out.subject == "hi"
    assert out.body == "there"


def test_parse_json_payload_fenced_json():
    out = parse_json_payload("```json\n{\"subject\":null,\"body\":\"x\"}\n```")
    assert out.subject is None
    assert out.body == "x"


def test_parse_json_payload_rejects_non_json():
    with pytest.raises(ProviderError):
        parse_json_payload("hello")

