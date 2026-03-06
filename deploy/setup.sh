#!/usr/bin/env bash
set -euo pipefail

REPO_URL="https://github.com/tongleyao/telRecapBot.git"
INSTALL_DIR="/home/pi/telRecapBot"
SERVICE_NAME="telrecapbot"

echo "=== Telegram Recap Bot - Setup ==="

# 1. Clone repo if not exists
if [ -d "$INSTALL_DIR" ]; then
    echo "[1/5] Repo already exists at $INSTALL_DIR, pulling latest..."
    cd "$INSTALL_DIR"
    git pull
else
    echo "[1/5] Cloning repo..."
    git clone "$REPO_URL" "$INSTALL_DIR"
    cd "$INSTALL_DIR"
fi

# 2. Create venv + install dependencies
echo "[2/5] Setting up Python venv and installing dependencies..."
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

# 3. Create data and logs directories
echo "[3/5] Creating data/ and logs/ directories..."
mkdir -p data logs

# 4. Prompt for .env
if [ ! -f .env ]; then
    echo "[4/5] No .env found. Copying .env.example..."
    cp .env.example .env
    echo ">>> IMPORTANT: Edit .env and fill in your credentials:"
    echo ">>>   nano $INSTALL_DIR/.env"
    echo ">>> Then re-run this script or start the service manually."
else
    echo "[4/5] .env already exists, skipping."
fi

# 5. Install and enable systemd service
echo "[5/5] Installing systemd service..."
sudo cp deploy/telrecapbot.service /etc/systemd/system/${SERVICE_NAME}.service
sudo systemctl daemon-reload
sudo systemctl enable ${SERVICE_NAME}

echo ""
echo "=== Setup complete ==="
echo ""
echo "Next steps:"
echo "  1. Edit .env if not done:  nano $INSTALL_DIR/.env"
echo "  2. Start the service:      sudo systemctl start $SERVICE_NAME"
echo "  3. Check status:           systemctl status $SERVICE_NAME"
echo "  4. View logs:              journalctl -u $SERVICE_NAME -f"
