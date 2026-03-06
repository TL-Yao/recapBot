# Telegram Group Recap Bot

Telegram bot that monitors group chats, collects messages, fetches linked content, classifies images, and generates daily Chinese recaps.

## Features

- **Multi-group message collection** — monitors multiple Telegram groups simultaneously
- **Link content extraction** — auto-fetches article/tweet content with multi-strategy fallback
  - Twitter/X: fxtwitter API -> vxtwitter fallback
  - Articles: trafilatura -> markdown.new fallback
- **Image classification** — Gemini Flash (via OpenRouter) classifies images as meme/meaningful/noise
- **Noise filtering** — rule-based pre-filter for emoji-only, short messages, etc.
- **Daily recap generation** — Chinese daily summaries via `claude -p` (OpenRouter fallback), sent to `CHANNEL_ID`
  - `/recap [english] [YYYY-MM-DD]` — on-demand recap (only responds in `CHANNEL_ID` group)
  - Scheduled daily at 08:00 SGT (past 24 hours)

## Project Structure

```
telRecapBot/
├── config.py                # Environment config from .env
├── collector/
│   ├── bot.py               # Telegram bot main process + background workers
│   ├── fetcher.py           # URL content fetcher (twitter + article strategies)
│   └── image_processor.py   # Image classification via Gemini Flash
├── db/
│   ├── models.py            # SQLite schema (messages, links, images)
│   └── store.py             # Async CRUD operations
├── scripts/
│   ├── run_collector.sh     # Start collector (background, with PID tracking)
│   ├── stop_collector.sh    # Stop collector
│   └── status.sh            # Show process status + DB stats
├── recap/
│   ├── formatter.py         # Message formatting with reply chains, links, images
│   ├── generator.py         # LLM prompt assembly + claude-cli/OpenRouter fallback
│   └── sender.py            # HTML sanitization, splitting, Telegram delivery
├── tests/                   # Tests (pytest + pytest-asyncio)
├── docs/
│   └── phase0/              # Phase 0 exploration results and notes
├── data/                    # SQLite DB + images (gitignored)
└── logs/                    # Runtime logs (gitignored)
```

## Quick Start

### Prerequisites

- Python 3.9+
- A Telegram bot token (from [@BotFather](https://t.me/BotFather))
- Bot added to the target group(s) with **Group Privacy disabled**
- OpenRouter API key (for image classification + recap fallback, optional)
- `claude` CLI (for primary recap generation, optional — falls back to OpenRouter)

### Setup

```bash
# Clone and enter project
cd telRecapBot

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your credentials
```

### Configuration

Edit `.env`:

| Variable | Description | Example |
|----------|-------------|---------|
| `BOT_TOKEN` | Telegram bot token (required) | `123456:ABC-DEF...` |
| `GROUP_CHAT_IDS` | Comma-separated group IDs to monitor (required) | `-100xxx,-100yyy` |
| `RECAP_CHAT_ID` | Group ID for daily recap (required) | `-100xxx` |
| `CHANNEL_ID` | Chat/channel ID for recap output (required for recap) | `-100xxx` |
| `OPENROUTER_API_KEY` | OpenRouter key (image classification + recap fallback) | `sk-or-v1-...` |
| `DB_PATH` | SQLite database path | `./data/telrecap.db` |
| `IMAGE_DIR` | Downloaded images directory | `./data/images/` |

### Run

```bash
# Start collector (background)
./scripts/run_collector.sh

# Check status
./scripts/status.sh

# Stop collector
./scripts/stop_collector.sh

# View logs
tail -f logs/collector.log
```

Or run in foreground for debugging:

```bash
source .venv/bin/activate
python -m collector.bot
```

### Test

```bash
source .venv/bin/activate
python -m pytest tests/ -v
```

## Architecture

```
[Telegram Groups] --> [Bot polling] --> [SQLite]
                          |
                          ├── Text messages  --> store directly
                          ├── Link messages  --> store + async background fetch
                          ├── Photo messages --> store + async background classify
                          └── Noise filter   --> flag short/emoji-only messages

[Daily 08:00 SGT / /recap command]
      |
      └── Query messages --> Format with reply chains/links/images
              --> One-shot LLM generation (claude -p / OpenRouter)
              --> HTML sanitize + split --> Send to Telegram channel
```

- Message listener is the main loop, never blocks
- Link fetching and image processing run as background asyncio tasks (30s polling)
- Fetch failures only update DB status, never block message collection
- All messages deduplicated via `UNIQUE(chat_id, telegram_msg_id)`
- Recap uses `claude -p` (primary, free) with OpenRouter Haiku fallback

## License

Private project.
