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
