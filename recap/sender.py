from __future__ import annotations

import logging
import re

from telegram import Bot
from telegram.constants import ParseMode

logger = logging.getLogger(__name__)

TELEGRAM_MAX_LEN = 4096

# Tags supported by Telegram Bot API
ALLOWED_TAGS = {"b", "i", "u", "s", "a", "code", "pre", "blockquote", "tg-spoiler", "tg-emoji"}


def sanitize_html(recap_html: str) -> str:
    """Light sanitization of LLM-generated HTML."""
    # Fix common Markdown leaks: **text** -> <b>text</b>
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', recap_html)
    # *text* -> <i>text</i> (but not inside already-converted bold)
    text = re.sub(r'(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)', r'<i>\1</i>', text)

    # Strip unsupported HTML tags but keep content
    def strip_unsupported(match):
        tag = match.group(1).split()[0].lower().strip("/")
        if tag in ALLOWED_TAGS:
            return match.group(0)  # keep supported tag
        return ""  # strip unsupported tag

    text = re.sub(r'<(/?\w[^>]*)>', strip_unsupported, text)

    return text


def split_recap(recap_html: str) -> list[str]:
    """Split recap at topic boundaries if exceeding Telegram limit."""
    if len(recap_html) <= TELEGRAM_MAX_LEN:
        return [recap_html]

    # Split at topic boundaries: "\n\n<b>" pattern
    parts = recap_html.split("\n\n<b>")
    chunks = []
    current = parts[0]

    for part in parts[1:]:
        candidate = current + "\n\n<b>" + part
        if len(candidate) <= TELEGRAM_MAX_LEN:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = "<b>" + part

    if current:
        chunks.append(current)

    # Safety: if any chunk still > 4096, split at newlines
    final = []
    for chunk in chunks:
        if len(chunk) <= TELEGRAM_MAX_LEN:
            final.append(chunk)
        else:
            lines = chunk.split("\n")
            buf = ""
            for line in lines:
                if len(buf) + len(line) + 1 <= TELEGRAM_MAX_LEN:
                    buf = buf + "\n" + line if buf else line
                else:
                    if buf:
                        final.append(buf)
                    buf = line[:TELEGRAM_MAX_LEN]
            if buf:
                final.append(buf)

    return final


async def send_recap(
    bot: Bot,
    chat_id: int,
    recap_html: str,
) -> list[int]:
    """Send recap to Telegram, splitting if needed.

    If HTML parse fails, retries with plain text (no parse_mode).

    Returns:
        List of sent message IDs.
    """
    recap_html = sanitize_html(recap_html)
    chunks = split_recap(recap_html)
    sent_ids = []

    for chunk in chunks:
        try:
            msg = await bot.send_message(
                chat_id=chat_id,
                text=chunk,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
            sent_ids.append(msg.message_id)
        except Exception as e:
            logger.warning("HTML send failed (%s), retrying as plain text", e)
            msg = await bot.send_message(
                chat_id=chat_id,
                text=chunk,
                disable_web_page_preview=True,
            )
            sent_ids.append(msg.message_id)

    return sent_ids
