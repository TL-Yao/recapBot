#!/usr/bin/env bash
set -euo pipefail

INSTALL_DIR="/home/pi/telRecapBot"
SERVICE_NAME="telrecapbot"

echo "=== Telegram Recap Bot - Update ==="

cd "$INSTALL_DIR"

# 1. Pull latest code
echo "[1/3] Pulling latest code..."
git pull

# 2. Update dependencies
echo "[2/3] Updating dependencies..."
.venv/bin/pip install -r requirements.txt --quiet

# 3. Restart service
echo "[3/3] Restarting service..."
sudo systemctl restart ${SERVICE_NAME}

echo ""
echo "=== Update complete ==="
echo "Status:"
systemctl status ${SERVICE_NAME} --no-pager
