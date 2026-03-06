"""Tests for recap/generator.py — unit tests only (no LLM calls)."""
from __future__ import annotations

import pytest

from recap.generator import _build_user_prompt, SYSTEM_PROMPT


class TestBuildUserPrompt:
    def test_contains_metadata(self):
        result = _build_user_prompt(
            formatted_messages="[10:00] Alice [msg:100]: hello",
            chat_name="Test Group",
            date="2026-03-06",
            total_count=42,
            active_members=["Alice", "Bob"],
            channel_id=9876543210,
        )
        assert "Test Group" in result
        assert "2026-03-06" in result
        assert "42" in result
        assert "Alice, Bob" in result
        assert "9876543210" in result
        assert "[10:00] Alice [msg:100]: hello" in result

    def test_empty_members(self):
        result = _build_user_prompt("msgs", "G", "2026-03-06", 0, [], 123)
        assert "活跃成员：\n" in result


class TestSystemPrompt:
    def test_prompt_is_nonempty(self):
        assert len(SYSTEM_PROMPT) > 100

    def test_prompt_mentions_html(self):
        assert "HTML" in SYSTEM_PROMPT or "html" in SYSTEM_PROMPT

    def test_prompt_mentions_blockquote(self):
        assert "blockquote" in SYSTEM_PROMPT

    def test_prompt_mentions_deep_link(self):
        assert "t.me/c/" in SYSTEM_PROMPT or "CHANNEL_ID" in SYSTEM_PROMPT
