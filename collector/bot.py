from __future__ import annotations
import asyncio
import datetime as dt
import logging
import os
import re

import aiosqlite
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

import config
from db.models import init_db
from db.store import (save_message, save_link, save_image,
                      update_link, update_image,
                      get_pending_links, get_pending_images,
                      get_messages_for_recap)
from recap.formatter import format_messages_for_recap, get_active_members
from recap.generator import generate_recap
from recap.sender import send_recap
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
    if text.isascii() and len(text) < 5:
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
    if msg.forward_origin:
        from telegram import MessageOriginUser
        if isinstance(msg.forward_origin, MessageOriginUser):
            user = msg.forward_origin.sender_user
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


# --- Recap ---

async def _run_recap(
    bot,
    db: aiosqlite.Connection,
    target_date: str | None = None,
    lang: str = "zh",
    use_24h: bool = False,
) -> None:
    """Core recap logic shared by /recap command and daily job."""
    if target_date:
        # Manual /recap with specific date: full day
        today = target_date
        date_start = f"{target_date}T00:00:00"
        tomorrow = (dt.date.fromisoformat(target_date) + dt.timedelta(days=1)).isoformat()
        date_end = f"{tomorrow}T00:00:00"
    elif use_24h:
        # Daily job: past 24 hours
        now = dt.datetime.now(dt.timezone.utc)
        end = now
        start = now - dt.timedelta(hours=24)
        date_start = start.strftime("%Y-%m-%dT%H:%M:%S")
        date_end = end.strftime("%Y-%m-%dT%H:%M:%S")
        today = dt.date.today().isoformat()
    else:
        # Manual /recap no date: today so far
        today = dt.date.today().isoformat()
        date_start = f"{today}T00:00:00"
        tomorrow = (dt.date.today() + dt.timedelta(days=1)).isoformat()
        date_end = f"{tomorrow}T00:00:00"

    chat_id = config.RECAP_CHAT_ID
    send_to = config.CHANNEL_ID or config.RECAP_CHAT_ID

    data = await get_messages_for_recap(db, chat_id, date_start, date_end)

    if not data["messages"]:
        logger.info("No messages for recap on %s", today)
        await bot.send_message(send_to, f"📴 {today} 群聊较安静，无需日报")
        return

    if len(data["messages"]) < 5:
        logger.info("Only %d messages on %s, skipping recap", len(data["messages"]), today)
        await bot.send_message(send_to, f"📴 {today} 仅 {len(data['messages'])} 条消息，无需日报")
        return

    formatted = format_messages_for_recap(
        data["messages"], data["links"], data["images"],
    )
    active_members = get_active_members(data["messages"])

    channel_id_str = str(chat_id).replace("-100", "", 1)

    recap_html = await generate_recap(
        formatted_messages=formatted,
        chat_name="群聊",
        date=today,
        total_count=len(data["messages"]),
        active_members=active_members,
        channel_id=int(channel_id_str),
        lang=lang,
    )

    await send_recap(bot, send_to, recap_html)
    logger.info("Recap sent for %s (%d messages)", today, len(data["messages"]))


async def recap_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /recap command. Usage: /recap [YYYY-MM-DD]"""
    msg = update.effective_message
    if not msg:
        return

    # Only allow /recap from the designated output channel
    send_to = config.CHANNEL_ID or config.RECAP_CHAT_ID
    if msg.chat_id != send_to:
        return  # silently ignore /recap from other groups

    target_date = None
    lang = "zh"
    if context.args:
        for arg in context.args:
            if arg.lower() in ("english", "en"):
                lang = "en"
            else:
                try:
                    dt.date.fromisoformat(arg)
                    target_date = arg
                except ValueError:
                    await msg.reply_text("Usage: /recap [english] [YYYY-MM-DD]")
                    return

    db: aiosqlite.Connection = context.bot_data["db"]

    await msg.reply_text("Generating recap...")

    try:
        await _run_recap(context.bot, db, target_date, lang=lang)
    except Exception as e:
        logger.exception("Recap generation failed")
        await msg.reply_text("Recap generation failed. Check logs for details.")


async def daily_recap_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Daily scheduled job — generates and sends recap."""
    db: aiosqlite.Connection = context.bot_data["db"]
    try:
        await _run_recap(context.bot, db, use_24h=True)
    except Exception:
        logger.exception("Daily recap job failed")


# --- Application Setup ---

async def post_init(app: Application) -> None:
    await init_db(config.DB_PATH)
    db = await aiosqlite.connect(config.DB_PATH)
    app.bot_data["db"] = db
    app.bot_data["_tasks"] = [
        asyncio.create_task(process_pending_links(app)),
        asyncio.create_task(process_pending_images(app)),
    ]

    # Schedule daily recap at 08:00 SGT (00:00 UTC)
    if app.job_queue:
        app.job_queue.run_daily(
            daily_recap_job,
            time=dt.time(hour=0, minute=0, second=0),  # 08:00 SGT = 00:00 UTC
            name="daily_recap",
        )
        logger.info("Daily recap scheduled at 08:00 SGT (00:00 UTC)")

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
    app.add_handler(CommandHandler("recap", recap_command))
    app.add_handler(MessageHandler(
        filters.Chat(config.GROUP_CHAT_IDS) & (filters.TEXT | filters.PHOTO | filters.CAPTION),
        handle_message,
    ))
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
