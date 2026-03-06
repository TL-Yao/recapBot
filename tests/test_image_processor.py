"""Tests for image classifier response parsing in collector/image_processor.py."""
from __future__ import annotations

import pytest

from collector.image_processor import _parse_classification


class TestParseClassification:
    def test_standard_meme(self):
        text = "TYPE: meme\nDESC: 一个搞笑的猫咪表情包"
        result = _parse_classification(text)
        assert result["classification"] == "meme"
        assert result["description"] == "一个搞笑的猫咪表情包"

    def test_meaningful(self):
        text = "TYPE: meaningful\nDESC: BTC价格走势图，显示近一周上涨趋势"
        result = _parse_classification(text)
        assert result["classification"] == "meaningful"
        assert "BTC" in result["description"]

    def test_noise(self):
        text = "TYPE: noise\nDESC: 一个空白图片"
        result = _parse_classification(text)
        assert result["classification"] == "noise"

    def test_case_insensitive_type(self):
        text = "type: Meme\nDESC: funny image"
        result = _parse_classification(text)
        assert result["classification"] == "meme"

    def test_case_insensitive_desc(self):
        text = "TYPE: meaningful\ndesc: a chart"
        result = _parse_classification(text)
        assert result["description"] == "a chart"

    def test_extra_whitespace(self):
        text = "  TYPE:   meme  \n  DESC:   description here  "
        result = _parse_classification(text)
        assert result["classification"] == "meme"
        assert result["description"] == "description here"

    def test_unknown_type_defaults_to_meaningful(self):
        text = "TYPE: unknown_category\nDESC: something"
        result = _parse_classification(text)
        assert result["classification"] == "meaningful"

    def test_missing_type_defaults_to_meaningful(self):
        text = "DESC: just a description"
        result = _parse_classification(text)
        assert result["classification"] == "meaningful"

    def test_missing_desc(self):
        text = "TYPE: noise"
        result = _parse_classification(text)
        assert result["classification"] == "noise"
        assert result["description"] == ""

    def test_empty_input(self):
        result = _parse_classification("")
        assert result["classification"] == "meaningful"
        assert result["description"] == ""

    def test_multiline_with_extra_content(self):
        text = "Here is my analysis:\nTYPE: meme\nDESC: 一个表情包\nSome extra text"
        result = _parse_classification(text)
        assert result["classification"] == "meme"
        assert result["description"] == "一个表情包"

    def test_desc_with_colon(self):
        text = "TYPE: meaningful\nDESC: 图表显示: ETH/BTC 交易对走势"
        result = _parse_classification(text)
        assert "ETH/BTC" in result["description"]
