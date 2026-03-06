from __future__ import annotations
import asyncio
import logging
import re

import httpx
import trafilatura

logger = logging.getLogger(__name__)

TWITTER_PATTERN = re.compile(
    r"https?://(?:twitter\.com|x\.com)/(\w+)/status/(\d+)"
)


def classify_url(url: str) -> tuple[str, dict | None]:
    m = TWITTER_PATTERN.search(url)
    if m:
        return "twitter", {"user": m.group(1), "status_id": m.group(2)}
    return "article", None


# --- Twitter ---

async def fetch_twitter(user: str, status_id: str, client: httpx.AsyncClient) -> dict:
    # Primary: fxtwitter
    url = f"https://api.fxtwitter.com/{user}/status/{status_id}"
    resp = await client.get(url, timeout=15)
    if resp.status_code == 200:
        data = resp.json()
        tweet = data.get("tweet", {})
        return _parse_fxtwitter(tweet)

    # Fallback: vxtwitter
    url = f"https://api.vxtwitter.com/{user}/status/{status_id}"
    resp = await client.get(url, timeout=15)
    if resp.status_code == 200:
        try:
            data = resp.json()
            return _parse_vxtwitter(data)
        except Exception:
            pass

    return {"title": None, "author": user, "content": None,
            "error": f"Tweet unavailable (HTTP {resp.status_code})"}


def _parse_fxtwitter(tweet: dict) -> dict:
    text = tweet.get("text", "")
    author = tweet.get("author", {}).get("screen_name", "")
    media_lines = []
    for m in (tweet.get("media", {}).get("all") or []):
        media_lines.append(f"[{m.get('type', 'media')}: {m.get('url', '')}]")
    quote = tweet.get("quote")
    if quote:
        q_author = quote.get("author", {}).get("screen_name", "")
        media_lines.append(f"[Quote @{q_author}: {quote.get('text', '')}]")
    content = text
    if media_lines:
        content += "\n" + "\n".join(media_lines)
    return {"title": f"Tweet by @{author}", "author": author, "content": content}


def _parse_vxtwitter(data: dict) -> dict:
    text = data.get("text", "")
    author = data.get("user_screen_name", "")
    media_lines = []
    for m in (data.get("media_extended") or []):
        media_lines.append(f"[{m.get('type', 'media')}: {m.get('url', '')}]")
    qrt = data.get("qrt")
    if qrt:
        q_author = qrt.get("user_screen_name", "")
        media_lines.append(f"[Quote @{q_author}: {qrt.get('text', '')}]")
    content = text
    if media_lines:
        content += "\n" + "\n".join(media_lines)
    return {"title": f"Tweet by @{author}", "author": author, "content": content}


# --- Article ---

async def fetch_article(url: str, client: httpx.AsyncClient) -> dict:
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _trafilatura_extract, url)
    if result and result.get("content") and len((result["content"] or "").split()) >= 50:
        return result

    # Fallback: markdown.new
    try:
        resp = await client.get(f"https://markdown.new/{url}", timeout=30)
        if resp.status_code == 200 and len(resp.text) > 200:
            return {"title": None, "author": None, "content": resp.text[:5000]}
    except Exception:
        pass

    if result and result.get("content"):
        return result

    return {"title": None, "author": None, "content": None,
            "error": "Could not fetch article content"}


def _trafilatura_extract(url: str) -> dict | None:
    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        return None
    text = trafilatura.extract(downloaded, include_comments=False, include_tables=True)
    meta = trafilatura.extract_metadata(downloaded)
    return {
        "title": meta.title if meta else None,
        "author": meta.author if meta else None,
        "content": text,
    }


# --- Dispatcher ---

async def fetch_link_content(url: str, link_type: str) -> dict:
    async with httpx.AsyncClient(follow_redirects=True) as client:
        try:
            if link_type == "twitter":
                info = classify_url(url)
                if info[1]:
                    return await fetch_twitter(info[1]["user"], info[1]["status_id"], client)
            return await fetch_article(url, client)
        except Exception as e:
            logger.exception(f"Failed to fetch {url}")
            return {"title": None, "author": None, "content": None, "error": str(e)}
