from __future__ import annotations


def make_deep_link(chat_id: int, message_id: int) -> str:
    """Create a t.me deep link to a specific message in a private group."""
    channel_id = str(chat_id).replace("-100", "", 1)
    return f"https://t.me/c/{channel_id}/{message_id}"


def format_messages_for_recap(
    messages: list[dict],
    links: dict[int, list[dict]],
    images: dict[int, list[dict]],
) -> str:
    """Format messages with reply context, links, and images for LLM input."""
    msg_lookup = {m["telegram_msg_id"]: m for m in messages}

    lines = []
    for m in messages:
        time_str = m["date"][11:16]  # "HH:MM" from ISO datetime
        name = m["display_name"] or m["username"] or "Unknown"

        # Reply context
        reply_ctx = ""
        if m["reply_to_msg_id"] and m["reply_to_msg_id"] in msg_lookup:
            parent = msg_lookup[m["reply_to_msg_id"]]
            parent_name = parent["display_name"] or parent["username"] or "Unknown"
            parent_text = (parent["text"] or "")[:50]
            reply_ctx = f' [replying to {parent_name} "{parent_text}"]'

        text = m["text"] or ""
        line = f"[{time_str}] {name} [msg:{m['telegram_msg_id']}]{reply_ctx}: {text}"

        # Append link content inline
        msg_id = m["id"]
        if msg_id in links:
            for link in links[msg_id]:
                label = link.get("title") or link["url"]
                line += f"\n  [Link: {label}]"
                if link.get("content"):
                    content_preview = link["content"][:800]
                    line += f"\n  {content_preview}"

        # Append image descriptions inline (skip noise images)
        if msg_id in images:
            for img in images[msg_id]:
                if img.get("classification") != "noise" and img.get("description"):
                    line += f"\n  [Image: {img['description']}]"

        lines.append(line)

    return "\n".join(lines)


def get_active_members(messages: list[dict]) -> list[str]:
    """Extract unique display names from messages, ordered by first appearance."""
    seen = set()
    result = []
    for m in messages:
        name = m["display_name"] or m["username"] or "Unknown"
        if name not in seen:
            seen.add(name)
            result.append(name)
    return result
