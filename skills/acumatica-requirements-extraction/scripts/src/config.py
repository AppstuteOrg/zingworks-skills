from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Load by absolute path, not by searching the current working directory --
# an MCP host launches this server with whatever cwd it feels like, not
# necessarily this project's folder.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

IMAP_HOST = os.environ.get("IMAP_HOST", "")
IMAP_USER = os.environ.get("IMAP_USER", "")
IMAP_APP_PASSWORD = os.environ.get("IMAP_APP_PASSWORD", "")
IMAP_MAILBOX = os.environ.get("IMAP_MAILBOX", "INBOX")

# Shared by both Fathom recordings and plain video file attachments -- the
# cost/latency tradeoff (cap frame count, don't sample too densely) is the
# same reasoning either way, not Fathom-specific.
MAX_VIDEO_FRAMES = int(os.environ.get("MAX_VIDEO_FRAMES", "12"))
VIDEO_FRAME_MIN_INTERVAL_SECONDS = float(os.environ.get("VIDEO_FRAME_MIN_INTERVAL_SECONDS", "15"))


def require(value: str | None, env_var_name: str) -> str:
    if not value:
        raise RuntimeError(f"Missing required environment variable: {env_var_name}")
    return value
