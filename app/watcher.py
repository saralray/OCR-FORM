"""Background watcher for the inbox folder."""
import asyncio
import logging
from pathlib import Path

from watchfiles import awatch, Change

from .config import INBOX_DIR
from .ocr import IMAGE_EXTS, PDF_EXTS
from .pipeline import process_file

log = logging.getLogger("watcher")
SUPPORTED = IMAGE_EXTS | PDF_EXTS


async def _handle(path: Path) -> None:
    if not path.is_file() or path.suffix.lower() not in SUPPORTED:
        return
    log.info("Processing dropped file: %s", path.name)
    try:
        await process_file(path, source="watch")
    except Exception:
        log.exception("Pipeline failed on %s", path.name)


async def _scan_existing() -> None:
    if not INBOX_DIR.exists():
        return
    for p in sorted(INBOX_DIR.iterdir()):
        await _handle(p)


async def watch_inbox(stop_event: asyncio.Event) -> None:
    log.info("Watching %s", INBOX_DIR)
    await _scan_existing()
    async for changes in awatch(str(INBOX_DIR), stop_event=stop_event):
        for change, raw_path in changes:
            if change in (Change.added, Change.modified):
                await asyncio.sleep(0.3)  # let writers finish
                await _handle(Path(raw_path))
