import pytest

from backend.enrichment.fetch import infer_company_domain
from backend.enrichment.search import classify_source, search_web_links


def test_infer_company_domain_handles_bare_path():
    assert infer_company_domain("Acme.com/products") == "acme.com"


def test_classify_source_requires_real_domain_boundary():
    assert classify_source("https://blog.acme.com/post", "acme.com") == "official"
    assert classify_source("https://acme.com.evil.org/post", "acme.com") is None


def test_classify_source_short_social_domains_allowed():
    assert classify_source("https://t.co/some-link", None) == "social"
    assert classify_source("https://lnkd.in/some-link", None) == "social"


@pytest.mark.asyncio
async def test_search_web_links_skips_empty_query():
    results = await search_web_links("   ", company_domain="acme.com")
    assert results == []
