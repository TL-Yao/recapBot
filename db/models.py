from __future__ import annotations
import os

import aiosqlite

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_msg_id INTEGER NOT NULL,
    chat_id INTEGER NOT NULL,
    user_id INTEGER,
    username TEXT,
    display_name TEXT,
    text TEXT,
    date TEXT NOT NULL,
    reply_to_msg_id INTEGER,
    is_noise INTEGER DEFAULT 0,
    UNIQUE(chat_id, telegram_msg_id)
);

CREATE TABLE IF NOT EXISTS links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL REFERENCES messages(id),
    url TEXT NOT NULL,
    link_type TEXT NOT NULL,
    fetch_status TEXT DEFAULT 'pending',
    title TEXT,
    author TEXT,
    content TEXT,
    fetched_at TEXT,
    error TEXT,
    UNIQUE(message_id, url)
);

CREATE TABLE IF NOT EXISTS images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL REFERENCES messages(id),
    telegram_file_id TEXT NOT NULL,
    local_path TEXT,
    classification TEXT,
    description TEXT,
    process_status TEXT DEFAULT 'pending',
    processed_at TEXT,
    error TEXT,
    UNIQUE(message_id, telegram_file_id)
);
"""


async def init_db(db_path: str) -> None:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    async with aiosqlite.connect(db_path) as db:
        await db.execute("PRAGMA journal_mode=WAL")
        await db.executescript(SCHEMA)
        await db.commit()
