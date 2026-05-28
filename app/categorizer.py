"""Filename slug helper for free-form, LLM-derived categories.

Categorization itself now lives in app/llm.py — there is no preset list.
This module only contains the helper that turns a category string
(English or Thai) into a filesystem-friendly token.
"""
import re

# Characters that are illegal or troublesome in filenames on common filesystems,
# plus whitespace. Everything else — including Thai combining marks (vowels,
# tone marks) and CJK — is preserved.
_UNSAFE = re.compile(r"[\\/:*?\"<>|\s]+")


def category_slug(category: str | None) -> str:
    """Return a compact, filesystem-safe token for `category`.

    Preserves Unicode (so Thai labels like `บัตรประชาชน` survive intact)
    while removing path-illegal characters and whitespace.
    """
    if not category:
        return "Unknown"
    s = _UNSAFE.sub("", category).lstrip(".")
    return s or "Unknown"
