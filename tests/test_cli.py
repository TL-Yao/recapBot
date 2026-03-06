"""Tests for recap/cli.py — argument parsing and main flow."""
from __future__ import annotations

import sys
from unittest.mock import AsyncMock, patch, MagicMock

import pytest

from recap.cli import main


class TestCliArgParsing:
    def test_default_args(self):
        with patch.object(sys, "argv", ["cli.py"]):
            with patch("recap.cli.asyncio.run") as mock_run:
                main()
                args = mock_run.call_args[0][0].__wrapped__ if hasattr(mock_run.call_args[0][0], '__wrapped__') else None
                # Verify asyncio.run was called (main dispatches to _main)
                mock_run.assert_called_once()

    def test_date_flag(self):
        with patch.object(sys, "argv", ["cli.py", "--date", "2026-03-07"]):
            with patch("recap.cli.asyncio.run") as mock_run:
                main()
                mock_run.assert_called_once()

    def test_lang_en(self):
        with patch.object(sys, "argv", ["cli.py", "--lang", "en"]):
            with patch("recap.cli.asyncio.run") as mock_run:
                main()
                mock_run.assert_called_once()

    def test_send_flag(self):
        with patch.object(sys, "argv", ["cli.py", "--send"]):
            with patch("recap.cli.asyncio.run") as mock_run:
                main()
                mock_run.assert_called_once()

    def test_invalid_lang_exits(self):
        with patch.object(sys, "argv", ["cli.py", "--lang", "fr"]):
            with pytest.raises(SystemExit):
                main()

    def test_all_flags_combined(self):
        with patch.object(sys, "argv", ["cli.py", "--date", "2026-01-15", "--lang", "en", "--send"]):
            with patch("recap.cli.asyncio.run") as mock_run:
                main()
                mock_run.assert_called_once()
