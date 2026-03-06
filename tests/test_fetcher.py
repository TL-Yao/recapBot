"""Tests for URL classification and response parsing in collector/fetcher.py."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from collector.fetcher import (
    classify_url,
    _parse_fxtwitter,
    _parse_vxtwitter,
    fetch_twitter,
    fetch_article,
    fetch_link_content,
    TWITTER_PATTERN,
)


# --- classify_url ---

class TestClassifyUrl:
    def test_twitter_com(self):
        link_type, info = classify_url("https://twitter.com/elonmusk/status/123456")
        assert link_type == "twitter"
        assert info == {"user": "elonmusk", "status_id": "123456"}

    def test_x_com(self):
        link_type, info = classify_url("https://x.com/vitalik/status/789")
        assert link_type == "twitter"
        assert info == {"user": "vitalik", "status_id": "789"}

    def test_twitter_with_query_params(self):
        link_type, info = classify_url(
            "https://twitter.com/user/status/111?s=20&t=abc"
        )
        assert link_type == "twitter"
        assert info["status_id"] == "111"

    def test_article_url(self):
        link_type, info = classify_url("https://example.com/article/hello")
        assert link_type == "article"
        assert info is None

    def test_youtube_is_article(self):
        link_type, info = classify_url("https://youtube.com/watch?v=abc")
        assert link_type == "article"

    def test_twitter_profile_not_status(self):
        link_type, info = classify_url("https://twitter.com/elonmusk")
        assert link_type == "article"  # no /status/ path


# --- _parse_fxtwitter ---

class TestParseFxtwitter:
    def test_basic_tweet(self):
        tweet = {
            "text": "Hello world",
            "author": {"screen_name": "alice"},
        }
        result = _parse_fxtwitter(tweet)
        assert result["title"] == "Tweet by @alice"
        assert result["author"] == "alice"
        assert result["content"] == "Hello world"

    def test_tweet_with_media(self):
        tweet = {
            "text": "Check this",
            "author": {"screen_name": "bob"},
            "media": {
                "all": [
                    {"type": "photo", "url": "https://img.com/1.jpg"},
                    {"type": "video", "url": "https://vid.com/2.mp4"},
                ]
            },
        }
        result = _parse_fxtwitter(tweet)
        assert "[photo: https://img.com/1.jpg]" in result["content"]
        assert "[video: https://vid.com/2.mp4]" in result["content"]

    def test_tweet_with_quote(self):
        tweet = {
            "text": "RT this",
            "author": {"screen_name": "carol"},
            "quote": {
                "text": "Original tweet",
                "author": {"screen_name": "dave"},
            },
        }
        result = _parse_fxtwitter(tweet)
        assert "[Quote @dave: Original tweet]" in result["content"]

    def test_empty_tweet(self):
        result = _parse_fxtwitter({})
        assert result["title"] == "Tweet by @"
        assert result["content"] == ""


# --- _parse_vxtwitter ---

class TestParseVxtwitter:
    def test_basic_tweet(self):
        data = {
            "text": "Hello from vx",
            "user_screen_name": "alice",
        }
        result = _parse_vxtwitter(data)
        assert result["title"] == "Tweet by @alice"
        assert result["content"] == "Hello from vx"

    def test_with_media_extended(self):
        data = {
            "text": "Media tweet",
            "user_screen_name": "bob",
            "media_extended": [
                {"type": "image", "url": "https://img.com/pic.jpg"},
            ],
        }
        result = _parse_vxtwitter(data)
        assert "[image: https://img.com/pic.jpg]" in result["content"]

    def test_with_qrt(self):
        data = {
            "text": "QRT",
            "user_screen_name": "carol",
            "qrt": {
                "text": "Original",
                "user_screen_name": "dave",
            },
        }
        result = _parse_vxtwitter(data)
        assert "[Quote @dave: Original]" in result["content"]


# --- fetch_twitter (mocked HTTP) ---

class TestFetchTwitter:
    @pytest.mark.asyncio
    async def test_fxtwitter_success(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "tweet": {
                "text": "Hello",
                "author": {"screen_name": "alice"},
            }
        }
        client = AsyncMock()
        client.get = AsyncMock(return_value=mock_resp)

        result = await fetch_twitter("alice", "123", client)
        assert result["author"] == "alice"
        assert result["content"] == "Hello"
        # Should call fxtwitter first
        call_url = client.get.call_args_list[0][0][0]
        assert "fxtwitter" in call_url

    @pytest.mark.asyncio
    async def test_fallback_to_vxtwitter(self):
        fx_resp = MagicMock()
        fx_resp.status_code = 404

        vx_resp = MagicMock()
        vx_resp.status_code = 200
        vx_resp.json.return_value = {
            "text": "Fallback tweet",
            "user_screen_name": "bob",
        }

        client = AsyncMock()
        client.get = AsyncMock(side_effect=[fx_resp, vx_resp])

        result = await fetch_twitter("bob", "456", client)
        assert result["content"] == "Fallback tweet"
        assert client.get.call_count == 2

    @pytest.mark.asyncio
    async def test_both_fail(self):
        fail_resp = MagicMock()
        fail_resp.status_code = 500

        client = AsyncMock()
        client.get = AsyncMock(return_value=fail_resp)

        result = await fetch_twitter("user", "789", client)
        assert result.get("error") is not None
        assert result["content"] is None


# --- fetch_article (mocked) ---

class TestFetchArticle:
    @pytest.mark.asyncio
    async def test_trafilatura_success(self):
        long_content = " ".join(["word"] * 60)
        mock_result = {"title": "Test Article", "author": "Author", "content": long_content}

        client = AsyncMock()
        with patch("collector.fetcher._trafilatura_extract", return_value=mock_result):
            result = await fetch_article("https://example.com/article", client)

        assert result["title"] == "Test Article"
        assert result["content"] == long_content

    @pytest.mark.asyncio
    async def test_trafilatura_short_falls_back_to_markdown_new(self):
        short_result = {"title": "T", "author": None, "content": "short"}
        md_resp = MagicMock()
        md_resp.status_code = 200
        md_resp.text = "x" * 300  # longer than 200 threshold

        client = AsyncMock()
        client.get = AsyncMock(return_value=md_resp)

        with patch("collector.fetcher._trafilatura_extract", return_value=short_result):
            result = await fetch_article("https://example.com", client)

        assert len(result["content"]) > 200

    @pytest.mark.asyncio
    async def test_both_fail(self):
        client = AsyncMock()
        client.get = AsyncMock(side_effect=Exception("network error"))

        with patch("collector.fetcher._trafilatura_extract", return_value=None):
            result = await fetch_article("https://example.com", client)

        assert result.get("error") is not None or result["content"] is None


# --- _trafilatura_extract (mocked trafilatura internals) ---

class TestTrafilaturaExtract:
    def test_success(self):
        from collector.fetcher import _trafilatura_extract

        mock_meta = MagicMock()
        mock_meta.title = "Article Title"
        mock_meta.author = "John Doe"

        with patch("collector.fetcher.trafilatura") as mock_traf:
            mock_traf.fetch_url.return_value = "<html>content</html>"
            mock_traf.extract.return_value = "Extracted article body text"
            mock_traf.extract_metadata.return_value = mock_meta

            result = _trafilatura_extract("https://example.com/article")

        assert result["title"] == "Article Title"
        assert result["author"] == "John Doe"
        assert result["content"] == "Extracted article body text"
        mock_traf.fetch_url.assert_called_once_with("https://example.com/article")

    def test_fetch_url_returns_none(self):
        from collector.fetcher import _trafilatura_extract

        with patch("collector.fetcher.trafilatura") as mock_traf:
            mock_traf.fetch_url.return_value = None
            result = _trafilatura_extract("https://example.com/dead")

        assert result is None

    def test_extract_returns_none(self):
        from collector.fetcher import _trafilatura_extract

        with patch("collector.fetcher.trafilatura") as mock_traf:
            mock_traf.fetch_url.return_value = "<html>stuff</html>"
            mock_traf.extract.return_value = None
            mock_traf.extract_metadata.return_value = None

            result = _trafilatura_extract("https://example.com")

        assert result["content"] is None
        assert result["title"] is None

    def test_metadata_none(self):
        from collector.fetcher import _trafilatura_extract

        with patch("collector.fetcher.trafilatura") as mock_traf:
            mock_traf.fetch_url.return_value = "<html>page</html>"
            mock_traf.extract.return_value = "Some text"
            mock_traf.extract_metadata.return_value = None

            result = _trafilatura_extract("https://example.com")

        assert result["content"] == "Some text"
        assert result["title"] is None
        assert result["author"] is None


# --- fetch_link_content (dispatcher) ---

class TestFetchLinkContent:
    @pytest.mark.asyncio
    async def test_dispatches_twitter(self):
        with patch("collector.fetcher.fetch_twitter", new_callable=AsyncMock) as mock_ft:
            mock_ft.return_value = {"title": "T", "author": "a", "content": "c"}
            result = await fetch_link_content(
                "https://twitter.com/user/status/123", "twitter"
            )
            mock_ft.assert_called_once()
            assert result["content"] == "c"

    @pytest.mark.asyncio
    async def test_dispatches_article(self):
        with patch("collector.fetcher.fetch_article", new_callable=AsyncMock) as mock_fa:
            mock_fa.return_value = {"title": "Art", "author": None, "content": "body"}
            result = await fetch_link_content("https://example.com", "article")
            mock_fa.assert_called_once()

    @pytest.mark.asyncio
    async def test_exception_returns_error(self):
        with patch("collector.fetcher.classify_url", side_effect=Exception("boom")):
            result = await fetch_link_content(
                "https://twitter.com/u/status/1", "twitter"
            )
            assert result.get("error") is not None
