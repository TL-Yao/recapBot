"""Tests for recap/pipeline.py — the extracted recap pipeline."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from db.store import save_message, save_link, update_link
from recap.pipeline import run_recap_pipeline


@pytest.fixture
async def populated_db(db):
    """DB with enough messages to trigger recap generation."""
    for i in range(6):
        await save_message(db, {
            "telegram_msg_id": 100 + i,
            "chat_id": -1001234567890,
            "user_id": 1000 + i,
            "username": f"user{i}",
            "display_name": f"User {i}",
            "text": f"This is message number {i} with some content",
            "date": f"2026-03-07T10:{i:02d}:00",
            "reply_to_msg_id": None,
            "is_noise": 0,
        })
    return db


class TestRunRecapPipeline:
    @pytest.mark.asyncio
    async def test_returns_none_when_no_messages(self, db):
        result = await run_recap_pipeline(
            db=db, chat_id=-1001234567890,
            date_start="2026-03-07T00:00:00", date_end="2026-03-08T00:00:00",
        )
        assert result is None

    @pytest.mark.asyncio
    async def test_returns_none_when_few_messages(self, db):
        for i in range(3):
            await save_message(db, {
                "telegram_msg_id": 200 + i,
                "chat_id": -1001234567890,
                "user_id": 1000 + i,
                "username": f"user{i}",
                "display_name": f"User {i}",
                "text": f"Short message {i}",
                "date": f"2026-03-07T10:{i:02d}:00",
                "reply_to_msg_id": None,
                "is_noise": 0,
            })
        result = await run_recap_pipeline(
            db=db, chat_id=-1001234567890,
            date_start="2026-03-07T00:00:00", date_end="2026-03-08T00:00:00",
        )
        assert result is None

    @pytest.mark.asyncio
    async def test_returns_html_with_enough_messages(self, populated_db):
        with patch("recap.pipeline.generate_recap", new_callable=AsyncMock) as mock_gen:
            mock_gen.return_value = "<b>Test Recap</b>"
            result = await run_recap_pipeline(
                db=populated_db, chat_id=-1001234567890,
                date_start="2026-03-07T00:00:00", date_end="2026-03-08T00:00:00",
            )
            assert result == "<b>Test Recap</b>"
            mock_gen.assert_called_once()
            call_kwargs = mock_gen.call_args
            assert call_kwargs.kwargs["total_count"] == 6
            assert call_kwargs.kwargs["lang"] == "zh"

    @pytest.mark.asyncio
    async def test_passes_lang_to_generator(self, populated_db):
        with patch("recap.pipeline.generate_recap", new_callable=AsyncMock) as mock_gen:
            mock_gen.return_value = "<b>English Recap</b>"
            await run_recap_pipeline(
                db=populated_db, chat_id=-1001234567890,
                date_start="2026-03-07T00:00:00", date_end="2026-03-08T00:00:00",
                lang="en",
            )
            assert mock_gen.call_args.kwargs["lang"] == "en"

    @pytest.mark.asyncio
    async def test_channel_id_strips_minus100(self, populated_db):
        with patch("recap.pipeline.generate_recap", new_callable=AsyncMock) as mock_gen:
            mock_gen.return_value = "<b>Recap</b>"
            await run_recap_pipeline(
                db=populated_db, chat_id=-1001234567890,
                date_start="2026-03-07T00:00:00", date_end="2026-03-08T00:00:00",
            )
            assert mock_gen.call_args.kwargs["channel_id"] == 1234567890
