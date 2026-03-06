"""POC: Recap generation pipeline with prompt variations.

Quick-and-dirty test script to validate pipeline design against real/synthetic data.

Usage:
    # Synthetic data, variation D (default/recommended)
    python scripts/poc_recap.py

    # Variation A (baseline)
    python scripts/poc_recap.py --variation A

    # Real data
    python scripts/poc_recap.py --real

    # All variations on synthetic data
    python scripts/poc_recap.py --all-variations

    # OpenRouter instead of claude -p
    python scripts/poc_recap.py --api openrouter

    # Just print the prompt
    python scripts/poc_recap.py --prompt-only
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import subprocess
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
SYNTHETIC_CHAT_ID = -1001234567890
DB_PATH = os.environ.get("DB_PATH", "./data/telrecap.db")
REAL_CHAT_IDS = []
if os.environ.get("GROUP_CHAT_IDS"):
    REAL_CHAT_IDS = [int(x.strip()) for x in os.environ["GROUP_CHAT_IDS"].split(",")]

OUTPUT_DIR = "docs/phase2/recap-output-samples"

# ---------------------------------------------------------------------------
# Prompt Variations
# ---------------------------------------------------------------------------

def _channel_id_from_chat(chat_id: int) -> str:
    """Strip -100 prefix to get channel_id for deep links."""
    return str(chat_id).replace("-100", "", 1)


VARIATION_A = """你是一个 Telegram 群聊日报助手。请根据提供的群聊记录，生成一份中文日报摘要。

## 规则

1. **自动发现话题**：识别当天讨论的主要话题，按重要性排序。不要按时间线逐条翻译。
2. **话题分类**：每个话题标注类别标签，如 [市场动态]、[行业新闻]、[技术讨论]、[公司内部]、[闲聊] 等
3. **链接内容整合**：消息中的 [Link: ...] 内容需融入话题摘要，不要单独列出
4. **图片内容整合**：消息中的 [Image: ...] 描述需在相关话题中提及
5. **过滤噪音**：忽略纯寒暄、表情反应、无实质内容的短回复（如 haha, nice, aight 等）
6. **保留关键观点**：记录群友的重要观点和判断，标注发言人（使用 display_name）
7. **回复链**：消息中的 [replying to ...] 表示回复关系，帮助你理解对话上下文
8. **语言**：输出中文。专有名词（产品名、公司名、人名）保留英文原文
9. **深度链接**：当你引用关键消息时，插入 <a href="https://t.me/c/{CHANNEL_ID}/{MSG_ID}">查看</a>。消息记录中的 [msg:XXXXX] 就是 MSG_ID。每个话题选 1-2 条最关键的消息插入链接即可。

## 输出格式（Telegram HTML）

<b>📋 群聊日报 - {{日期}}</b>

📊 活跃成员 {{人数}} 人 | 话题 {{个数}} 个

━━━━━━━━━━━━━━━

<b>1. [类别] 话题标题</b>
摘要内容...关键观点标注发言人。
重要信息的深度链接 (<a href="...">查看</a>)

<b>2. [类别] 话题标题</b>
...

━━━━━━━━━━━━━━━

💡 <b>值得关注</b>
• 重要事项（如果有）"""

VARIATION_D = """你是一个 Telegram 群聊日报助手。请根据提供的群聊记录，生成一份中文日报摘要。

## 规则

1. **自动发现话题**：识别当天讨论的主要话题，按重要性排序。不要按时间线逐条翻译。
2. **话题分类**：标注 [市场动态]、[行业新闻]、[技术讨论]、[公司内部]、[闲聊] 等
3. **分层展示**：
   - 重要话题（有实质性信息、决策、新闻）：完整展示摘要和关键观点
   - 次要话题（日常闲聊、简短交互）：使用 <blockquote expandable>一句话概述</blockquote> 折叠展示
   - 判断标准：如果一个话题被删除后读者不会错过任何重要信息，那它就是次要话题
4. **链接整合**：[Link: ...] 内容融入话题摘要。核心要点在正文中，补充细节可折叠
5. **图片整合**：[Image: ...] 描述在相关话题中自然提及
6. **噪音过滤**：忽略纯寒暄、表情反应、无实质短回复（haha, nice, ok, aight, 👍 等）
7. **观点归属**：记录重要观点和判断，标注发言人（display_name）
8. **回复链理解**：[replying to ...] 帮助理解对话上下文和话题归属
9. **连续消息合并**：同一人的连续消息视为一段完整发言，概括核心观点即可
10. **争论处理**：如果两人有长时间争论，用 2-3 句概括核心分歧和各自立场，不逐轮引用
11. **深度链接**：引用关键消息时插入 <a href="https://t.me/c/{CHANNEL_ID}/{MSG_ID}">查看</a>。[msg:XXXXX] 就是 MSG_ID。每个话题 1-2 条。

## 语言风格

- 语调：简洁专业的信息通报，像写给同事的内部简报
- 不要使用过于正式的官方用语（避免"综上所述"、"据悉"、"本群"）
- 不要逐句翻译，提取要点用自然中文表述
- 保留行业术语原文：crypto/Web3 术语、产品名、公司名
- 俚语/缩写保留原文并首次简注：cmi (can't make it), otw (on the way)
- 英文原话有表现力时可引用：'advait 形容这次 "pretty brutal"'
- 数字保留原始格式：$85k, 300%, 5.4

## 输出格式（Telegram HTML，不要用 Markdown）

<b>📋 群聊日报 - {{日期}}</b>

📊 活跃成员 {{人数}} 人 | 话题 {{个数}} 个

━━━━━━━━━━━━━━━

<b>1. [类别] 话题标题</b>
摘要内容...发言人观点 (<a href="https://t.me/c/CHANNEL_ID/MSG_ID">查看</a>)。

<b>2. [类别] 话题标题</b>
摘要内容...

<blockquote expandable>📌 次要话题
<b>[闲聊] 标题</b> - 一句话概述
</blockquote>

━━━━━━━━━━━━━━━

💡 <b>值得关注</b>
• 重要行动项或需跟进的信息"""

VARIATIONS = {
    "A": VARIATION_A,
    "D": VARIATION_D,
}


def get_system_prompt(variation: str, chat_id: int) -> str:
    """Get system prompt for a variation, with CHANNEL_ID substituted."""
    channel_id = _channel_id_from_chat(chat_id)
    template = VARIATIONS[variation]
    return template.replace("{CHANNEL_ID}", channel_id)


# ---------------------------------------------------------------------------
# Data layer
# ---------------------------------------------------------------------------

def query_messages(db_path: str, chat_id: int, date_str: str) -> dict:
    """Query messages + links + images for a given chat_id and date."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    date_start = f"{date_str}T00:00:00"
    date_end = f"{date_str}T23:59:59"

    rows = conn.execute(
        """SELECT id, telegram_msg_id, user_id, username, display_name,
                  text, date, reply_to_msg_id
           FROM messages
           WHERE chat_id = ? AND date >= ? AND date <= ? AND is_noise = 0
           ORDER BY date ASC""",
        (chat_id, date_start, date_end),
    ).fetchall()

    messages = [dict(r) for r in rows]
    msg_ids = [m["id"] for m in messages]

    if not msg_ids:
        conn.close()
        return {"messages": [], "links": {}, "images": {}}

    placeholders = ",".join("?" * len(msg_ids))

    link_rows = conn.execute(
        f"""SELECT message_id, url, link_type, title, content
            FROM links WHERE message_id IN ({placeholders}) AND fetch_status='done'""",
        msg_ids,
    ).fetchall()

    links: dict[int, list[dict]] = {}
    for r in link_rows:
        r = dict(r)
        links.setdefault(r["message_id"], []).append(r)

    img_rows = conn.execute(
        f"""SELECT message_id, classification, description
            FROM images WHERE message_id IN ({placeholders}) AND process_status='done'""",
        msg_ids,
    ).fetchall()

    images: dict[int, list[dict]] = {}
    for r in img_rows:
        r = dict(r)
        images.setdefault(r["message_id"], []).append(r)

    conn.close()
    return {"messages": messages, "links": links, "images": images}


# ---------------------------------------------------------------------------
# Formatter with [msg:ID] annotations for deep links
# ---------------------------------------------------------------------------

def format_messages_for_recap(data: dict) -> str:
    """Format messages with [msg:ID] annotations, reply context, links, images."""
    messages = data["messages"]
    links = data["links"]
    images = data["images"]

    msg_lookup = {m["telegram_msg_id"]: m for m in messages}

    lines = []
    for m in messages:
        ts = m["date"]
        time_str = ts[11:16] if len(ts) > 16 else ts
        name = m["display_name"] or m["username"] or "Unknown"
        msg_id_tag = f" [msg:{m['telegram_msg_id']}]"

        # Reply context
        reply_ctx = ""
        if m["reply_to_msg_id"] and m["reply_to_msg_id"] in msg_lookup:
            parent = msg_lookup[m["reply_to_msg_id"]]
            parent_name = parent["display_name"] or parent["username"]
            parent_text = (parent["text"] or "")[:50]
            reply_ctx = f' [replying to {parent_name} "{parent_text}"]'

        text = m["text"] or ""
        line = f"[{time_str}] {name}{msg_id_tag}{reply_ctx}: {text}"

        # Inline link content
        db_id = m["id"]
        if db_id in links:
            for link in links[db_id]:
                if link.get("content"):
                    content_preview = link["content"][:800]
                    line += f"\n  [Link: {link.get('title') or link['url']}]\n  {content_preview}"
                elif link.get("title"):
                    line += f"\n  [Link: {link['title']}]"

        # Inline image description
        if db_id in images:
            for img in images[db_id]:
                cls = img.get("classification", "")
                if cls not in ("noise", "sticker"):
                    line += f"\n  [Image: {img.get('description', 'no description')}]"

        lines.append(line)

    return "\n".join(lines)


def build_user_prompt(data: dict, date_str: str, chat_id: int,
                      chat_name: str = "Tech Group") -> str:
    """Build user prompt with metadata + formatted messages."""
    messages = data["messages"]
    formatted = format_messages_for_recap(data)

    members = set()
    for m in messages:
        name = m["display_name"] or m["username"] or "Unknown"
        members.add(name)

    channel_id = _channel_id_from_chat(chat_id)

    return f"""# 群聊记录 - {date_str}

群名：{chat_name}
消息数：{len(messages)} 条（已过滤噪音消息）
活跃成员：{', '.join(sorted(members))}
CHANNEL_ID: {channel_id}

---

{formatted}"""


# ---------------------------------------------------------------------------
# LLM invocation
# ---------------------------------------------------------------------------

def call_claude_cli(system_prompt: str, user_prompt: str) -> str:
    filtered_env = {
        k: v for k, v in os.environ.items()
        if not k.startswith("CLAUDECODE") and not k.startswith("CLAUDE_CODE_")
    }

    print(f"  Calling claude -p (input: ~{len(user_prompt)} chars)...")
    start = time.time()

    proc = subprocess.run(
        ["claude", "-p", "--system-prompt", system_prompt, "--output-format", "text"],
        input=user_prompt,
        capture_output=True,
        text=True,
        env=filtered_env,
        timeout=180,
    )

    elapsed = time.time() - start
    print(f"  claude -p completed in {elapsed:.1f}s")

    if proc.returncode != 0:
        raise RuntimeError(f"claude -p failed (rc={proc.returncode}): {proc.stderr[:500]}")

    return proc.stdout.strip()


def call_openrouter(system_prompt: str, user_prompt: str) -> str:
    import httpx

    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY not set in .env")

    print(f"  Calling OpenRouter API (input: ~{len(user_prompt)} chars)...")
    start = time.time()

    resp = httpx.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": "anthropic/claude-sonnet-4",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": 4000,
            "temperature": 0.3,
        },
        timeout=180,
    )

    elapsed = time.time() - start
    print(f"  OpenRouter completed in {elapsed:.1f}s")

    resp.raise_for_status()
    result = resp.json()
    return result["choices"][0]["message"]["content"].strip()


# ---------------------------------------------------------------------------
# Run one test
# ---------------------------------------------------------------------------

def run_test(chat_id: int, date_str: str, variation: str, api: str,
             db_path: str, chat_name: str, output_path: str | None = None,
             prompt_only: bool = False) -> dict | None:
    """Run a single recap test. Returns stats dict or None if prompt_only."""

    system_prompt = get_system_prompt(variation, chat_id)

    print(f"\n{'='*60}")
    print(f"  Variation: {variation} | Chat: {chat_name} | API: {api}")
    print(f"{'='*60}")

    # Query
    print("[1/3] Querying messages...")
    data = query_messages(db_path, chat_id, date_str)
    msg_count = len(data["messages"])
    link_count = sum(len(v) for v in data["links"].values())
    img_count = sum(len(v) for v in data["images"].values())
    print(f"  Found: {msg_count} messages, {link_count} links, {img_count} images")

    if msg_count == 0:
        print("  No messages found.")
        return None

    # Format
    print("[2/3] Formatting prompt...")
    user_prompt = build_user_prompt(data, date_str, chat_id, chat_name)
    print(f"  Prompt length: {len(user_prompt)} chars")

    if prompt_only:
        print("\nSYSTEM PROMPT:")
        print(system_prompt[:500] + "...")
        print(f"\nUSER PROMPT ({len(user_prompt)} chars):")
        print(user_prompt[:1000] + "...")
        return None

    # Generate
    print("[3/3] Generating recap...")
    start = time.time()
    if api == "claude-cli":
        recap = call_claude_cli(system_prompt, user_prompt)
    else:
        recap = call_openrouter(system_prompt, user_prompt)
    total_time = time.time() - start

    # Output
    print(f"\n{'='*60}")
    print("GENERATED RECAP:")
    print(f"{'='*60}")
    print(recap)
    print(f"{'='*60}")

    recap_len = len(recap)
    over_limit = recap_len > 4096
    print(f"\nStats:")
    print(f"  Length: {recap_len} chars {'⚠️ OVER 4096' if over_limit else '✓ OK'}")
    print(f"  Time:  {total_time:.1f}s")

    # Check for deep links
    deep_link_count = recap.count("t.me/c/")
    print(f"  Deep links: {deep_link_count}")

    # Check HTML vs Markdown leaks
    md_leaks = []
    if "**" in recap:
        md_leaks.append("**bold**")
    if recap.count("###") > 0:
        md_leaks.append("### headers")
    if "[" in recap and "](" in recap:
        md_leaks.append("[link](url)")
    if md_leaks:
        print(f"  ⚠️ Markdown leaks: {', '.join(md_leaks)}")
    else:
        print(f"  HTML format: ✓ clean")

    # Save
    if output_path:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        ext = os.path.splitext(output_path)[1]
        with open(output_path, "w") as f:
            if ext == ".html":
                # Write raw HTML for visual inspection
                f.write(f"<!-- Variation: {variation} | Chat: {chat_name} | "
                        f"API: {api} | Generated: {datetime.now().isoformat()} -->\n")
                f.write(f"<!-- Messages: {msg_count} | Links: {link_count} | "
                        f"Images: {img_count} | Length: {recap_len} -->\n\n")
                f.write(recap)
            else:
                f.write(f"# Recap Output - Variation {variation}\n\n")
                f.write(f"- Chat: {chat_name} (ID: {chat_id})\n")
                f.write(f"- Date: {date_str}\n")
                f.write(f"- Messages: {msg_count}, Links: {link_count}, Images: {img_count}\n")
                f.write(f"- API: {api}\n")
                f.write(f"- Length: {recap_len} chars\n")
                f.write(f"- Deep links: {deep_link_count}\n")
                f.write(f"- Time: {total_time:.1f}s\n")
                f.write(f"- Generated: {datetime.now().isoformat()}\n\n---\n\n")
                f.write(recap)
        print(f"  Saved to: {output_path}")

    return {
        "variation": variation,
        "chat_name": chat_name,
        "api": api,
        "msg_count": msg_count,
        "link_count": link_count,
        "recap_len": recap_len,
        "deep_links": deep_link_count,
        "time": total_time,
        "md_leaks": md_leaks,
        "over_limit": over_limit,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="POC: Recap generation with prompt variations")
    parser.add_argument("--real", action="store_true", help="Use real chat data")
    parser.add_argument("--chat-id", type=int, help="Override chat_id")
    parser.add_argument("--date", default="2026-03-06", help="Date (YYYY-MM-DD)")
    parser.add_argument("--db-path", default=DB_PATH)
    parser.add_argument("--variation", "-v", choices=["A", "D"], default="D",
                        help="Prompt variation (default: D)")
    parser.add_argument("--all-variations", action="store_true",
                        help="Run all variations and save outputs")
    parser.add_argument("--api", choices=["claude-cli", "openrouter"], default="claude-cli")
    parser.add_argument("--output", "-o", help="Save output to file")
    parser.add_argument("--prompt-only", action="store_true")
    args = parser.parse_args()

    # Determine chat_id
    if args.chat_id:
        chat_id = args.chat_id
    elif args.real and REAL_CHAT_IDS:
        chat_id = REAL_CHAT_IDS[0]
    else:
        chat_id = SYNTHETIC_CHAT_ID

    chat_name = "recapTestGroup" if chat_id == SYNTHETIC_CHAT_ID else "cdc young talent sg"

    if args.all_variations:
        # Run all variations on the current dataset
        results = []
        data_label = "real" if args.real else "synthetic"
        for var in ["A", "D"]:
            output_path = f"{OUTPUT_DIR}/{data_label}-var{var}.html"
            r = run_test(chat_id, args.date, var, args.api, args.db_path,
                        chat_name, output_path)
            if r:
                results.append(r)

        # Summary table
        if results:
            print(f"\n\n{'='*70}")
            print("COMPARISON SUMMARY")
            print(f"{'='*70}")
            print(f"{'Var':<5} {'Len':>6} {'Links':>6} {'Time':>7} {'Limit':>8} {'HTML':>10}")
            print("-" * 50)
            for r in results:
                limit_ok = "✓" if not r["over_limit"] else "⚠️ OVER"
                html_ok = "✓ clean" if not r["md_leaks"] else "⚠️ leaks"
                print(f"{r['variation']:<5} {r['recap_len']:>6} {r['deep_links']:>6} "
                      f"{r['time']:>6.1f}s {limit_ok:>8} {html_ok:>10}")
    else:
        # Single run
        output_path = args.output
        run_test(chat_id, args.date, args.variation, args.api, args.db_path,
                chat_name, output_path, args.prompt_only)


if __name__ == "__main__":
    main()
