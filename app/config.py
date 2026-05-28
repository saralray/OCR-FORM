import json
import os
from pathlib import Path

DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
EXPIRY_WARNING_DAYS = int(os.getenv("EXPIRY_WARNING_DAYS", "30"))

# Typhoon OCR (https://api.opentyphoon.ai)
TYPHOON_API_KEY = os.getenv("TYPHOON_API_KEY", "").strip()
TYPHOON_MODEL = os.getenv("TYPHOON_MODEL", "typhoon-ocr")
TYPHOON_TASK_TYPE = os.getenv("TYPHOON_TASK_TYPE", "default")
TYPHOON_MAX_TOKENS = int(os.getenv("TYPHOON_MAX_TOKENS", "16384"))
TYPHOON_TEMPERATURE = float(os.getenv("TYPHOON_TEMPERATURE", "0.1"))
TYPHOON_TOP_P = float(os.getenv("TYPHOON_TOP_P", "0.6"))
TYPHOON_REPETITION_PENALTY = float(os.getenv("TYPHOON_REPETITION_PENALTY", "1.2"))

# Optional list of page numbers to OCR for PDFs (e.g. "[1,2]"). Empty/None = all pages.
_pages_raw = os.getenv("TYPHOON_PAGES", "").strip()
TYPHOON_PAGES: list[int] | None = json.loads(_pages_raw) if _pages_raw else None

# Local LLM via Ollama (https://ollama.com) — used for date extraction,
# free-form categorization, and (by extension) the auto-renamed filename.
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
OLLAMA_TIMEOUT_SEC = float(os.getenv("OLLAMA_TIMEOUT_SEC", "180"))
OLLAMA_MAX_TEXT_CHARS = int(os.getenv("OLLAMA_MAX_TEXT_CHARS", "8000"))

INBOX_DIR = Path(os.getenv("INBOX_DIR", "/data/inbox"))
PROCESSED_DIR = Path(os.getenv("PROCESSED_DIR", "/data/processed"))
DB_PATH = Path(os.getenv("DB_PATH", "/data/ocr.db"))

for d in (INBOX_DIR, PROCESSED_DIR, DB_PATH.parent):
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
