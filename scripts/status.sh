#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PID_FILE="$PROJECT_DIR/data/collector.pid"
DB_PATH="$PROJECT_DIR/data/telrecap.db"

echo "=== Collector Process ==="
if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "Running via PID file (PID $(cat "$PID_FILE"))"
elif systemctl is-active --quiet telrecapbot 2>/dev/null; then
    SYSD_PID=$(systemctl show telrecapbot --property=MainPID --value 2>/dev/null)
    echo "Running via systemd (PID $SYSD_PID)"
else
    echo "Not running"
fi

echo ""
echo "=== Database Stats ==="
if [ -f "$DB_PATH" ]; then
    sqlite3 "$DB_PATH" "
        SELECT 'Messages: ' || COUNT(*) FROM messages;
        SELECT 'Links:    ' || COUNT(*) || ' (pending: ' || COALESCE(SUM(CASE WHEN fetch_status='pending' THEN 1 ELSE 0 END), 0) || ')' FROM links;
        SELECT 'Images:   ' || COUNT(*) || ' (pending: ' || COALESCE(SUM(CASE WHEN process_status='pending' THEN 1 ELSE 0 END), 0) || ')' FROM images;
    "
    echo ""
    echo "=== Messages by Group ==="
    sqlite3 "$DB_PATH" "SELECT chat_id, COUNT(*) as msgs FROM messages GROUP BY chat_id;"
else
    echo "Database not found at $DB_PATH"
fi

echo ""
echo "=== Recent Log ==="
if [ -f "$PROJECT_DIR/logs/collector.log" ]; then
    tail -5 "$PROJECT_DIR/logs/collector.log"
else
    echo "No log file found"
fi
