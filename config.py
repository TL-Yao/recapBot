from __future__ import annotations
import os
from dotenv import load_dotenv

load_dotenv(os.environ.get("ENV_FILE", ".env"))

BOT_TOKEN: str = os.environ["BOT_TOKEN"]
GROUP_CHAT_IDS: list[int] = [int(x.strip()) for x in os.environ["GROUP_CHAT_IDS"].split(",")]
RECAP_CHAT_ID: int = int(os.environ.get("RECAP_CHAT_ID", str(GROUP_CHAT_IDS[0])))
CHANNEL_ID: int | None = int(os.environ["CHANNEL_ID"]) if os.environ.get("CHANNEL_ID") else None
OPENROUTER_API_KEY: str = os.environ.get("OPENROUTER_API_KEY", "")
DB_PATH: str = os.environ.get("DB_PATH", "./data/telrecap.db")
IMAGE_DIR: str = os.environ.get("IMAGE_DIR", "./data/images/")
