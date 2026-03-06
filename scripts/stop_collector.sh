#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PID_FILE="$PROJECT_DIR/data/collector.pid"

if [ ! -f "$PID_FILE" ]; then
    echo "No PID file found. Collector may not be running."
    exit 0
fi

PID=$(cat "$PID_FILE")

if kill -0 "$PID" 2>/dev/null; then
    kill "$PID"
    echo "Collector stopped (PID $PID)"
else
    echo "Process $PID not found. Cleaning up stale PID file."
fi

rm -f "$PID_FILE"
