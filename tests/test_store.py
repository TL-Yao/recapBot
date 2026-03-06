"""Tests for database operations (db/models.py and db/store.py)."""
from __future__ import annotations

import pytest
import aiosqlite

from db.models import init_db
from db.store import (
    save_message, save_link, update_link,
    save_image, update_image,
    get_pending_links, get_pending_images,
    get_messages_for_recap,
)


def _make_msg(**overrides) -> dict:
    base = {
        "telegram_msg_id": 100,
        "chat_id": -1001234,
        "user_id": 42,
        "username": "alice",
        "display_name": "Alice",
        "text": "Hello world",
        "date": "2026-03-06T10:00:00",
        "reply_to_msg_id": None,
        "is_noise": 0,
    }
    base.update(overrides)
    return base


# --- init_db ---

@pytest.mark.asyncio
async def test_init_db_creates_tables(tmp_db_path):
    await init_db(tmp_db_path)
    async with aiosqlite.connect(tmp_db_path) as conn:
        rows = await conn.execute_fetchall(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        names = [r[0] for r in rows]
    assert "messages" in names
    assert "links" in names
    assert "images" in names


@pytest.mark.asyncio
async def test_init_db_wal_mode(tmp_db_path):
    await init_db(tmp_db_path)
    async with aiosqlite.connect(tmp_db_path) as conn:
        rows = await conn.execute_fetchall("PRAGMA journal_mode")
        assert rows[0][0] == "wal"


@pytest.mark.asyncio
async def test_init_db_idempotent(tmp_db_path):
    await init_db(tmp_db_path)
    await init_db(tmp_db_path)  # should not raise


# --- save_message ---

@pytest.mark.asyncio
async def test_save_message_returns_id(db):
    row_id = await save_message(db, _make_msg())
    assert row_id >= 1


@pytest.mark.asyncio
async def test_save_message_persists_data(db):
    await save_message(db, _make_msg(text="test content"))
    rows = await db.execute_fetchall("SELECT text, username FROM messages")
    assert len(rows) == 1
    assert rows[0][0] == "test content"
    assert rows[0][1] == "alice"


@pytest.mark.asyncio
async def test_save_message_duplicate_returns_existing_id(db):
    msg = _make_msg()
    id1 = await save_message(db, msg)
    id2 = await save_message(db, msg)  # same chat_id + telegram_msg_id
    assert id1 == id2


@pytest.mark.asyncio
async def test_save_message_different_msg_ids(db):
    id1 = await save_message(db, _make_msg(telegram_msg_id=1))
    id2 = await save_message(db, _make_msg(telegram_msg_id=2))
    assert id1 != id2


@pytest.mark.asyncio
async def test_save_message_null_user(db):
    msg = _make_msg(user_id=None, username=None, display_name=None)
    row_id = await save_message(db, msg)
    assert row_id >= 1


@pytest.mark.asyncio
async def test_save_message_noise_flag(db):
    await save_message(db, _make_msg(is_noise=1))
    rows = await db.execute_fetchall("SELECT is_noise FROM messages")
    assert rows[0][0] == 1


# --- save_link / update_link ---

@pytest.mark.asyncio
async def test_save_link_returns_id(db):
    msg_id = await save_message(db, _make_msg())
    link_id = await save_link(db, msg_id, "https://example.com", "article")
    assert link_id >= 1


@pytest.mark.asyncio
async def test_save_link_duplicate(db):
    msg_id = await save_message(db, _make_msg())
    id1 = await save_link(db, msg_id, "https://example.com", "article")
    id2 = await save_link(db, msg_id, "https://example.com", "article")
    assert id1 == id2


@pytest.mark.asyncio
async def test_save_link_default_status_pending(db):
    msg_id = await save_message(db, _make_msg())
    await save_link(db, msg_id, "https://example.com", "article")
    rows = await db.execute_fetchall("SELECT fetch_status FROM links")
    assert rows[0][0] == "pending"


@pytest.mark.asyncio
async def test_update_link_done(db):
    msg_id = await save_message(db, _make_msg())
    link_id = await save_link(db, msg_id, "https://example.com", "article")
    await update_link(db, link_id, title="Example", author="Bob", content="Body text")
    rows = await db.execute_fetchall(
        "SELECT title, author, content, fetch_status, fetched_at FROM links WHERE id=?",
        (link_id,),
    )
    assert rows[0][0] == "Example"
    assert rows[0][1] == "Bob"
    assert rows[0][2] == "Body text"
    assert rows[0][3] == "done"
    assert rows[0][4] is not None  # fetched_at set


@pytest.mark.asyncio
async def test_update_link_failed(db):
    msg_id = await save_message(db, _make_msg())
    link_id = await save_link(db, msg_id, "https://example.com", "article")
    await update_link(db, link_id, status="failed", error="404 not found")
    rows = await db.execute_fetchall(
        "SELECT fetch_status, error FROM links WHERE id=?", (link_id,)
    )
    assert rows[0][0] == "failed"
    assert rows[0][1] == "404 not found"


# --- save_image / update_image ---

@pytest.mark.asyncio
async def test_save_image_returns_id(db):
    msg_id = await save_message(db, _make_msg())
    img_id = await save_image(db, msg_id, "file_abc123")
    assert img_id >= 1


@pytest.mark.asyncio
async def test_save_image_duplicate(db):
    msg_id = await save_message(db, _make_msg())
    id1 = await save_image(db, msg_id, "file_abc123")
    id2 = await save_image(db, msg_id, "file_abc123")
    assert id1 == id2


@pytest.mark.asyncio
async def test_save_image_default_status_pending(db):
    msg_id = await save_message(db, _make_msg())
    await save_image(db, msg_id, "file_abc123")
    rows = await db.execute_fetchall("SELECT process_status FROM images")
    assert rows[0][0] == "pending"


@pytest.mark.asyncio
async def test_update_image_done(db):
    msg_id = await save_message(db, _make_msg())
    img_id = await save_image(db, msg_id, "file_abc123")
    await update_image(db, img_id, local_path="/tmp/1.jpg",
                       classification="meme", description="A funny cat")
    rows = await db.execute_fetchall(
        "SELECT local_path, classification, description, process_status, processed_at "
        "FROM images WHERE id=?",
        (img_id,),
    )
    assert rows[0][0] == "/tmp/1.jpg"
    assert rows[0][1] == "meme"
    assert rows[0][2] == "A funny cat"
    assert rows[0][3] == "done"
    assert rows[0][4] is not None


@pytest.mark.asyncio
async def test_update_image_failed(db):
    msg_id = await save_message(db, _make_msg())
    img_id = await save_image(db, msg_id, "file_abc123")
    await update_image(db, img_id, status="failed", error="API timeout")
    rows = await db.execute_fetchall(
        "SELECT process_status, error FROM images WHERE id=?", (img_id,)
    )
    assert rows[0][0] == "failed"
    assert rows[0][1] == "API timeout"


# --- get_pending_links / get_pending_images ---

@pytest.mark.asyncio
async def test_get_pending_links_empty(db):
    result = await get_pending_links(db)
    assert result == []


@pytest.mark.asyncio
async def test_get_pending_links_returns_pending_only(db):
    msg_id = await save_message(db, _make_msg())
    lid1 = await save_link(db, msg_id, "https://a.com", "article")
    lid2 = await save_link(db, msg_id, "https://b.com", "twitter")
    await update_link(db, lid1, title="done", content="c", status="done")

    pending = await get_pending_links(db)
    assert len(pending) == 1
    assert pending[0]["id"] == lid2
    assert pending[0]["url"] == "https://b.com"
    assert pending[0]["link_type"] == "twitter"


@pytest.mark.asyncio
async def test_get_pending_images_empty(db):
    result = await get_pending_images(db)
    assert result == []


@pytest.mark.asyncio
async def test_get_pending_images_returns_pending_only(db):
    msg_id = await save_message(db, _make_msg())
    iid1 = await save_image(db, msg_id, "file_1")
    iid2 = await save_image(db, msg_id, "file_2")
    await update_image(db, iid1, classification="meme", status="done")

    pending = await get_pending_images(db)
    assert len(pending) == 1
    assert pending[0]["id"] == iid2
    assert pending[0]["telegram_file_id"] == "file_2"


# --- get_messages_for_recap ---

@pytest.mark.asyncio
async def test_recap_empty_chat(db):
    result = await get_messages_for_recap(db, -1001234, "2026-03-06T00:00:00", "2026-03-07T00:00:00")
    assert result == {"messages": [], "links": {}, "images": {}}


@pytest.mark.asyncio
async def test_recap_returns_non_noise_messages(db):
    await save_message(db, _make_msg(telegram_msg_id=1, text="Good message", is_noise=0))
    await save_message(db, _make_msg(telegram_msg_id=2, text="Noise", is_noise=1))
    result = await get_messages_for_recap(db, -1001234, "2026-03-06T00:00:00", "2026-03-07T00:00:00")
    assert len(result["messages"]) == 1
    assert result["messages"][0]["text"] == "Good message"


@pytest.mark.asyncio
async def test_recap_filters_by_date_range(db):
    await save_message(db, _make_msg(telegram_msg_id=1, date="2026-03-05T23:59:59"))
    await save_message(db, _make_msg(telegram_msg_id=2, date="2026-03-06T10:00:00"))
    await save_message(db, _make_msg(telegram_msg_id=3, date="2026-03-07T00:00:00"))
    result = await get_messages_for_recap(db, -1001234, "2026-03-06T00:00:00", "2026-03-07T00:00:00")
    assert len(result["messages"]) == 1
    assert result["messages"][0]["telegram_msg_id"] == 2


@pytest.mark.asyncio
async def test_recap_filters_by_chat_id(db):
    await save_message(db, _make_msg(telegram_msg_id=1, chat_id=-1001234))
    await save_message(db, _make_msg(telegram_msg_id=2, chat_id=-1005678))
    result = await get_messages_for_recap(db, -1001234, "2026-03-06T00:00:00", "2026-03-07T00:00:00")
    assert len(result["messages"]) == 1


@pytest.mark.asyncio
async def test_recap_includes_done_links(db):
    msg_id = await save_message(db, _make_msg(telegram_msg_id=1))
    lid1 = await save_link(db, msg_id, "https://done.com", "article")
    await update_link(db, lid1, title="Done Article", content="Body")
    lid2 = await save_link(db, msg_id, "https://pending.com", "article")  # still pending

    result = await get_messages_for_recap(db, -1001234, "2026-03-06T00:00:00", "2026-03-07T00:00:00")
    assert msg_id in result["links"]
    assert len(result["links"][msg_id]) == 1
    assert result["links"][msg_id][0]["url"] == "https://done.com"
    assert result["links"][msg_id][0]["title"] == "Done Article"


@pytest.mark.asyncio
async def test_recap_includes_done_images(db):
    msg_id = await save_message(db, _make_msg(telegram_msg_id=1))
    iid1 = await save_image(db, msg_id, "file_1")
    await update_image(db, iid1, classification="meme", description="Funny cat")
    await save_image(db, msg_id, "file_2")  # still pending

    result = await get_messages_for_recap(db, -1001234, "2026-03-06T00:00:00", "2026-03-07T00:00:00")
    assert msg_id in result["images"]
    assert len(result["images"][msg_id]) == 1
    assert result["images"][msg_id][0]["classification"] == "meme"


@pytest.mark.asyncio
async def test_recap_messages_sorted_by_date(db):
    await save_message(db, _make_msg(telegram_msg_id=1, date="2026-03-06T12:00:00"))
    await save_message(db, _make_msg(telegram_msg_id=2, date="2026-03-06T08:00:00"))
    await save_message(db, _make_msg(telegram_msg_id=3, date="2026-03-06T15:00:00"))
    result = await get_messages_for_recap(db, -1001234, "2026-03-06T00:00:00", "2026-03-07T00:00:00")
    dates = [m["date"] for m in result["messages"]]
    assert dates == sorted(dates)


@pytest.mark.asyncio
async def test_recap_message_dict_keys(db):
    await save_message(db, _make_msg(telegram_msg_id=1))
    result = await get_messages_for_recap(db, -1001234, "2026-03-06T00:00:00", "2026-03-07T00:00:00")
    msg = result["messages"][0]
    expected_keys = {"id", "telegram_msg_id", "user_id", "username",
                     "display_name", "text", "date", "reply_to_msg_id"}
    assert set(msg.keys()) == expected_keys
