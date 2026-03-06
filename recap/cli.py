"""CLI tool to run recap against a local DB without starting the Telegram bot.

Usage:
    python -m recap.cli                     # today, Chinese, stdout only
    python -m recap.cli --date 2026-03-07   # specific date
    python -m recap.cli --lang en           # English
    python -m recap.cli --send              # actually send to CHANNEL_ID via Telegram
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import logging
import sys

import aiosqlite

import config
from recap.pipeline import run_recap_pipeline
from recap.sender import send_recap


async def _main(args: argparse.Namespace) -> None:
    target_date = args.date or dt.date.today().isoformat()

    # Validate date format
    try:
        dt.date.fromisoformat(target_date)
    except ValueError:
        print(f"Invalid date format: {target_date}. Use YYYY-MM-DD.", file=sys.stderr)
        sys.exit(1)

    date_start = f"{target_date}T00:00:00"
    tomorrow = (dt.date.fromisoformat(target_date) + dt.timedelta(days=1)).isoformat()
    date_end = f"{tomorrow}T00:00:00"

    chat_id = config.RECAP_CHAT_ID

    db = await aiosqlite.connect(config.DB_PATH)
    try:
        recap_html = await run_recap_pipeline(
            db=db,
            chat_id=chat_id,
            date_start=date_start,
            date_end=date_end,
            lang=args.lang,
        )

        if recap_html is None:
            print(f"No recap generated for {target_date} (too few messages).", file=sys.stderr)
            sys.exit(0)

        if args.send:
            from telegram import Bot
            send_to = config.CHANNEL_ID or config.RECAP_CHAT_ID
            bot = Bot(token=config.BOT_TOKEN)
            async with bot:
                sent_ids = await send_recap(bot, send_to, recap_html)
            print(f"Recap sent to {send_to} ({len(sent_ids)} message(s))", file=sys.stderr)
        else:
            print(recap_html)
    finally:
        await db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate recap from local DB")
    parser.add_argument("--date", type=str, default=None,
                        help="Target date (YYYY-MM-DD). Default: today")
    parser.add_argument("--lang", type=str, default="zh", choices=["zh", "en"],
                        help="Recap language (default: zh)")
    parser.add_argument("--send", action="store_true",
                        help="Send recap to Telegram CHANNEL_ID instead of stdout")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    asyncio.run(_main(args))


if __name__ == "__main__":
    main()
