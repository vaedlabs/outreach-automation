from __future__ import annotations

from urllib.parse import unquote, urlparse

import httpx
from bs4 import BeautifulSoup

SOCIAL_DOMAINS = (
    "linkedin.com",
    "lnkd.in",
    "x.com",
    "twitter.com",
    "t.co",
    "instagram.com",
)


def _normalize_host(value: str | None) -> str:
    if not value:
        return ""
    host = value.strip().lower().removeprefix("www.")
    return host.rstrip(".")


def _host_matches_domain(host: str, domain: str) -> bool:
    return host == domain or host.endswith(f".{domain}")


def classify_source(url: str, company_domain: str | None) -> str | None:
    host = _normalize_host(urlparse(url).hostname or "")
    if any(_host_matches_domain(host, _normalize_host(d)) for d in SOCIAL_DOMAINS):
        return "social"
    normalized_company_domain = _normalize_host(company_domain)
    if normalized_company_domain and _host_matches_domain(host, normalized_company_domain):
        return "official"
    return None


def is_allowed_source(url: str, company_domain: str | None) -> bool:
    return classify_source(url, company_domain) in {"official", "social"}


async def search_web_links(
    query: str,
    *,
    company_domain: str | None = None,
    max_results: int = 6,
    timeout_seconds: float = 12.0,
) -> list[dict]:
    if not query.strip():
        return []
    # DuckDuckGo HTML endpoint works without credentials and is good enough as fallback search.
    search_url = "https://html.duckduckgo.com/html/"
    params = {"q": query}
    headers = {
        "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123 Safari/537.36",
        "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "accept-language": "en-US,en;q=0.9",
    }
    async with httpx.AsyncClient(timeout=timeout_seconds, follow_redirects=True, headers=headers) as client:
        resp = await client.get(search_url, params=params)
    if resp.status_code >= 400:
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    results: list[dict] = []
    for a in soup.select("a.result__a"):
        href = a.get("href", "").strip()
        if not href:
            continue
        if "duckduckgo.com/l/?" in href and "uddg=" in href:
            href = unquote(href.split("uddg=", 1)[1].split("&", 1)[0])
        if not href.startswith("http"):
            continue
        if not is_allowed_source(href, company_domain):
            continue
        item = {
            "url": href,
            "title": a.get_text(" ", strip=True)[:180] or None,
            "source_type": classify_source(href, company_domain),
        }
        if item not in results:
            results.append(item)
        if len(results) >= max_results:
            break
    return results
