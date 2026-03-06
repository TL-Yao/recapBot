# Telegram Recap Output Formatting Research

**Date:** 2026-03-06
**Status:** Research findings

---

## 1. HTML vs MarkdownV2: Recommendation

**Recommendation: Use HTML mode.**

### Why HTML over MarkdownV2

| Factor | HTML | MarkdownV2 |
|--------|------|------------|
| Escaping complexity | Only escape `<`, `>`, `&` (use `html.escape()`) | Must escape `_*[]()~>#+\-=\|{}.!` outside entities |
| LLM output compatibility | LLMs produce clean HTML naturally | LLMs frequently produce broken MarkdownV2 (missed escapes) |
| Nested entities | Full support | Supported but escaping is error-prone |
| Blockquotes | `<blockquote>` / `<blockquote expandable>` | `>` prefix on every line, `**>` for expandable |
| Links | `<a href="url">text</a>` — standard HTML | `[text](url)` — but parens in URLs need escaping |
| Debugging | Easy to validate | Hard to debug invisible escape issues |
| Edge cases | Graceful — unrecognized tags are stripped | Fragile — one unescaped char breaks entire message |

**The killer issue:** Our recap is LLM-generated Chinese text. MarkdownV2 requires escaping `.`, `!`, `-`, `(`, `)` etc. which appear constantly in Chinese punctuation context. One missed escape = entire message fails to parse and shows raw markup. HTML is far more forgiving — only `<`, `>`, `&` need escaping, and `html.escape()` handles it reliably.

### Supported HTML Tags (Bot API 9.3)

```
<b>bold</b>
<i>italic</i>
<u>underline</u>
<s>strikethrough</s>
<tg-spoiler>spoiler</tg-spoiler>
<a href="URL">link text</a>
<a href="tg://user?id=123456789">user mention</a>
<code>inline code</code>
<pre>code block</pre>
<pre><code class="language-python">highlighted code</code></pre>
<blockquote>block quote</blockquote>
<blockquote expandable>expandable (collapsed by default)</blockquote>
<tg-emoji emoji-id="5368324170671202286">emoji</tg-emoji>
```

### Nesting Rules
- Bold, italic, underline, strikethrough, spoiler: can nest with each other
- Code and pre: cannot contain other formatting
- Blockquote: cannot be nested inside another blockquote

---

## 2. Message Length Limits & Splitting Strategy

### Limits
- **sendMessage**: max **4096 UTF-8 characters** per message
- **sendMessage with media**: caption max **1024 characters**
- Note: this is character count, not byte count. Chinese chars = 1 char each.

### Splitting Strategy for Long Recaps

A typical recap with 5-8 topics will be ~1500-3000 chars in Chinese. Rarely exceeds 4096. But for busy days:

**Split at section boundaries (`##` headers / `<b>` topic headers):**

```python
import html

MAX_LEN = 4096

def split_recap(recap_html: str) -> list[str]:
    """Split recap at topic boundaries if exceeding Telegram limit."""
    if len(recap_html) <= MAX_LEN:
        return [recap_html]

    # Split at topic headers (### pattern in our output)
    # Each topic starts with a bold header line
    sections = recap_html.split("\n\n<b>")

    chunks = []
    current = sections[0]
    for section in sections[1:]:
        candidate = current + "\n\n<b>" + section
        if len(candidate) <= MAX_LEN:
            current = candidate
        else:
            chunks.append(current)
            current = "<b>" + section  # new chunk starts with header
    if current:
        chunks.append(current)

    return chunks
```

**Fallback**: If a single topic somehow exceeds 4096 chars, truncate link content summaries (the most verbose part).

---

## 3. Deep Links to Original Messages

### Format for Private Groups/Channels

```
https://t.me/c/{channel_id}/{message_id}
```

Where `channel_id` is the numeric chat ID **without the `-100` prefix**.

### Conversion

```python
def make_deep_link(chat_id: int, message_id: int) -> str:
    """Create a t.me deep link to a specific message in a private group."""
    # chat_id format: -100XXXXXXXXXX -> strip -100 prefix
    channel_id = str(chat_id).replace("-100", "", 1)
    return f"https://t.me/c/{channel_id}/{message_id}"
```

### Examples from Our Data

| chat_id | telegram_msg_id | Deep Link |
|---------|----------------|-----------|
| -1009876543210 | 15017 | `https://t.me/c/9876543210/15017` |
| -1009876543210 | 15051 | `https://t.me/c/9876543210/15051` |

### Usage in Recap

Deep links should be attached to key discussion points so readers can jump to the original conversation:

```html
<b>2. [公司内部] 人员变动讨论</b>
群友讨论了近期的人员变动。advait 注意到一位 PM 的 Slack 头像变成黑白且似乎已停用账号
(<a href="https://t.me/c/9876543210/15041">原消息</a>)。
james 确认 Gunther 确实已离开，他从职业 EU 篮球转行到 crypto PM
(<a href="https://t.me/c/9876543210/15051">原消息</a>)。
```

### Important Note

Deep links to private group messages only work for users who are **already members** of that group. Non-members clicking the link will see an error. This is fine for our use case (recap sent to group members / channel subscribers who are also group members).

---

## 4. Recommended Recap Template

### Template (HTML mode)

```html
<b>📋 群聊日报 - 2026-03-06</b>

📊 活跃成员 5 人 | 话题 4 个

━━━━━━━━━━━━━━━

<b>1. [公司内部] 办公室动态与人员讨论</b>
群友们讨论了近期工作安排。Crystal 表示下班后计划有变，稍后才能到办公室。随后话题转向人员变动——advait 注意到一位 PM (Samuel) 的 Slack 头像变黑白且疑似停用 (<a href="https://t.me/c/9876543210/15041">查看</a>)。james 透露 Gunther 确实已离开，他此前从职业欧洲篮球转行做 crypto PM，加入仅半年 (<a href="https://t.me/c/9876543210/15051">查看</a>)。

<b>2. [行业新闻] Crypto.com 高层变动与业务调整</b>
Crystal 分享了一条推文，讨论了相关高管变动 (<a href="https://t.me/c/9876543210/15072">查看</a>)。advait 认为 card program 进展落后可能是原因之一，onchain 业务也未达标。讨论涉及 Ryan Wyatt 接管 onchain 业务、cards 归 Shashank 负责等架构调整。

<blockquote expandable>📎 相关链接：Tweet by @sterwong — 讨论高管变动详情</blockquote>

<b>3. [技术讨论] 开发工具与 AI 模型</b>
james 询问 Cursor 是否宕机，advait 表示已不再使用 Cursor。Crystal 提到 Claude 5.4 发布 (<a href="https://t.me/c/9876543210/15087">查看</a>)，Sanjay 回应团队已将其部署到 LiteLLM 测试中 (<a href="https://t.me/c/9876543210/15092">查看</a>)。

<b>4. [本地新闻] 美国政策动态</b>
Crystal 分享了白宫推文，评论 "mans trying not to get deported" (<a href="https://t.me/c/9876543210/15091">查看</a>)。

━━━━━━━━━━━━━━━

💡 <b>值得关注</b>
• Crypto.com 组织架构调整中，onchain 和 cards 业务线归属变化
• Claude 5.4 已发布，团队正在通过 LiteLLM 进行测试
```

### Design Rationale

1. **Visual hierarchy**: Bold topic headers with numbered categories create scannable structure
2. **Category tags** (`[公司内部]`, `[行业新闻]`): Quick topic classification at a glance
3. **Inline deep links** (`查看`): Non-intrusive but accessible — readers can jump to original context
4. **Expandable blockquote** for supplementary link content: Keeps main view clean, detail available on tap
5. **Separator lines** (`━━━`): Visual breaks between header, topics, and footer
6. **"值得关注" section**: Highlights actionable/important items separately from narrative summaries
7. **No emoji overload**: Only functional emoji (📋📊💡📎) for section markers, not decorative

### What NOT to Include

- Message counts per topic (noise, not useful)
- Timestamps for individual messages (the deep links serve this purpose)
- Full quoted messages (summaries should be concise)
- User @mentions (can trigger notifications; use display names instead)

---

## 5. Expandable Blockquote Usage

Expandable blockquotes (`<blockquote expandable>`) are collapsed by default and expand on tap. This is perfect for:

- **Fetched link content summaries**: Article/tweet details that are supplementary
- **Less important topics**: Casual/闲聊 topics that don't warrant full visibility
- **Long discussion details**: When a topic summary runs long

### Example: De-emphasizing Less Important Content

```html
<b>5. [闲聊] 日常</b>
<blockquote expandable>群友讨论了午饭安排和通勤情况。advait 和 Darren 讨论了到办公室的时间。</blockquote>
```

This keeps the topic present in the recap (comprehensive) but doesn't take up visual space (clear/readable).

---

## 6. Handling LLM Output → HTML

The LLM generates the recap content. Two approaches for getting clean HTML:

### Option A: Instruct LLM to output HTML directly

Add to the system prompt:
```
输出格式为 Telegram HTML（不是 Markdown）。使用以下标签：
- <b>粗体</b> 用于话题标题
- <a href="URL">链接文字</a> 用于深度链接
- <blockquote expandable>可折叠内容</blockquote> 用于次要内容
不要使用 Markdown 语法（如 **粗体** 或 [链接](URL)）
```

**Pros**: Direct output, no conversion needed
**Cons**: LLMs sometimes mix in Markdown; need validation

### Option B: LLM outputs plain structured text, post-process to HTML

LLM outputs a simple format:
```
**1. [类别] 标题**
内容... {link:msg#15041}
```

Then post-process: convert `**...**` → `<b>...</b>`, `{link:msg#ID}` → deep link HTML, escape `&<>`.

**Pros**: Cleaner separation of concerns; LLM focuses on content, not HTML
**Cons**: More code; fragile if LLM deviates from expected format

### Recommendation: Option A with validation

Instruct the LLM to output HTML, then validate/sanitize:
1. Run `html.escape()` on any user-generated content (display names, message text)
2. Verify all tags are closed
3. Strip any unsupported tags
4. If parse fails, fall back to plain text (no parse_mode)

This is simpler and the Phase 0 results showed Claude follows formatting instructions reliably.

---

## 7. Deep Link Integration with Pipeline

The formatter (from pipeline-design.md) needs to pass message IDs to the LLM so it can reference them:

### Approach: Annotate Messages with Link Markers

In the formatted input to the LLM, include message IDs:

```
[04:43] Darren [msg:15026]: Means u got fired
[04:52] advait [msg:15035]: is everyone clueless
[05:02] Crystal [msg:15037] [replying to advait "is everyone clueless"]: i'd reckon most are
```

In the system prompt, instruct:
```
当你引用特定消息时，使用 <a href="https://t.me/c/{CHANNEL_ID}/{MSG_ID}">查看</a> 格式插入深度链接。
消息记录中的 [msg:XXXXX] 就是 MSG_ID。每个话题选 1-2 条最关键的消息插入深度链接即可，不需要每条都链接。
```

The `{CHANNEL_ID}` is pre-computed from the chat_id and inserted into the system prompt.

---

## 8. Error Handling & Graceful Degradation

| Scenario | Handling |
|----------|----------|
| HTML parse error from Telegram API | Retry with `parse_mode=None` (plain text fallback) |
| Deep link broken (user not in group) | Link just shows error in Telegram — acceptable |
| Expandable blockquote not supported (old client) | Falls back to regular blockquote — acceptable |
| LLM outputs Markdown instead of HTML | Post-process: strip `*`, convert `**x**`→`<b>x</b>` |
| Special chars in display names | Always `html.escape()` user-provided strings |

---

## 9. Python Implementation Notes

### Escaping for HTML mode

```python
import html

# For user content (names, message text)
safe_name = html.escape(display_name)  # handles <, >, &, ", '

# For building recap HTML
recap = f'<b>1. [行业新闻] {html.escape(topic_title)}</b>\n{html.escape(summary_text)}'
```

### python-telegram-bot v20 sending

```python
from telegram.constants import ParseMode

await bot.send_message(
    chat_id=channel_id,
    text=recap_html,
    parse_mode=ParseMode.HTML,
    disable_web_page_preview=True,  # prevent link previews cluttering the recap
)
```

### Key: `disable_web_page_preview=True`

Without this, every `<a href>` in the recap would generate a link preview, making the message extremely long and cluttered. Always disable for recap messages.

---

## Sources

- [Telegram Bot API - Formatting Options](https://core.telegram.org/bots/api#formatting-options)
- [Telegram Deep Links](https://core.telegram.org/api/links)
- [python-telegram-bot Code Snippets](https://github.com/python-telegram-bot/python-telegram-bot/wiki/Code-snippets)
- [GramIO Formatting Guide](https://gramio.dev/formatting)
- [Telegram Formatting Cheatsheet](https://gist.github.com/AmirOfficiaI/d2293ae0203043f851b00604784a2afc)
- [telegramify-markdown](https://github.com/sudoskys/telegramify-markdown) — reference for Markdown→Telegram conversion challenges
