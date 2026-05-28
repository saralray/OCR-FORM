import sqlite3
from contextlib import contextmanager
from datetime import datetime, date
from typing import Iterator

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    original_filename TEXT,
    source TEXT NOT NULL,                 -- 'upload' | 'watch' | 'api'
    category TEXT,
    issue_date TEXT,
    expiry_date TEXT,
    status TEXT NOT NULL,
    days_until_expiry INTEGER,
    raw_text TEXT,
    error TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_docs_created ON documents(created_at DESC);
"""

# Columns added after first release; safe-ALTER on startup.
MIGRATIONS = [
    "ALTER TABLE documents ADD COLUMN category TEXT",
    "ALTER TABLE documents ADD COLUMN original_filename TEXT",
]


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        for stmt in MIGRATIONS:
            try:
                conn.execute(stmt)
            except sqlite3.OperationalError:
                pass  # column already exists


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def insert_document(
    *,
    filename: str,
    original_filename: str | None,
    source: str,
    category: str | None,
    issue_date: date | None,
    expiry_date: date | None,
    status: str,
    days_until_expiry: int | None,
    raw_text: str | None,
    error: str | None,
) -> int:
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO documents
                (filename, original_filename, source, category, issue_date, expiry_date,
                 status, days_until_expiry, raw_text, error, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                filename,
                original_filename,
                source,
                category,
                issue_date.isoformat() if issue_date else None,
                expiry_date.isoformat() if expiry_date else None,
                status,
                days_until_expiry,
                raw_text,
                error,
                datetime.utcnow().isoformat(timespec="seconds"),
            ),
        )
        return cur.lastrowid


def list_documents(limit: int = 200) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, filename, original_filename, source, category,
                   issue_date, expiry_date, status, days_until_expiry,
                   error, created_at
            FROM documents ORDER BY id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_document(doc_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM documents WHERE id = ?", (doc_id,)
        ).fetchone()
        return dict(row) if row else None


def delete_document(doc_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        return cur.rowcount > 0


def list_categories() -> list[str]:
    """Distinct, non-null, non-empty categories used so far, most-used first."""
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT category, COUNT(*) AS n
            FROM documents
            WHERE category IS NOT NULL AND TRIM(category) != ''
              AND category != 'Unknown'
            GROUP BY category
            ORDER BY n DESC, category ASC
            """
        ).fetchall()
        return [r["category"] for r in rows]
