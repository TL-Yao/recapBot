# Phase 2: Recap Generation Pipeline Design

**Date:** 2026-03-06
**Status:** Draft

---

## 1. Overview

Generate a daily Chinese recap from collected Telegram group messages, fetched link content, and classified images. The recap should identify topics, filter noise, attribute opinions to speakers, and produce a structured, readable summary.

**Constraints:**
- LLM backend: `claude -p` via subprocess (zero cost on subscription)
- Input scale: ~50-500 messages/day per group
- Output: Chinese, structured markdown, sent to Telegram channel
- Latency target: <60 seconds total

---

## 2. Noise Separation Strategy

### Current State
Rule-based `is_noise()` in `bot.py` catches:
- Empty/None text
- Messages < 5 chars
- Pure emoji sequences
- Known noise words (gm, gn, ok, lol, etc.)

**Effectiveness:** From real data — 5/73 messages flagged as noise. But many non-noise messages are still low-value (e.g., "niceeeee", "aight", "HAHAHAAH", "oh fak").

### Recommendation: Two-Layer Noise Filtering

**Layer 1: Enhanced Rule-Based (at collection time, existing `is_noise()`)**

Keep current rules with one critical fix:

**Bug: `len(text) < 5` falsely flags short Chinese messages.** Chinese characters carry much more semantic density than English — "涨了" (2 chars, "it's up"), "买了" (2 chars, "bought it"), "不行" (2 chars, "no good") are all meaningful. Fix: replace the raw character length check with a language-aware rule — only apply the <5 char rule to ASCII-only messages, or drop it entirely and rely on the noise word list + emoji check.

Additional enhancements:
- Messages that are pure laughter variants: regex `^[ha]+$`, `^lo+l$`, `^lma+o$` (case-insensitive)
- Messages that are just a username mention with no other content: `^@\w+$`
- Single-word reactions: expand `NOISE_WORDS` with common reactions

This runs at message collection time and is stored in `is_noise` column. **No LLM needed here.**

**Layer 2: LLM-Based Filtering (at recap time, in the prompt)**

Do NOT add a separate LLM classification pass. Instead, instruct the recap LLM to:
- Ignore low-value messages (reactions, laughter, acknowledgments)
- Only surface messages that contribute substantive information or opinions

This is already handled well by the Phase 0 prompt ("过滤噪音：忽略纯寒暄、纯表情、无实质内容的短回复"). The LLM naturally filters these when generating the recap.

**Why NOT a separate LLM noise classification step:**
- Extra API call / latency / cost for marginal benefit
- The recap LLM already does this implicitly
- Risk of filtering out context-dependent messages that seem noisy in isolation but matter in context (e.g., "oh fak" as a reply to important news)
- Rule-based pre-filter + LLM in-prompt filtering is sufficient

### Data Query for Recap Input

```sql
SELECT m.*,
       l.url, l.link_type, l.title as link_title, l.content as link_content,
       i.classification as img_class, i.description as img_desc
FROM messages m
LEFT JOIN links l ON l.message_id = m.id AND l.fetch_status = 'done'
LEFT JOIN images i ON i.message_id = m.id AND i.process_status = 'done'
WHERE m.chat_id = ?
  AND m.date >= ? AND m.date < ?
  AND m.is_noise = 0
ORDER BY m.date ASC
```

Filter out `is_noise=1` at query time. Let the LLM handle the rest.

---

## 3. Pipeline Design

### Recommended: Adaptive Single-Pass with Overflow Fallback

**Primary path (< ~300 messages after noise filter):** One-shot generation.
**Overflow path (> ~300 messages):** Chunk + merge.

#### Why One-Shot for Normal Volume

From Phase 0 results:
- ~80 mock messages produced excellent quality (9.5/10)
- `claude -p` handles ~2000 input tokens effortlessly
- 300 messages * ~30 tokens/msg = ~9000 tokens — well within Claude's context window
- Adding fetched content: ~10-20 links * ~500 tokens each = ~5000-10000 tokens
- Total: ~15-20K tokens, easily handled in one pass

Multi-step pipelines (cluster → summarize → synthesize) add:
- 2-3x latency
- Complexity in managing intermediate state
- Risk of information loss between steps
- Unnecessary for typical group chat volumes

#### Overflow Path (> 300 messages)

For unusually active days, split into time-based chunks:

```
Step 1: Split messages into ~250-message chunks by timestamp
Step 2: Generate per-chunk topic extractions (parallel subprocess calls)
Step 3: Merge topic extractions into final recap
```

This should be rare. Build the one-shot path first, add overflow later if needed.

### Pipeline Architecture

```
┌─────────────────────────────────────────────────┐
│                  Recap Trigger                   │
│  (scheduled daily / manual /recap command)       │
└──────────────────────┬──────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────┐
│              Data Assembly                       │
│  1. Query messages (is_noise=0, date range)      │
│  2. Join fetched link content                    │
│  3. Join image classifications                   │
│  4. Resolve reply chains                         │
│  5. Format into structured text block            │
└──────────────────────┬──────────────────────────┘
                       │
                       ▼
              ┌────────┴────────┐
              │ msg_count > 300? │
              └───┬─────────┬───┘
                  │no       │yes
                  ▼         ▼
          ┌───────────┐ ┌──────────────┐
          │ One-shot  │ │ Chunk+Merge  │
          │ Recap     │ │ (future)     │
          └─────┬─────┘ └──────┬───────┘
                │              │
                ▼              ▼
┌─────────────────────────────────────────────────┐
│              Output Formatting                   │
│  1. Validate markdown structure                  │
│  2. Truncate if > Telegram limit (4096 chars)    │
│  3. Send to CHANNEL_ID or RECAP_CHAT_ID          │
└─────────────────────────────────────────────────┘
```

---

## 4. Multi-Topic & Thread Handling

### The Problem

Group chats have interleaved conversations. From real data, we see:
- Office/work logistics thread (advait, Darren, Crystal)
- Layoffs/personnel discussion (advait, james, Crystal)
- Cursor/dev tools thread (james, advait, Sanjay)
- Crypto industry news thread (Crystal, advait)
- Claude 5.4 testing thread (Crystal, Sanjay)

These overlap temporally and participants switch between topics mid-conversation.

### Strategy: Reply-Chain Enrichment + LLM Topic Discovery

**Do NOT attempt programmatic topic clustering.** Here's why:
- Embedding-based clustering needs a vector model (adds dependency, cost, latency)
- Temporal clustering fails because topics interleave
- Keyword-based clustering is fragile for casual chat
- The LLM is already excellent at identifying topics from raw chat (9/10 in Phase 0)

**Instead, enrich the input with reply-chain context so the LLM can better follow threads:**

#### Reply Chain Resolution

When formatting messages for the LLM, inline reply context:

```
[12:43] Darren: Means u got fired
[12:43] james: are u srs
[12:44] Crystal: ay no lahh
[12:52] advait: is everyone clueless
[13:02] Crystal [replying to advait "is everyone clueless"]: i'd reckon most are
```

This gives the LLM explicit thread signals without requiring us to do clustering.

#### Implementation

```python
def format_messages_for_recap(messages: list[dict], links: dict, images: dict) -> str:
    """Format messages with reply context, links, and images for LLM input."""
    # Build lookup: telegram_msg_id -> message
    msg_lookup = {m["telegram_msg_id"]: m for m in messages}

    lines = []
    for m in messages:
        time = m["date"][11:16]  # HH:MM
        name = m["display_name"] or m["username"] or "Unknown"

        # Reply context
        reply_ctx = ""
        if m["reply_to_msg_id"] and m["reply_to_msg_id"] in msg_lookup:
            parent = msg_lookup[m["reply_to_msg_id"]]
            parent_name = parent["display_name"] or parent["username"]
            parent_text = (parent["text"] or "")[:50]
            reply_ctx = f' [replying to {parent_name} "{parent_text}"]'

        text = m["text"] or ""
        line = f"[{time}] {name}{reply_ctx}: {text}"

        # Append link content inline
        msg_id = m["id"]
        if msg_id in links:
            for link in links[msg_id]:
                if link["content"]:
                    content_preview = link["content"][:800]
                    line += f"\n  [Link: {link.get('title') or link['url']}]\n  {content_preview}"

        # Append image description inline
        if msg_id in images:
            for img in images[msg_id]:
                if img["classification"] != "noise":
                    line += f"\n  [Image: {img['description']}]"

        lines.append(line)

    return "\n".join(lines)
```

---

## 5. Prompt Engineering

### System Prompt (via `--system-prompt`)

```
你是一个 Telegram 群聊日报助手。请根据提供的群聊记录，生成一份中文日报摘要。

## 规则

1. **自动发现话题**：识别当天讨论的主要话题，按重要性排序。不要按时间线逐条翻译。
2. **话题分类**：每个话题标注类别标签，如 [市场动态]、[行业新闻]、[技术讨论]、[公司内部]、[闲聊] 等
3. **链接内容整合**：消息中的 [Link: ...] 内容需融入话题摘要，不要单独列出
4. **图片内容整合**：消息中的 [Image: ...] 描述需在相关话题中提及
5. **过滤噪音**：忽略纯寒暄、表情反应、无实质内容的短回复（如 haha, nice, aight 等）
6. **保留关键观点**：记录群友的重要观点和判断，标注发言人（使用 display_name）
7. **回复链**：消息中的 [replying to ...] 表示回复关系，帮助你理解对话上下文
8. **语言**：输出中文。专有名词（产品名、公司名、人名）保留英文原文
```

### User Prompt Template

```
# 群聊记录 - {date}

群名：{chat_name}
消息数：{total_count} 条（已过滤噪音消息）
活跃成员：{active_members}

---

{formatted_messages}
```

### Output Format (in system prompt, continued)

```
## 输出格式

# 📋 群聊日报 - {日期}

## 📊 今日概览
- 活跃成员：{人数}人
- 主要话题：{个数}个

## 主要话题

### 1. [类别] 话题标题
摘要内容...
- 关键观点/信息点（标注发言人）

### 2. [类别] 话题标题
...

## 💡 值得关注
（特别重要或有后续影响的信息，如果没有可省略此节）
```

---

## 6. LLM Invocation

### Method: `claude -p` via subprocess

From Phase 0 findings, this works and costs nothing on subscription.

```python
import subprocess
import os

async def generate_recap(system_prompt: str, user_prompt: str) -> str:
    """Call claude -p in subprocess, return recap text."""
    filtered_env = {k: v for k, v in os.environ.items()
                    if not k.startswith('CLAUDECODE')
                    and not k.startswith('CLAUDE_CODE_')}

    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _run_claude,
                                         system_prompt, user_prompt, filtered_env)
    return result

def _run_claude(system_prompt: str, user_prompt: str, env: dict) -> str:
    proc = subprocess.run(
        ['claude', '-p', '--system-prompt', system_prompt, '--output-format', 'text'],
        input=user_prompt,
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"claude -p failed: {proc.stderr}")
    return proc.stdout.strip()
```

### Future: API Fallback

If `claude -p` becomes unreliable or we need more control (structured output, streaming), switch to OpenRouter API with Claude model. The prompt stays identical — only the invocation method changes.

---

## 7. Output & Delivery

### Telegram Message Limits
- Max message length: 4096 characters
- Supports Markdown (MarkdownV2) and HTML formatting
- For long recaps: split into multiple messages at section boundaries

### Delivery Logic

```python
async def send_recap(bot, chat_id: int, recap_text: str):
    """Send recap to Telegram, splitting if needed."""
    if len(recap_text) <= 4096:
        await bot.send_message(chat_id, recap_text, parse_mode="Markdown")
    else:
        # Split at ## headers
        sections = recap_text.split("\n## ")
        current = sections[0]
        for section in sections[1:]:
            chunk = "\n## " + section
            if len(current) + len(chunk) <= 4096:
                current += chunk
            else:
                await bot.send_message(chat_id, current, parse_mode="Markdown")
                current = chunk
        if current:
            await bot.send_message(chat_id, current, parse_mode="Markdown")
```

### Scheduling

Add a daily scheduled job using `python-telegram-bot`'s `JobQueue`:

```python
from telegram.ext import Application

async def daily_recap_job(context: ContextTypes.DEFAULT_TYPE):
    # 1. Query today's messages for RECAP_CHAT_ID
    # 2. Format messages with links/images
    # 3. Generate recap via claude -p
    # 4. Send to CHANNEL_ID (or RECAP_CHAT_ID if no channel)
    pass

# In post_init:
app.job_queue.run_daily(daily_recap_job, time=datetime.time(hour=23, minute=0))
```

Also support manual trigger via bot command `/recap`.

---

## 8. New Files & Modifications

### New Files

| File | Purpose |
|------|---------|
| `recap/generator.py` | Core pipeline: data assembly, prompt building, LLM call |
| `recap/formatter.py` | Message formatting with reply chains, links, images |
| `recap/sender.py` | Telegram delivery with split logic |

### Modified Files

| File | Change |
|------|--------|
| `db/store.py` | Add `get_messages_for_recap()` query (joins messages+links+images) |
| `collector/bot.py` | Add `/recap` command handler, daily job scheduling |
| `config.py` | No changes needed (RECAP_CHAT_ID and CHANNEL_ID already exist) |

### DB Store: New Query

```python
async def get_messages_for_recap(db, chat_id: int, date_start: str, date_end: str) -> dict:
    """Get messages with joined links and images for recap generation."""
    messages = await db.execute_fetchall(
        """SELECT id, telegram_msg_id, user_id, username, display_name,
                  text, date, reply_to_msg_id
           FROM messages
           WHERE chat_id = ? AND date >= ? AND date < ? AND is_noise = 0
           ORDER BY date ASC""",
        (chat_id, date_start, date_end)
    )

    msg_ids = [m[0] for m in messages]
    if not msg_ids:
        return {"messages": [], "links": {}, "images": {}}

    placeholders = ",".join("?" * len(msg_ids))

    links = await db.execute_fetchall(
        f"""SELECT message_id, url, link_type, title, content
            FROM links WHERE message_id IN ({placeholders}) AND fetch_status='done'""",
        msg_ids
    )

    images = await db.execute_fetchall(
        f"""SELECT message_id, classification, description
            FROM images WHERE message_id IN ({placeholders}) AND process_status='done'""",
        msg_ids
    )

    return {
        "messages": [dict(zip([...], m)) for m in messages],
        "links": _group_by_msg_id(links),
        "images": _group_by_msg_id(images),
    }
```

---

## 9. Task Breakdown

### For backend-dev:

1. **`db/store.py`**: Add `get_messages_for_recap()` — query messages+links+images for a date range
2. **`recap/formatter.py`**: Format messages with reply chain resolution, inline link content, inline image descriptions
3. **`recap/generator.py`**: Assemble prompt, call `claude -p`, return recap text
4. **`recap/sender.py`**: Send recap to Telegram with message splitting
5. **`collector/bot.py`**: Add `/recap` command handler and daily job scheduling
6. **Tests**: Unit tests for formatter (reply chains, link inlining, edge cases), mock tests for generator

### Priority Order:
1. formatter.py (pure logic, testable)
2. store.py query (data layer)
3. generator.py (LLM integration)
4. sender.py (delivery)
5. bot.py integration (wiring)

---

## 10. Edge Cases & Error Handling

| Scenario | Handling |
|----------|----------|
| No messages for the day | Skip recap, log info, optionally notify "今日无消息" |
| All messages are noise | Same as no messages |
| `claude -p` timeout (>120s) | Retry once. If still fails, log error, send "日报生成失败" notification |
| `claude -p` not available | Fall back to OpenRouter API (future), or skip with error |
| Recap > 4096 chars | Split at section boundaries (## headers) |
| Links still pending fetch | Include message text without link content, note "[内容获取中]" |
| Very long link content | Truncate to 800 chars per link in prompt |
| Reply target not in date range | Show reply marker but skip parent text preview |
| Multiple chats configured | Generate separate recaps per chat (RECAP_CHAT_ID only for now) |

---

## 11. Cost & Performance Estimates

| Metric | Estimate |
|--------|----------|
| Input tokens (200 msgs + 10 links) | ~8,000-15,000 |
| Output tokens | ~500-1,000 |
| `claude -p` latency | ~10-20 seconds |
| Total pipeline latency | ~15-25 seconds |
| API cost | $0 (subscription) |
| Overflow threshold | 300 messages (adjustable) |
