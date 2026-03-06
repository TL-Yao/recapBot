from __future__ import annotations

import datetime as dt
import logging

import aiosqlite

from db.store import get_messages_for_recap
from recap.formatter import format_messages_for_recap, get_active_members
from recap.generator import generate_recap

logger = logging.getLogger(__name__)


async def run_recap_pipeline(
    db: aiosqlite.Connection,
    chat_id: int,
    date_start: str,
    date_end: str,
    lang: str = "zh",
) -> str | None:
    """Run the recap pipeline: query messages, format, and generate HTML.

    Returns:
        Recap HTML string, or None if there are too few messages.

    Raises:
        RuntimeError: If LLM generation fails.
    """
    data = await get_messages_for_recap(db, chat_id, date_start, date_end)

    if not data["messages"]:
        logger.info("No messages for recap (%s to %s)", date_start, date_end)
        return None

    if len(data["messages"]) < 5:
        logger.info("Only %d messages, skipping recap", len(data["messages"]))
        return None

    formatted = format_messages_for_recap(
        data["messages"], data["links"], data["images"],
    )
    active_members = get_active_members(data["messages"])
    channel_id_str = str(chat_id).replace("-100", "", 1)

    today = dt.date.today().isoformat()

    recap_html = await generate_recap(
        formatted_messages=formatted,
        chat_name="群聊",
        date=today,
        total_count=len(data["messages"]),
        active_members=active_members,
        channel_id=int(channel_id_str),
        lang=lang,
    )

    logger.info("Recap generated (%d messages, %d chars)", len(data["messages"]), len(recap_html))
    return recap_html
