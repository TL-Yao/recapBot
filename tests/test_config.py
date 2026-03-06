"""Tests for config.py — ENV_FILE support."""
from __future__ import annotations

import importlib
import os
import tempfile

import pytest


class TestEnvFileConfig:
    def test_env_file_override(self, tmp_path):
        """Verify config.py reads from ENV_FILE when set."""
        env_file = tmp_path / ".env.test"
        env_file.write_text(
            "BOT_TOKEN=test-token-123\n"
            "GROUP_CHAT_IDS=-1001111111111\n"
            "RECAP_CHAT_ID=-1001111111111\n"
            "DB_PATH=./data/test.db\n"
        )

        # Clear any cached env vars and set ENV_FILE
        env_backup = {}
        keys_to_clear = ["BOT_TOKEN", "GROUP_CHAT_IDS", "RECAP_CHAT_ID",
                         "CHANNEL_ID", "OPENROUTER_API_KEY", "DB_PATH", "IMAGE_DIR"]
        for k in keys_to_clear:
            if k in os.environ:
                env_backup[k] = os.environ.pop(k)

        os.environ["ENV_FILE"] = str(env_file)

        try:
            import config
            importlib.reload(config)

            assert config.BOT_TOKEN == "test-token-123"
            assert config.GROUP_CHAT_IDS == [-1001111111111]
            assert config.DB_PATH == "./data/test.db"
        finally:
            # Restore original env
            os.environ.pop("ENV_FILE", None)
            for k, v in env_backup.items():
                os.environ[k] = v
            importlib.reload(config)
