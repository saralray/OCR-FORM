import asyncio
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import db
from .config import INBOX_DIR, PROCESSED_DIR
from .ocr import IMAGE_EXTS, PDF_EXTS
from .pipeline import process_file
from .watcher import watch_inbox

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("api")

SUPPORTED = IMAGE_EXTS | PDF_EXTS
STATIC_DIR = Path(__file__).parent / "static"
UPLOADS_DIR = INBOX_DIR.parent / "uploads"


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    stop_event = asyncio.Event()
    watcher_task = asyncio.create_task(watch_inbox(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        watcher_task.cancel()
        try:
            await watcher_task
        except (asyncio.CancelledError, Exception):
            pass


app = FastAPI(title="OCR Expiry Monitor", lifespan=lifespan)


@app.post("/api/scan")
async def scan(file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED:
        raise HTTPException(400, f"Unsupported file type: {suffix}")

    # Stage upload in /data/uploads (outside the watched inbox), then process.
    # The pipeline will rename + move it to /data/processed.
    stem = Path(file.filename).stem
    dest = UPLOADS_DIR / f"{stem}_{int(time.time()*1000)}{suffix}"
    dest.write_bytes(await file.read())

    return JSONResponse(await process_file(dest, source="upload"))


@app.get("/api/documents")
async def documents(limit: int = 200):
    return db.list_documents(limit=limit)


@app.get("/api/documents/{doc_id}")
async def document(doc_id: int):
    row = db.get_document(doc_id)
    if not row:
        raise HTTPException(404, "Not found")
    return row


def _safe_processed_path(filename: str) -> Path:
    """Resolve `filename` inside PROCESSED_DIR and refuse anything outside it."""
    base = PROCESSED_DIR.resolve()
    target = (PROCESSED_DIR / filename).resolve()
    if base != target and base not in target.parents:
        raise HTTPException(400, "Invalid path")
    return target


@app.get("/api/documents/{doc_id}/download")
async def download_document(doc_id: int):
    row = db.get_document(doc_id)
    if not row:
        raise HTTPException(404, "Not found")
    path = _safe_processed_path(row["filename"])
    if not path.is_file():
        raise HTTPException(404, "File missing on disk")
    return FileResponse(path, filename=row["filename"])


@app.delete("/api/documents/{doc_id}")
async def delete_document(doc_id: int):
    row = db.get_document(doc_id)
    if not row:
        raise HTTPException(404, "Not found")
    file_removed = False
    try:
        path = _safe_processed_path(row["filename"])
        if path.is_file():
            path.unlink()
            file_removed = True
    except HTTPException:
        raise
    except OSError as e:
        log.warning("Could not delete %s: %s", row["filename"], e)
    db.delete_document(doc_id)
    return {"ok": True, "file_removed": file_removed}


@app.get("/healthz")
async def healthz():
    return {"ok": True}


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def dashboard():
    return FileResponse(STATIC_DIR / "index.html")
