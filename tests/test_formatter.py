"""Tests for recap/formatter.py."""
from __future__ import annotations

from recap.formatter import make_deep_link, format_messages_for_recap, get_active_members


def _msg(id=1, telegram_msg_id=100, text="Hello", display_name="Alice",
         username="alice", date="2026-03-06T10:00:00", reply_to_msg_id=None,
         user_id=42):
    return {
        "id": id,
        "telegram_msg_id": telegram_msg_id,
        "user_id": user_id,
        "username": username,
        "display_name": display_name,
        "text": text,
        "date": date,
        "reply_to_msg_id": reply_to_msg_id,
    }


# --- make_deep_link ---

class TestMakeDeepLink:
    def test_standard_group_id(self):
        assert make_deep_link(-1009876543210, 15017) == "https://t.me/c/9876543210/15017"

    def test_another_group_id(self):
        assert make_deep_link(-1001234567890, 42) == "https://t.me/c/1234567890/42"

    def test_strips_only_first_minus_100(self):
        # Edge case: -100 only stripped once from the prefix
        link = make_deep_link(-1001001001001, 1)
        assert link == "https://t.me/c/1001001001/1"


# --- format_messages_for_recap ---

class TestFormatMessages:
    def test_basic_message(self):
        msgs = [_msg()]
        result = format_messages_for_recap(msgs, {}, {})
        assert "[10:00] Alice [msg:100]: Hello" in result

    def test_reply_context(self):
        msgs = [
            _msg(id=1, telegram_msg_id=100, text="Original message"),
            _msg(id=2, telegram_msg_id=101, text="Reply", reply_to_msg_id=100,
                 display_name="Bob", username="bob"),
        ]
        result = format_messages_for_recap(msgs, {}, {})
        assert '[replying to Alice "Original message"]' in result

    def test_reply_parent_not_in_batch(self):
        msgs = [_msg(id=1, telegram_msg_id=101, text="Reply", reply_to_msg_id=999)]
        result = format_messages_for_recap(msgs, {}, {})
        assert "replying to" not in result

    def test_reply_parent_text_truncated_at_50(self):
        long_text = "A" * 80
        msgs = [
            _msg(id=1, telegram_msg_id=100, text=long_text),
            _msg(id=2, telegram_msg_id=101, text="Reply", reply_to_msg_id=100,
                 display_name="Bob"),
        ]
        result = format_messages_for_recap(msgs, {}, {})
        # Parent text should be truncated to 50 chars
        assert f'"{"A" * 50}"' in result
        assert f'"{"A" * 51}"' not in result

    def test_link_with_title_and_content(self):
        msgs = [_msg(id=1)]
        links = {1: [{"url": "https://example.com", "link_type": "article",
                       "title": "Example Title", "content": "Article body"}]}
        result = format_messages_for_recap(msgs, links, {})
        assert "[Link: Example Title]" in result
        assert "Article body" in result

    def test_link_without_title_uses_url(self):
        msgs = [_msg(id=1)]
        links = {1: [{"url": "https://example.com", "link_type": "article",
                       "title": None, "content": None}]}
        result = format_messages_for_recap(msgs, links, {})
        assert "[Link: https://example.com]" in result

    def test_link_content_truncated_at_800(self):
        msgs = [_msg(id=1)]
        long_content = "B" * 1000
        links = {1: [{"url": "https://x.com", "link_type": "article",
                       "title": "T", "content": long_content}]}
        result = format_messages_for_recap(msgs, links, {})
        assert "B" * 800 in result
        assert "B" * 801 not in result

    def test_image_description_included(self):
        msgs = [_msg(id=1)]
        images = {1: [{"classification": "meme", "description": "A funny cat"}]}
        result = format_messages_for_recap(msgs, {}, images)
        assert "[Image: A funny cat]" in result

    def test_noise_image_skipped(self):
        msgs = [_msg(id=1)]
        images = {1: [{"classification": "noise", "description": "Random sticker"}]}
        result = format_messages_for_recap(msgs, {}, images)
        assert "[Image:" not in result

    def test_image_no_description_skipped(self):
        msgs = [_msg(id=1)]
        images = {1: [{"classification": "photo", "description": None}]}
        result = format_messages_for_recap(msgs, {}, images)
        assert "[Image:" not in result

    def test_no_text_message(self):
        msgs = [_msg(id=1, text=None)]
        result = format_messages_for_recap(msgs, {}, {})
        assert "[10:00] Alice [msg:100]: " in result

    def test_fallback_to_username(self):
        msgs = [_msg(display_name=None, username="alice_u")]
        result = format_messages_for_recap(msgs, {}, {})
        assert "alice_u" in result

    def test_fallback_to_unknown(self):
        msgs = [_msg(display_name=None, username=None)]
        result = format_messages_for_recap(msgs, {}, {})
        assert "Unknown" in result

    def test_empty_messages(self):
        result = format_messages_for_recap([], {}, {})
        assert result == ""


# --- get_active_members ---

class TestGetActiveMembers:
    def test_unique_ordered(self):
        msgs = [
            _msg(display_name="Alice"),
            _msg(display_name="Bob"),
            _msg(display_name="Alice"),
            _msg(display_name="Charlie"),
        ]
        assert get_active_members(msgs) == ["Alice", "Bob", "Charlie"]

    def test_fallback_to_username(self):
        msgs = [_msg(display_name=None, username="bob_u")]
        assert get_active_members(msgs) == ["bob_u"]

    def test_fallback_to_unknown(self):
        msgs = [_msg(display_name=None, username=None)]
        assert get_active_members(msgs) == ["Unknown"]

    def test_empty(self):
        assert get_active_members([]) == []
