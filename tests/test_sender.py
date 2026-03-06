"""Tests for recap/sender.py."""
from __future__ import annotations

import pytest

from recap.sender import split_recap, sanitize_html, TELEGRAM_MAX_LEN


class TestSplitRecap:
    def test_short_recap_no_split(self):
        text = "<b>Topic 1</b>\nContent"
        assert split_recap(text) == [text]

    def test_exactly_4096_no_split(self):
        text = "A" * TELEGRAM_MAX_LEN
        assert split_recap(text) == [text]

    def test_splits_at_topic_boundary(self):
        topic1 = "<b>1. Topic</b>\n" + "A" * 3000
        topic2 = "<b>2. Topic</b>\n" + "B" * 3000
        recap = topic1 + "\n\n" + topic2
        chunks = split_recap(recap)
        assert len(chunks) == 2
        assert chunks[0] == topic1
        assert "<b>2. Topic</b>" in chunks[1]

    def test_all_chunks_under_limit(self):
        topics = [f"<b>{i}. Topic</b>\n" + "X" * 1000 for i in range(10)]
        recap = "\n\n".join(topics)
        chunks = split_recap(recap)
        for chunk in chunks:
            assert len(chunk) <= TELEGRAM_MAX_LEN


class TestSanitizeHtml:
    def test_converts_markdown_bold(self):
        assert sanitize_html("**hello**") == "<b>hello</b>"

    def test_keeps_supported_tags(self):
        text = "<b>bold</b> <i>italic</i> <a href='url'>link</a>"
        assert sanitize_html(text) == text

    def test_strips_unsupported_tags(self):
        assert sanitize_html("<div>content</div>") == "content"
        assert sanitize_html("<span>text</span>") == "text"

    def test_keeps_blockquote_expandable(self):
        text = "<blockquote expandable>content</blockquote>"
        assert sanitize_html(text) == text

    def test_passthrough_plain_text(self):
        text = "Just plain text with no HTML"
        assert sanitize_html(text) == text
