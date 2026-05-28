"""Extract issue date and expiry date from OCR text (English + Thai)."""
import re
from datetime import date
from dateutil import parser as dateparser

from .thai import (
    EXPIRY_LABELS_TH,
    ISSUE_LABELS_TH,
    maybe_be_to_gregorian,
    normalize_thai,
)

ISSUE_LABELS = [
    r"date\s+of\s+issue",
    r"issue\s+date",
    r"issued\s+on",
    r"issued",
    r"date\s+issued",
    r"\biss\b\.?",
    *ISSUE_LABELS_TH,
]
EXPIRY_LABELS = [
    r"date\s+of\s+expir(?:y|ation)",
    r"expir(?:y|ation)\s+date",
    r"expires?\s+on",
    r"expires?",
    r"valid\s+until",
    r"valid\s+thru",
    r"valid\s+through",
    r"good\s+through",
    r"\bexp\b\.?",
    *EXPIRY_LABELS_TH,
]

DATE_TOKEN = (
    r"("
    r"\d{1,2}[\s./-]\d{1,2}[\s./-]\d{2,4}"
    r"|\d{4}[\s./-]\d{1,2}[\s./-]\d{1,2}"
    r"|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{2,4}"
    r"|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{2,4}"
    r"|\d{1,2}[A-Za-z]{3}\d{2,4}"
    r")"
)


def _build_pattern(labels: list[str]) -> re.Pattern:
    label_alt = "|".join(labels)
    return re.compile(
        rf"(?:{label_alt})[\s:.\-]{{0,5}}(?:.{{0,20}}?){DATE_TOKEN}",
        re.IGNORECASE,
    )


ISSUE_RE = _build_pattern(ISSUE_LABELS)
EXPIRY_RE = _build_pattern(EXPIRY_LABELS)


def _parse(token: str) -> date | None:
    for kwargs in ({"dayfirst": True, "fuzzy": True}, {"fuzzy": True}):
        try:
            parsed = dateparser.parse(token, **kwargs)
            year = maybe_be_to_gregorian(parsed.year)
            return parsed.replace(year=year).date()
        except (ValueError, OverflowError):
            continue
    return None


def _find_first(pattern: re.Pattern, text: str) -> date | None:
    for m in pattern.finditer(text):
        parsed = _parse(m.group(1))
        if parsed:
            return parsed
    return None


def extract_dates(text: str) -> tuple[date | None, date | None]:
    """Return (issue_date, expiry_date). Either may be None.
    Handles English and Thai (Thai digits, Thai month names, Buddhist Era)."""
    # Normalize Thai content first so regexes and dateutil see ASCII digits
    # and English month names.
    text = normalize_thai(text)

    issue = _find_first(ISSUE_RE, text)
    expiry = _find_first(EXPIRY_RE, text)

    if issue is None and expiry is None:
        any_dates = []
        for m in re.finditer(DATE_TOKEN, text):
            d = _parse(m.group(1))
            if d:
                any_dates.append(d)
        if len(any_dates) >= 2:
            any_dates.sort()
            issue, expiry = any_dates[0], any_dates[-1]
        elif len(any_dates) == 1:
            d = any_dates[0]
            if d >= date.today():
                expiry = d
            else:
                issue = d

    return issue, expiry
