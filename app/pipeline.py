"""End-to-end: file -> OCR -> LLM analyze -> rename/move -> persist -> notify.

The LLM (Ollama) is the primary source for category, issue date, and expiry date.
If the LLM call fails (network, model not loaded, malformed JSON) we still record
the document — falling back to regex-based date extraction so users don't lose data."""
import logging
import re
import shutil
from datetime import date
from pathlib import Path

from . import db, llm, notifier
from .categorizer import category_slug
from .config import EXPIRY_WARNING_DAYS, PROCESSED_DIR
from .dates import extract_dates as regex_extract_dates
from .ocr import extract_text

log = logging.getLogger("pipeline")


def _classify(expiry: date | None) -> tuple[str, int | None]:
    if expiry is None:
        return "unknown", None
    delta = (expiry - date.today()).days
    if delta < 0:
        return "expired", delta
    if delta <= EXPIRY_WARNING_DAYS:
        return "expiring_soon", delta
    return "valid", delta


_SLUG_RE = re.compile(r"[^\w.-]+", re.UNICODE)


def _safe_stem(stem: str) -> str:
    cleaned = _SLUG_RE.sub("-", stem).strip("-._")
    return cleaned or "doc"


def _build_filename(category: str, expiry: date | None, issue: date | None, original: Path) -> str:
    cat = category_slug(category)
    if expiry:
        datepart = expiry.strftime("%Y%m%d")
    elif issue:
        datepart = "iss" + issue.strftime("%Y%m%d")
    else:
        datepart = "NODATE"
    stem = _safe_stem(original.stem)
    ext = original.suffix.lower()
    return f"{cat}_{datepart}_{stem}{ext}"


def _move_to_processed(src: Path, new_name: str) -> Path:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    dest = PROCESSED_DIR / new_name
    if dest.exists():
        i = 2
        stem, ext = Path(new_name).stem, Path(new_name).suffix
        while (PROCESSED_DIR / f"{stem}-{i}{ext}").exists():
            i += 1
        dest = PROCESSED_DIR / f"{stem}-{i}{ext}"
    shutil.move(str(src), str(dest))
    return dest


def _canonicalize_category(category: str, known: list[str]) -> str:
    """If the LLM-returned category matches an existing one (case/whitespace
    insensitive), return the existing canonical spelling. Otherwise return as-is."""
    if not category:
        return "Unknown"
    needle = category.strip().casefold()
    if not needle:
        return "Unknown"
    for k in known:
        if k.strip().casefold() == needle:
            return k
    return category.strip()


async def _analyze_text(text: str) -> tuple[str, date | None, date | None, str | None]:
    """Return (category, issue, expiry, warning). LLM first, regex fallback for dates."""
    known = db.list_categories()
    try:
        result = await llm.analyze(text, known_categories=known)
        category = _canonicalize_category(result["category"], known)
        return category, result["issue_date"], result["expiry_date"], None
    except Exception as e:
        log.warning("LLM analyze failed (%s); falling back to regex date extraction", e)
        issue, expiry = regex_extract_dates(text)
        return "Unknown", issue, expiry, f"llm_unavailable: {type(e).__name__}: {e}"


async def process_file(file_path: Path, source: str) -> dict:
    """Run the full pipeline on a saved file. Always records a row."""
    original_name = file_path.name
    text: str | None = None
    issue: date | None = None
    expiry: date | None = None
    category = "Unknown"
    error: str | None = None

    try:
        text = await extract_text(file_path)
        category, issue, expiry, warn = await _analyze_text(text)
        if warn:
            error = warn
        status, days = _classify(expiry)
    except Exception as e:
        status, days = "error", None
        error = f"{type(e).__name__}: {e}"

    new_name = _build_filename(category, expiry, issue, file_path)
    try:
        final_path = _move_to_processed(file_path, new_name)
    except Exception as e:
        final_path = file_path
        error = f"{error + '; ' if error else ''}move_failed: {e}"

    doc_id = db.insert_document(
        filename=final_path.name,
        original_filename=original_name,
        source=source,
        category=category,
        issue_date=issue,
        expiry_date=expiry,
        status=status,
        days_until_expiry=days,
        raw_text=text,
        error=error,
    )

    await notifier.send_scan_result(
        filename=final_path.name,
        original_filename=original_name,
        category=category,
        issue_date=issue,
        expiry_date=expiry,
        status=status,
        days_until_expiry=days,
        error=error,
    )

    return {
        "id": doc_id,
        "filename": final_path.name,
        "original_filename": original_name,
        "category": category,
        "issue_date": issue.isoformat() if issue else None,
        "expiry_date": expiry.isoformat() if expiry else None,
        "status": status,
        "days_until_expiry": days,
        "error": error,
    }
