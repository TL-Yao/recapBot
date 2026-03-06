from __future__ import annotations
from datetime import datetime

import aiosqlite


async def save_message(db: aiosqlite.Connection, msg: dict) -> int:
    cursor = await db.execute(
        """INSERT OR IGNORE INTO messages
           (telegram_msg_id, chat_id, user_id, username, display_name, text, date, reply_to_msg_id, is_noise)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (msg["telegram_msg_id"], msg["chat_id"], msg["user_id"],
         msg["username"], msg["display_name"], msg["text"],
         msg["date"], msg["reply_to_msg_id"], msg["is_noise"]),
    )
    await db.commit()
    if cursor.lastrowid == 0:
        row = await db.execute_fetchall(
            "SELECT id FROM messages WHERE chat_id=? AND telegram_msg_id=?",
            (msg["chat_id"], msg["telegram_msg_id"]),
        )
        return row[0][0]
    return cursor.lastrowid


async def save_link(db: aiosqlite.Connection, message_id: int, url: str, link_type: str) -> int:
    cursor = await db.execute(
        "INSERT OR IGNORE INTO links (message_id, url, link_type) VALUES (?, ?, ?)",
        (message_id, url, link_type),
    )
    await db.commit()
    if cursor.lastrowid == 0:
        row = await db.execute_fetchall(
            "SELECT id FROM links WHERE message_id=? AND url=?",
            (message_id, url),
        )
        return row[0][0]
    return cursor.lastrowid


async def update_link(db: aiosqlite.Connection, link_id: int, *,
                      title: str | None = None, author: str | None = None,
                      content: str | None = None, status: str = "done",
                      error: str | None = None) -> None:
    await db.execute(
        """UPDATE links SET title=?, author=?, content=?, fetch_status=?,
           fetched_at=?, error=? WHERE id=?""",
        (title, author, content, status,
         datetime.utcnow().isoformat(), error, link_id),
    )
    await db.commit()


async def save_image(db: aiosqlite.Connection, message_id: int,
                     telegram_file_id: str) -> int:
    cursor = await db.execute(
        "INSERT OR IGNORE INTO images (message_id, telegram_file_id) VALUES (?, ?)",
        (message_id, telegram_file_id),
    )
    await db.commit()
    if cursor.lastrowid == 0:
        row = await db.execute_fetchall(
            "SELECT id FROM images WHERE message_id=? AND telegram_file_id=?",
            (message_id, telegram_file_id),
        )
        return row[0][0]
    return cursor.lastrowid


async def update_image(db: aiosqlite.Connection, image_id: int, *,
                       local_path: str | None = None,
                       classification: str | None = None,
                       description: str | None = None,
                       status: str = "done",
                       error: str | None = None) -> None:
    await db.execute(
        """UPDATE images SET local_path=?, classification=?, description=?,
           process_status=?, processed_at=?, error=? WHERE id=?""",
        (local_path, classification, description, status,
         datetime.utcnow().isoformat(), error, image_id),
    )
    await db.commit()


async def get_pending_links(db: aiosqlite.Connection) -> list[dict]:
    rows = await db.execute_fetchall(
        "SELECT id, url, link_type FROM links WHERE fetch_status='pending'"
    )
    return [{"id": r[0], "url": r[1], "link_type": r[2]} for r in rows]


async def get_pending_images(db: aiosqlite.Connection) -> list[dict]:
    rows = await db.execute_fetchall(
        "SELECT id, telegram_file_id FROM images WHERE process_status='pending'"
    )
    return [{"id": r[0], "telegram_file_id": r[1]} for r in rows]


async def get_messages_for_recap(
    db: aiosqlite.Connection,
    chat_id: int,
    date_start: str,
    date_end: str,
) -> dict:
    """Get messages with joined links and images for recap generation.

    Args:
        db: Active database connection.
        chat_id: Telegram chat ID to query.
        date_start: ISO datetime string, inclusive (e.g. "2026-03-06T00:00:00").
        date_end: ISO datetime string, exclusive (e.g. "2026-03-07T00:00:00").

    Returns:
        {
            "messages": list[dict],   # sorted by date ASC
            "links": dict[int, list[dict]],    # keyed by message.id
            "images": dict[int, list[dict]],   # keyed by message.id
        }
    """
    MSG_COLS = ["id", "telegram_msg_id", "user_id", "username",
                "display_name", "text", "date", "reply_to_msg_id"]

    rows = await db.execute_fetchall(
        """SELECT id, telegram_msg_id, user_id, username, display_name,
                  text, date, reply_to_msg_id
           FROM messages
           WHERE chat_id = ? AND date >= ? AND date < ? AND is_noise = 0
           ORDER BY date ASC""",
        (chat_id, date_start, date_end),
    )
    messages = [dict(zip(MSG_COLS, r)) for r in rows]

    if not messages:
        return {"messages": [], "links": {}, "images": {}}

    msg_ids = [m["id"] for m in messages]
    placeholders = ",".join("?" * len(msg_ids))

    link_rows = await db.execute_fetchall(
        f"""SELECT message_id, url, link_type, title, content
            FROM links
            WHERE message_id IN ({placeholders}) AND fetch_status = 'done'""",
        msg_ids,
    )
    links: dict[int, list[dict]] = {}
    for r in link_rows:
        entry = {"url": r[1], "link_type": r[2], "title": r[3], "content": r[4]}
        links.setdefault(r[0], []).append(entry)

    img_rows = await db.execute_fetchall(
        f"""SELECT message_id, classification, description
            FROM images
            WHERE message_id IN ({placeholders}) AND process_status = 'done'""",
        msg_ids,
    )
    images: dict[int, list[dict]] = {}
    for r in img_rows:
        entry = {"classification": r[1], "description": r[2]}
        images.setdefault(r[0], []).append(entry)

    return {"messages": messages, "links": links, "images": images}
