# Telegram Group Recap Bot

## Overview

Telegram bot that collects messages from multiple group chats, fetches linked content, classifies images, and generates daily Chinese recaps.

## Project Structure

```
telRecapBot/
├── config.py              # Environment config (.env)
├── collector/
│   ├── bot.py             # Telegram bot main process + background workers
│   ├── fetcher.py         # URL content fetcher (multi-strategy fallback)
│   └── image_processor.py # Image classification via Gemini Flash (OpenRouter)
├── db/
│   ├── models.py          # SQLite schema init
│   └── store.py           # DB CRUD operations
├── scripts/
│   ├── run_collector.sh   # Start collector (background, PID tracked)
│   ├── stop_collector.sh  # Stop collector
│   └── status.sh          # Process status + DB stats
├── recap/
│   ├── formatter.py       # Message formatting with reply chains, links, images
│   ├── generator.py       # LLM prompt + claude-cli/OpenRouter fallback
│   └── sender.py          # HTML sanitization, splitting, Telegram delivery
├── tests/                 # 123 tests (pytest + pytest-asyncio)
├── data/                  # SQLite DB + downloaded images (gitignored)
└── logs/                  # Runtime logs (gitignored)
```

## Tech Stack

- Python 3.9+, python-telegram-bot v20+ (async)
- SQLite (WAL mode) via aiosqlite
- trafilatura + httpx for content extraction
- Gemini Flash via OpenRouter for image classification
- python-telegram-bot[job-queue] for daily recap scheduling

## Service Management

```bash
./scripts/run_collector.sh    # Start (background, PID in data/collector.pid)
./scripts/stop_collector.sh   # Stop
./scripts/status.sh           # Status + DB stats
tail -f logs/collector.log    # Live logs
```

Foreground (for debugging):
```bash
source .venv/bin/activate && python -m collector.bot
```

## Testing

```bash
source .venv/bin/activate
python -m pytest tests/ -v
```

123 tests covering DB CRUD, URL classification, tweet parsing, article fallback, image classification parsing, noise detection, message formatting, prompt assembly, HTML sanitization, and recap splitting.

## Environment Variables

| Variable | Description |
|----------|-------------|
| `BOT_TOKEN` | Telegram Bot Token (required) |
| `GROUP_CHAT_IDS` | Comma-separated chat IDs to monitor (required) |
| `RECAP_CHAT_ID` | Chat ID for daily recap generation |
| `CHANNEL_ID` | Channel for recap output |
| `OPENROUTER_API_KEY` | For image classification |
| `DB_PATH` | SQLite path (default: ./data/telrecap.db) |
| `IMAGE_DIR` | Image storage (default: ./data/images/) |

## Architecture Notes

- Multi-group: bot monitors all `GROUP_CHAT_IDS`, recap only uses `RECAP_CHAT_ID`
- Message listener is the main loop, never blocks
- Link fetching and image processing run as background asyncio tasks (30s poll)
- Fetch failures only update status, never block message collection
- Link fetcher fallback: fxtwitter (Twitter) -> trafilatura -> markdown.new
- Noise pre-filtering is rule-based (pure emoji, short noise words, ASCII <5 chars)
- All messages deduplicated via UNIQUE(chat_id, telegram_msg_id)
- Recap pipeline: query non-noise messages → format with reply chains/links/images → one-shot LLM generation → HTML sanitize + split → send to channel
- Recap LLM: `claude -p` primary (free), OpenRouter Haiku fallback
- `/recap [english] [YYYY-MM-DD]` for on-demand (only responds in CHANNEL_ID group), daily job at 08:00 SGT (00:00 UTC, past 24h)
- Recap output: Telegram HTML with expandable blockquotes for minor topics + deep links

## Recap Design Decisions

**Pipeline:** One-shot LLM, not multi-step (cluster→summarize→merge). One-shot scored 9.4/10; multi-step adds latency and info-loss risk for no gain at <300 msgs/day.

**Output format:** Telegram HTML, not MarkdownV2. MarkdownV2 requires escaping 20+ chars; one miss breaks the entire message. HTML only needs `<>&` escaping.

**Noise filtering:** Rule-based pre-filter + LLM in-prompt, not separate LLM classifier. Isolated classification loses context ("oh fak" looks like noise alone, but as a reply to breaking news it's meaningful).

**Topic detection:** LLM does it natively with reply-chain enrichment `[replying to X "..."]`. No need for embedding-based clustering — tested and rejected (adds vector model dependency, fails on interleaved topics).

**Prompt style (Var D):** Layered display — important topics expanded, minor topics in `<blockquote expandable>`. "Delete test" heuristic: if removing a topic means the reader misses nothing important, it's minor.

**Key insights from POC:** Real data quality matches synthetic (9.3 vs 9.4). Claude-cli >> OpenRouter Sonnet (9.4 vs 7.7). Reply-chain enrichment is crucial for topic separation. Zero hallucinations across 23 attribution checks.

## Code Conventions

- All modules use `from __future__ import annotations` for Python 3.9 `X | None` syntax
- All DB queries use parameterized `?` placeholders (no f-strings in SQL)
- External service calls use httpx.AsyncClient with explicit timeouts
- Background workers: outer try/except + per-item try/except, failures update DB status
- Sync libraries in async context: wrap with `asyncio.get_running_loop().run_in_executor()`
