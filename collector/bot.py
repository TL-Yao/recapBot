from __future__ import annotations
import asyncio
import logging
import os
import re
from datetime import datetime

import aiosqlite
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes

import config
from db.models import init_db
from db.store import (save_message, save_link, save_image,
                      update_link, update_image,
                      get_pending_links, get_pending_images)
from collector.fetcher import classify_url, fetch_link_content
from collector.image_processor import classify_image

logger = logging.getLogger(__name__)

URL_PATTERN = re.compile(r"https?://[^\s<>\"']+")

# Regex covering most Unicode emoji ranges (avoids extra `emoji` dependency)
EMOJI_PATTERN = re.compile(
    "["
    "\U0001F600-\U0001F64F"  # emoticons
    "\U0001F300-\U0001F5FF"  # symbols & pictographs
    "\U0001F680-\U0001F6FF"  # transport & map
    "\U0001F1E0-\U0001F1FF"  # flags
    "\U00002702-\U000027B0"  # dingbats
    "\U0000FE00-\U0000FE0F"  # variation selectors
    "\U0000200D"             # zero width joiner
    "\U00002600-\U000026FF"  # misc symbols
    "\U0001F900-\U0001F9FF"  # supplemental symbols
    "\U0001FA00-\U0001FA6F"  # chess symbols
    "\U0001FA70-\U0001FAFF"  # symbols extended-A
    "\U00002B50"             # star
    "]+", re.UNICODE
)

NOISE_WORDS = {"gm", "gn", "bye", "ok", "lol", "lmao", "haha", "hi", "hey",
               "+1", "yes", "no", "nice", "wow", "gg", "thx", "ty", "np"}


def is_noise(text: str | None) -> bool:
    if not text:
        return True
    text = text.strip()
    if len(text) < 5:
        return True
    stripped = EMOJI_PATTERN.sub("", text).strip()
    if not stripped:
        return True
    if text.lower() in NOISE_WORDS:
        return True
    return False


# --- Message Handler ---

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    if not msg or msg.chat_id not in config.GROUP_CHAT_IDS:
        return

    user = msg.from_user
    msg_data = {
        "telegram_msg_id": msg.message_id,
        "chat_id": msg.chat_id,
        "user_id": user.id if user else None,
        "username": user.username if user else None,
        "display_name": user.full_name if user else None,
        "text": msg.text or msg.caption or "",
        "date": msg.date.isoformat(),
        "reply_to_msg_id": msg.reply_to_message.message_id if msg.reply_to_message else None,
        "is_noise": 1 if is_noise(msg.text or msg.caption) else 0,
    }

    db: aiosqlite.Connection = context.bot_data["db"]
    row_id = await save_message(db, msg_data)

    text = msg.text or msg.caption or ""
    for url in URL_PATTERN.findall(text):
        link_type, _ = classify_url(url)
        await save_link(db, row_id, url, link_type)

    if msg.photo:
        photo = msg.photo[-1]
        await save_image(db, row_id, photo.file_id)


# --- Background Workers ---

async def process_pending_links(app: Application) -> None:
    db: aiosqlite.Connection = app.bot_data["db"]
    while True:
        try:
            pending = await get_pending_links(db)
            for link in pending:
                try:
                    result = await fetch_link_content(link["url"], link["link_type"])
                    if result.get("error"):
                        await update_link(db, link["id"], status="failed",
                                          error=result["error"])
                    else:
                        await update_link(db, link["id"],
                                          title=result.get("title"),
                                          author=result.get("author"),
                                          content=result.get("content"))
                except Exception as e:
                    logger.exception(f"Link fetch error: {link['url']}")
                    await update_link(db, link["id"], status="failed", error=str(e))
        except Exception:
            logger.exception("process_pending_links error")
        await asyncio.sleep(30)


async def process_pending_images(app: Application) -> None:
    db: aiosqlite.Connection = app.bot_data["db"]
    bot = app.bot
    os.makedirs(config.IMAGE_DIR, exist_ok=True)

    while True:
        try:
            pending = await get_pending_images(db)
            for img in pending:
                try:
                    file = await bot.get_file(img["telegram_file_id"])
                    ext = (file.file_path or "").rsplit(".", 1)[-1] or "jpg"
                    local_path = os.path.join(config.IMAGE_DIR, f"{img['id']}.{ext}")
                    await file.download_to_drive(local_path)

                    if os.path.getsize(local_path) < 5000:
                        await update_image(db, img["id"], local_path=local_path,
                                           classification="noise",
                                           description="File too small, likely sticker/emoji",
                                           status="done")
                        continue

                    result = await classify_image(local_path, config.OPENROUTER_API_KEY)
                    await update_image(db, img["id"], local_path=local_path,
                                       classification=result["classification"],
                                       description=result["description"])
                except Exception as e:
                    logger.exception(f"Image process error: {img['telegram_file_id']}")
                    await update_image(db, img["id"], status="failed", error=str(e))
        except Exception:
            logger.exception("process_pending_images error")
        await asyncio.sleep(30)


# --- Application Setup ---

async def post_init(app: Application) -> None:
    await init_db(config.DB_PATH)
    db = await aiosqlite.connect(config.DB_PATH)
    app.bot_data["db"] = db
    app.bot_data["_tasks"] = [
        asyncio.create_task(process_pending_links(app)),
        asyncio.create_task(process_pending_images(app)),
    ]
    logger.info("Bot started, background workers running")


async def post_shutdown(app: Application) -> None:
    db: aiosqlite.Connection = app.bot_data.get("db")
    if db:
        await db.close()


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    app = (
        Application.builder()
        .token(config.BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )
    app.add_handler(MessageHandler(
        filters.Chat(config.GROUP_CHAT_IDS) & (filters.TEXT | filters.PHOTO | filters.CAPTION),
        handle_message,
    ))
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
