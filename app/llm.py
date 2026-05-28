"""Local-LLM document analyzer (Ollama).

Asks the model for the document's category and key dates as a JSON object.
The category is *not* drawn from a fixed list — the model picks whatever
short noun phrase best describes the document (e.g. "Passport",
"Health Insurance Policy", "ใบขับขี่ส่วนบุคคล").
"""
import json
import logging
import re
from datetime import date

import httpx

from .config import (
    OLLAMA_MAX_TEXT_CHARS,
    OLLAMA_MODEL,
    OLLAMA_TIMEOUT_SEC,
    OLLAMA_URL,
)

log = logging.getLogger("llm")

BASE_PROMPT = """You analyze document text extracted by OCR and return structured data.

Return a JSON object with EXACTLY these keys:
  "category"     : a short, specific noun phrase naming the document type
                   (e.g. "Passport", "Driver License", "Health Insurance Policy",
                   "Vehicle Registration", "Tax Invoice", "Birth Certificate",
                   "ใบขับขี่", "บัตรประชาชน"). Use the document's own language
                   when obvious. Title Case for English. Max 4 words. Never null.
  "issue_date"   : date the document was issued, ISO format "YYYY-MM-DD",
                   or null if not present.
  "expiry_date"  : date the document expires or becomes invalid, ISO format
                   "YYYY-MM-DD", or null if not present.

Rules for dates:
  - Always convert Buddhist Era years (BE, e.g. 2570) to Gregorian by subtracting 543.
  - Thai digits ๐-๙ are 0-9.
  - If two dates are present and labels are unclear, the earlier is "issue_date"
    and the later is "expiry_date".
  - Never invent a date. If unsure, use null.

Output ONLY the JSON object, no commentary, no markdown fences."""

CATEGORY_REUSE_INSTRUCTION = """

The following categories already exist in this system. If this document fits
ANY of them, you MUST reuse the EXACT string from this list (same spelling,
casing, language). Only invent a new category if NONE of these fit:
{known_list}"""


def _build_prompt(known_categories: list[str]) -> str:
    if not known_categories:
        return BASE_PROMPT
    listed = "\n".join(f"  - {c}" for c in known_categories)
    return BASE_PROMPT + CATEGORY_REUSE_INSTRUCTION.format(known_list=listed)


_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_iso(s: str | None) -> date | None:
    if not s or not isinstance(s, str) or not _DATE_RE.match(s):
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


async def analyze(text: str, known_categories: list[str] | None = None) -> dict:
    """Return {'category': str, 'issue_date': date|None, 'expiry_date': date|None}.

    If `known_categories` is provided, the model is told to reuse one of those
    names verbatim when the document fits, instead of inventing a near-duplicate.

    Raises on network/model failure so the caller can fall back."""
    if not text or not text.strip():
        return {"category": "Unknown", "issue_date": None, "expiry_date": None}

    snippet = text.strip()[:OLLAMA_MAX_TEXT_CHARS]
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": _build_prompt(known_categories or [])},
            {"role": "user", "content": f"Document text:\n\n{snippet}"},
        ],
        "format": "json",
        "stream": False,
        "options": {"temperature": 0.0, "num_predict": 256},
    }

    async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT_SEC) as client:
        resp = await client.post(f"{OLLAMA_URL}/api/chat", json=payload)
        resp.raise_for_status()
    body = resp.json()
    content = body.get("message", {}).get("content", "")
    try:
        obj = json.loads(content)
    except json.JSONDecodeError:
        log.warning("LLM returned non-JSON content: %r", content[:200])
        raise

    category = (obj.get("category") or "Unknown").strip() or "Unknown"
    return {
        "category": category,
        "issue_date": _parse_iso(obj.get("issue_date")),
        "expiry_date": _parse_iso(obj.get("expiry_date")),
    }
