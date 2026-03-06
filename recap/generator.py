from __future__ import annotations

import asyncio
import logging
import os
import subprocess

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
你是一个 Telegram 群聊日报助手。请根据提供的群聊记录，生成一份中文日报摘要。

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
11. **深度链接**：每个话题插入 1 条深度链接，指向该话题**最早被提及的那条消息**（即话题起点，方便读者跳到原始讨论开头），而不是讨论中间的某条。格式：<a href="https://t.me/c/{CHANNEL_ID}/{MSG_ID}">查看</a>。[msg:XXXXX] 就是 MSG_ID。

## 语言风格

- 语调：简洁专业的信息通报，像写给同事的内部简报
- 不要使用过于正式的官方用语（避免"综上所述"、"据悉"、"本群"）
- 不要逐句翻译，提取要点用自然中文表述
- 保留行业术语原文：crypto/Web3 术语、产品名、公司名
- 俚语/缩写保留原文并首次简注：cmi (can't make it), otw (on the way)
- 英文原话有表现力时可引用：'advait 形容这次 "pretty brutal"'
- 数字保留原始格式：$85k, 300%, 5.4

## 输出格式（Telegram HTML，不要用 Markdown）

<b>📋 群聊日报 - {日期}</b>

📊 活跃成员 {人数} 人 | 话题 {个数} 个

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
• 重要行动项或需跟进的信息\
"""

OPENROUTER_FALLBACK_MODEL = "anthropic/claude-haiku-4-5-20251001"


def _build_user_prompt(
    formatted_messages: str,
    chat_name: str,
    date: str,
    total_count: int,
    active_members: list[str],
    channel_id: int,
    lang: str = "zh",
) -> str:
    """Build the user prompt with chat metadata and formatted messages."""
    members_str = ", ".join(active_members)
    prompt = (
        f"# 群聊记录 - {date}\n\n"
        f"群名：{chat_name}\n"
        f"消息数：{total_count} 条（已过滤噪音消息）\n"
        f"活跃成员：{members_str}\n"
        f"CHANNEL_ID: {channel_id}\n\n"
        f"---\n\n"
        f"{formatted_messages}"
    )
    if lang == "en":
        prompt += "\n\n**IMPORTANT: Generate the entire recap in English.**"
    return prompt


def _run_claude(system_prompt: str, user_prompt: str, env: dict) -> str:
    """Synchronous subprocess call to claude -p. Runs in executor."""
    proc = subprocess.run(
        ["claude", "-p", "--system-prompt", system_prompt,
         "--output-format", "text"],
        input=user_prompt,
        capture_output=True,
        text=True,
        env=env,
        timeout=180,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"claude -p failed (rc={proc.returncode}): {proc.stderr[:500]}")
    return proc.stdout.strip()


async def _call_claude_cli(system_prompt: str, user_prompt: str) -> str:
    """Call claude -p in a thread executor to avoid blocking the event loop."""
    filtered_env = {
        k: v for k, v in os.environ.items()
        if not k.startswith("CLAUDECODE") and not k.startswith("CLAUDE_CODE_")
    }

    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(
        None, _run_claude, system_prompt, user_prompt, filtered_env,
    )
    return result


async def _call_openrouter(
    system_prompt: str,
    user_prompt: str,
    api_key: str,
) -> str:
    """Fallback: call OpenRouter API via httpx."""
    import httpx

    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": OPENROUTER_FALLBACK_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "max_tokens": 4096,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()


async def generate_recap(
    formatted_messages: str,
    chat_name: str,
    date: str,
    total_count: int,
    active_members: list[str],
    channel_id: int,
    lang: str = "zh",
) -> str:
    """Generate a recap using claude -p, with OpenRouter API fallback.

    Raises:
        RuntimeError: If both claude -p and OpenRouter fail.
    """
    user_prompt = _build_user_prompt(
        formatted_messages, chat_name, date, total_count, active_members, channel_id, lang,
    )

    # Primary: claude -p (free on subscription)
    try:
        result = await _call_claude_cli(SYSTEM_PROMPT, user_prompt)
        logger.info("Recap generated via claude -p (%d chars)", len(result))
        return result
    except Exception:
        logger.exception("claude -p failed, trying OpenRouter fallback")

    # Fallback: OpenRouter API
    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        raise RuntimeError("claude -p failed and no OPENROUTER_API_KEY configured")

    try:
        result = await _call_openrouter(SYSTEM_PROMPT, user_prompt, api_key)
        logger.info("Recap generated via OpenRouter (%d chars)", len(result))
        return result
    except Exception:
        logger.exception("OpenRouter fallback also failed")
        raise RuntimeError("All recap generation methods failed")
