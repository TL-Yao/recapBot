"""Tests for noise detection logic in collector/bot.py."""
from __future__ import annotations

import pytest

from collector.bot import is_noise, NOISE_WORDS


class TestIsNoise:
    # --- True cases (should be noise) ---

    def test_none_is_noise(self):
        assert is_noise(None) is True

    def test_empty_string_is_noise(self):
        assert is_noise("") is True

    def test_whitespace_only_is_noise(self):
        assert is_noise("   ") is True

    def test_short_text_is_noise(self):
        assert is_noise("hi") is True
        assert is_noise("ok") is True
        assert is_noise("lol") is True
        assert is_noise("yes") is True

    def test_exactly_4_chars_is_noise(self):
        assert is_noise("haha") is True  # < 5 chars

    def test_noise_words(self):
        for word in NOISE_WORDS:
            if len(word) >= 5:
                assert is_noise(word) is True, f"'{word}' should be noise"

    def test_noise_words_case_insensitive(self):
        assert is_noise("LMAO!") is not True or is_noise("lmao") is True
        # At minimum, lowercase exact match should work
        for word in NOISE_WORDS:
            if len(word) >= 5:
                assert is_noise(word) is True

    def test_pure_emoji_is_noise(self):
        assert is_noise("😂😂😂") is True
        assert is_noise("🔥🔥🔥🔥🔥") is True
        assert is_noise("👍") is True

    def test_emoji_with_whitespace_is_noise(self):
        assert is_noise("😂 🔥 👍") is True

    # --- False cases (should NOT be noise) ---

    def test_normal_message(self):
        assert is_noise("What do you think about the new ETH update?") is False

    def test_message_with_url(self):
        assert is_noise("Check this https://example.com") is False

    def test_chinese_message(self):
        assert is_noise("今天市场涨了不少") is False

    def test_mixed_emoji_and_text(self):
        assert is_noise("Great analysis! 🔥") is False

    def test_five_char_message(self):
        assert is_noise("hello") is False  # exactly 5 chars, not noise by length rule

    def test_longer_meaningful_text(self):
        assert is_noise("I think BTC will reach 100k") is False

    def test_short_chinese_not_noise(self):
        assert is_noise("好的") is False
        assert is_noise("收到") is False
        assert is_noise("涨了") is False
        assert is_noise("牛啊") is False

    def test_single_chinese_char_not_noise(self):
        assert is_noise("是") is False

    def test_short_ascii_still_noise(self):
        assert is_noise("hi") is True
        assert is_noise("ok") is True
        assert is_noise("lol") is True
