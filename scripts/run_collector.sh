#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PID_FILE="$PROJECT_DIR/data/collector.pid"

cd "$PROJECT_DIR"

# Check if already running
if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "Collector is already running (PID $(cat "$PID_FILE"))"
    exit 1
fi

# Activate venv
if [ -f ".venv/bin/activate" ]; then
    source .venv/bin/activate
fi

# Ensure data dirs exist
mkdir -p data/images logs

echo "Starting Telegram Recap Bot collector..."
nohup python -m collector.bot >> logs/collector.log 2>&1 &
echo $! > "$PID_FILE"
echo "Collector started (PID $!). Logs: logs/collector.log"
