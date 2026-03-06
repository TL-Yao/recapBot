"""Tests for forwarded message handling in collector/bot.py."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from collector.bot import handle_message


def _make_update(msg_id, chat_id, user, text, forward_origin=None, reply_to=None):
    """Build a mock Update with the given parameters."""
    msg = MagicMock()
    msg.message_id = msg_id
    msg.chat_id = chat_id
    msg.text = text
    msg.caption = None
    msg.photo = None
    msg.date = MagicMock()
    msg.date.isoformat.return_value = "2026-03-07T10:00:00+00:00"
    msg.from_user = user
    msg.forward_origin = forward_origin
    msg.reply_to_message = reply_to

    update = MagicMock()
    update.effective_message = msg
    return update


def _make_user(user_id, username, full_name):
    user = MagicMock()
    user.id = user_id
    user.username = username
    user.full_name = full_name
    return user


@pytest.mark.asyncio
class TestForwardedMessageHandling:
    @patch("collector.bot.config")
    @patch("collector.bot.save_message", new_callable=AsyncMock)
    @patch("collector.bot.save_link", new_callable=AsyncMock)
    async def test_forwarded_message_uses_original_sender(
        self, mock_save_link, mock_save_msg, mock_config
    ):
        mock_config.GROUP_CHAT_IDS = [-1001234567890]
        mock_save_msg.return_value = 1

        forwarder = _make_user(111, "forwarder", "The Forwarder")
        original_sender = _make_user(222, "original", "Original Author")

        # Simulate MessageOriginUser
        from telegram import MessageOriginUser
        forward_origin = MagicMock(spec=MessageOriginUser)
        forward_origin.sender_user = original_sender

        update = _make_update(
            msg_id=500, chat_id=-1001234567890,
            user=forwarder, text="Forwarded content here",
            forward_origin=forward_origin,
        )

        context = MagicMock()
        context.bot_data = {"db": AsyncMock()}

        await handle_message(update, context)

        mock_save_msg.assert_called_once()
        saved = mock_save_msg.call_args[0][1]
        assert saved["user_id"] == 222
        assert saved["username"] == "original"
        assert saved["display_name"] == "Original Author"

    @patch("collector.bot.config")
    @patch("collector.bot.save_message", new_callable=AsyncMock)
    @patch("collector.bot.save_link", new_callable=AsyncMock)
    async def test_non_forwarded_message_uses_from_user(
        self, mock_save_link, mock_save_msg, mock_config
    ):
        mock_config.GROUP_CHAT_IDS = [-1001234567890]
        mock_save_msg.return_value = 1

        sender = _make_user(333, "sender", "Normal Sender")

        update = _make_update(
            msg_id=501, chat_id=-1001234567890,
            user=sender, text="Regular message",
            forward_origin=None,
        )

        context = MagicMock()
        context.bot_data = {"db": AsyncMock()}

        await handle_message(update, context)

        mock_save_msg.assert_called_once()
        saved = mock_save_msg.call_args[0][1]
        assert saved["user_id"] == 333
        assert saved["username"] == "sender"
        assert saved["display_name"] == "Normal Sender"
