from __future__ import annotations
import base64
import logging
import os

import httpx

logger = logging.getLogger(__name__)

CLASSIFY_PROMPT = """Classify this image and describe it in Chinese.
Output exactly two lines:
TYPE: meme | meaningful | noise
DESC: one-sentence Chinese description

Rules:
- meme: internet memes, joke images, reaction images
- meaningful: charts, screenshots, news images, photos with information value
- noise: stickers, emoji, blank/corrupt images, UI artifacts"""


async def classify_image(image_path: str, api_key: str) -> dict:
    with open(image_path, "rb") as f:
        image_data = base64.b64encode(f.read()).decode()

    ext = os.path.splitext(image_path)[1].lower().lstrip(".")
    media_type = {
        "jpg": "image/jpeg", "jpeg": "image/jpeg",
        "png": "image/png", "gif": "image/gif",
        "webp": "image/webp",
    }.get(ext, "image/jpeg")

    payload = {
        "model": "google/gemini-2.0-flash-001",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": CLASSIFY_PROMPT},
                    {"type": "image_url", "image_url": {
                        "url": f"data:{media_type};base64,{image_data}"
                    }},
                ],
            }
        ],
        "max_tokens": 100,
    }

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            json=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=30,
        )
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"].strip()

    return _parse_classification(text)


def _parse_classification(text: str) -> dict:
    classification = "meaningful"
    description = ""
    for line in text.strip().split("\n"):
        line = line.strip()
        if line.upper().startswith("TYPE:"):
            val = line.split(":", 1)[1].strip().lower()
            if val in ("meme", "meaningful", "noise"):
                classification = val
        elif line.upper().startswith("DESC:"):
            description = line.split(":", 1)[1].strip()
    return {"classification": classification, "description": description}
