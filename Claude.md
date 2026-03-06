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
├── tests/                 # 76 tests (pytest + pytest-asyncio)
├── docs/
│   └── phase0/            # Phase 0 exploration results
├── data/                  # SQLite DB + downloaded images (gitignored)
└── logs/                  # Runtime logs (gitignored)
```

## Tech Stack

- Python 3.9+, python-telegram-bot v20+ (async)
- SQLite (WAL mode) via aiosqlite
- trafilatura + httpx for content extraction
- Gemini Flash via OpenRouter for image classification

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

76 tests covering DB CRUD, URL classification, tweet parsing, article fallback, image classification parsing, and noise detection.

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
- Noise pre-filtering is rule-based (pure emoji, short noise words, <5 chars)
- All messages deduplicated via UNIQUE(chat_id, telegram_msg_id)

## Phase 2 Exploration Results (2026-03-06)

Recap generation pipeline validated. Full research docs in `docs/phase2/`.

**Validated approach (Variation D prompt):**
- One-shot LLM generation via `claude -p` (free), OpenRouter as fallback
- Telegram HTML output with expandable blockquotes for minor topics + deep links to original messages
- Two-layer noise filtering: rule-based pre-filter + LLM in-prompt
- Reply-chain enrichment in formatter input enables LLM to untangle interleaved topics
- Quality: 9.4/10 synthetic, 9.3/10 real data, 0 hallucinations across 23 attribution checks

**Rejected approaches:** multi-step pipeline (unnecessary complexity), embedding-based topic clustering (LLM does it better natively), MarkdownV2 (escaping nightmare), separate LLM noise classification (loses context), streaming delivery (partial HTML issues).

**Known issue:** `is_noise()` `len(text) < 5` falsely flags meaningful short Chinese messages. Must fix before production.

**Key files for implementation:**
- `docs/phase2/README.md` — executive summary + all takeaways
- `docs/phase2/prompt-variations.md` Section 4 — final consolidated Var D prompt
- `docs/phase2/telegram-formatting.md` — HTML template + deep link format
- `docs/phase2/recap-output-samples/` — actual recap output samples

## Code Conventions

- All modules use `from __future__ import annotations` for Python 3.9 `X | None` syntax
- All DB queries use parameterized `?` placeholders (no f-strings in SQL)
- External service calls use httpx.AsyncClient with explicit timeouts
- Background workers: outer try/except + per-item try/except, failures update DB status
- Sync libraries in async context: wrap with `asyncio.get_running_loop().run_in_executor()`
