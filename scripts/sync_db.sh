#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

mkdir -p "$PROJECT_DIR/data"
scp pi:/home/pi/telRecapBot/data/telrecap.db "$PROJECT_DIR/data/telrecap.db"
echo "DB synced from Pi"
