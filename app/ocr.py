import json
from pathlib import Path

import httpx

from .config import (
    TYPHOON_API_KEY,
    TYPHOON_MAX_TOKENS,
    TYPHOON_MODEL,
    TYPHOON_PAGES,
    TYPHOON_REPETITION_PENALTY,
    TYPHOON_TASK_TYPE,
    TYPHOON_TEMPERATURE,
    TYPHOON_TOP_P,
)

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
PDF_EXTS = {".pdf"}
TYPHOON_URL = "https://api.opentyphoon.ai/v1/ocr"


async def extract_text(file_path: Path, pages: list[int] | None = None) -> str:
    ext = file_path.suffix.lower()
    if ext not in IMAGE_EXTS and ext not in PDF_EXTS:
        raise ValueError(f"Unsupported file type: {ext}")
    if not TYPHOON_API_KEY:
        raise RuntimeError("TYPHOON_API_KEY is not set")

    data = {
        "model": TYPHOON_MODEL,
        "task_type": TYPHOON_TASK_TYPE,
        "max_tokens": str(TYPHOON_MAX_TOKENS),
        "temperature": str(TYPHOON_TEMPERATURE),
        "top_p": str(TYPHOON_TOP_P),
        "repetition_penalty": str(TYPHOON_REPETITION_PENALTY),
    }
    pages = pages if pages is not None else TYPHOON_PAGES
    if pages:
        data["pages"] = json.dumps(pages)

    headers = {"Authorization": f"Bearer {TYPHOON_API_KEY}"}

    with open(file_path, "rb") as f:
        files = {"file": (file_path.name, f, "application/octet-stream")}
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(TYPHOON_URL, files=files, data=data, headers=headers)

    if resp.status_code != 200:
        raise RuntimeError(f"Typhoon OCR error {resp.status_code}: {resp.text}")

    result = resp.json()
    chunks: list[str] = []
    for page in result.get("results", []):
        if not page.get("success"):
            err = page.get("error", "unknown")
            chunks.append(f"[OCR error on {page.get('filename', 'page')}: {err}]")
            continue
        content = page["message"]["choices"][0]["message"]["content"]
        try:
            parsed = json.loads(content)
            chunks.append(parsed.get("natural_text", content))
        except json.JSONDecodeError:
            chunks.append(content)

    return "\n\n".join(chunks)
