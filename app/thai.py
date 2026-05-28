"""Thai language helpers: digit/month normalization and Buddhist Era handling."""
import re

# Thai → Arabic digits.
_THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")

# Thai month names (full + common abbreviations) → English equivalents that
# python-dateutil understands. Order matters: longer strings first so the
# abbreviation doesn't shadow the full form during replacement.
_THAI_MONTHS = [
    ("มกราคม", "January"),    ("ม.ค.", "January"),  ("มค", "January"),
    ("กุมภาพันธ์", "February"), ("ก.พ.", "February"), ("กพ", "February"),
    ("มีนาคม", "March"),      ("มี.ค.", "March"),    ("มีค", "March"),
    ("เมษายน", "April"),      ("เม.ย.", "April"),    ("เมย", "April"),
    ("พฤษภาคม", "May"),       ("พ.ค.", "May"),       ("พค", "May"),
    ("มิถุนายน", "June"),      ("มิ.ย.", "June"),     ("มิย", "June"),
    ("กรกฎาคม", "July"),      ("ก.ค.", "July"),      ("กค", "July"),
    ("สิงหาคม", "August"),    ("ส.ค.", "August"),    ("สค", "August"),
    ("กันยายน", "September"), ("ก.ย.", "September"), ("กย", "September"),
    ("ตุลาคม", "October"),    ("ต.ค.", "October"),   ("ตค", "October"),
    ("พฤศจิกายน", "November"),("พ.ย.", "November"),  ("พย", "November"),
    ("ธันวาคม", "December"),  ("ธ.ค.", "December"),  ("ธค", "December"),
]

# Buddhist Era is +543 years from Gregorian. Any year above this threshold
# is almost certainly BE (BE 2400 = 1857 AD, Gregorian 2400 is too far out).
BE_THRESHOLD = 2400


_BE_MARKERS = re.compile(r"พ\.?\s*ศ\.?")  # พ.ศ. / พศ — Buddhist Era marker


def normalize_thai(text: str) -> str:
    """Make Thai-laden text parseable by dateutil and our regexes:
    convert Thai digits to Arabic, Thai month names to English, and strip
    the พ.ศ. (Buddhist Era) marker so it doesn't sit between month and year."""
    if not text:
        return text
    out = text.translate(_THAI_DIGITS)
    for th, en in _THAI_MONTHS:
        out = out.replace(th, en)
    out = _BE_MARKERS.sub(" ", out)
    # Collapse repeated whitespace introduced above.
    out = re.sub(r"[ \t]{2,}", " ", out)
    return out


def maybe_be_to_gregorian(year: int) -> int:
    """If a year looks like Buddhist Era (≥ 2400), convert to Gregorian."""
    return year - 543 if year >= BE_THRESHOLD else year


# Thai date labels — folded into the English label lists in dates.py.
ISSUE_LABELS_TH = [
    r"วันออกบัตร",
    r"วันที่ออก",
    r"วันออก",
    r"ออกให้\s*(?:ณ\s*วันที่)?",
    r"ออกบัตร",
]
EXPIRY_LABELS_TH = [
    r"วันหมดอายุ",
    r"หมดอายุ",
    r"วันสิ้นอายุ",
    r"สิ้นอายุ",
    r"ใช้ได้ถึง",
    r"วันที่หมดอายุ",
    r"สิ้นสุด",
]


# Loose check: does the string contain Thai characters?
_THAI_RANGE = re.compile(r"[฀-๿]")
def contains_thai(text: str) -> bool:
    return bool(_THAI_RANGE.search(text or ""))
