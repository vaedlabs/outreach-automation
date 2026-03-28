from __future__ import annotations

from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

MAX_FETCH_BYTES = 2_000_000


def infer_company_domain(website: str | None) -> str | None:
    if not website:
        return None
    value = website.strip().lower()
    if not value:
        return None
    target = value if value.startswith("http://") or value.startswith("https://") else f"https://{value}"
    host = (urlparse(target).hostname or "").strip().lower()
    if not host:
        return None
    return host.removeprefix("www.").rstrip(".")


def extract_text(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    title = (soup.title.get_text(" ", strip=True) if soup.title else "")[:180] or None
    meta_desc = None
    meta = soup.find("meta", attrs={"name": "description"})
    if meta and meta.get("content"):
        meta_desc = str(meta.get("content")).strip()[:240] or None

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text("\n", strip=True)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    body = "\n".join(lines)
    return {"title": title, "description": meta_desc, "body": body}


async def fetch_source_snippet(url: str, *, timeout_seconds: float = 10.0) -> dict | None:
    try:
        headers = {
            "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123 Safari/537.36",
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "accept-language": "en-US,en;q=0.9",
        }
        async with httpx.AsyncClient(
            timeout=timeout_seconds, follow_redirects=True, headers=headers
        ) as client:
            async with client.stream("GET", url) as resp:
                if resp.status_code >= 400:
                    return None
                chunks: list[bytes] = []
                total = 0
                async for chunk in resp.aiter_bytes():
                    total += len(chunk)
                    if total > MAX_FETCH_BYTES:
                        return None
                    chunks.append(chunk)
                raw_bytes = b"".join(chunks)
                encoding = resp.encoding or "utf-8"
                html = raw_bytes.decode(encoding, errors="replace")
                final_url = str(resp.url)
    except Exception:
        return None

    extracted = extract_text(html)
    body = extracted.get("body") or ""
    if not body and not extracted.get("title") and not extracted.get("description"):
        return None
    snippet = (extracted.get("description") or body)[:1200]
    return {
        "url": final_url,
        "title": extracted.get("title"),
        "description": extracted.get("description"),
        "snippet": snippet,
    }
