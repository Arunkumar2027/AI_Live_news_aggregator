"""
database.py
------------
All SQLite access lives here. Using plain sqlite3 (stdlib) keeps this
free — no external DB server needed, which matters a lot for a
Rs.1000/month budget.

WAL (Write-Ahead Logging) mode is enabled so the aggregator (writer) and
the Flask app (reader) can both touch the DB at the same time without
"database is locked" errors.
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from config import DB_PATH, CATEGORIES


# ---------------------------------------------------------------------------
# Connection helpers
# ---------------------------------------------------------------------------
@contextmanager
def get_connection():
    """
    Yields a sqlite3 connection with sane defaults, and always closes it.
    Use as:  with get_connection() as conn: ...
    """
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Create the articles table + indexes if they don't already exist."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS articles (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                url          TEXT NOT NULL UNIQUE,
                title        TEXT NOT NULL,
                source       TEXT NOT NULL,
                category     TEXT NOT NULL,
                summary      TEXT,
                published_at TEXT,          -- original RSS pubDate (best-effort text)
                fetched_at   TEXT NOT NULL  -- when WE ingested it (ISO 8601, UTC)
            );
            """
        )
        # Speed up "WHERE url = ?" duplicate checks (also enforced by UNIQUE).
        conn.execute("CREATE INDEX IF NOT EXISTS idx_articles_url ON articles(url);")
        # Speed up category tab filtering + ordering by recency.
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_articles_category_fetched "
            "ON articles(category, fetched_at DESC);"
        )
        # Track feeds that repeatedly fail so we can surface/skip them.
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS feed_health (
                feed_url      TEXT PRIMARY KEY,
                last_success  TEXT,
                last_error    TEXT,
                error_count   INTEGER NOT NULL DEFAULT 0
            );
            """
        )


# ---------------------------------------------------------------------------
# Duplicate check
# ---------------------------------------------------------------------------
def url_exists(url: str) -> bool:
    """Return True if this URL is already in the DB (so we never re-classify it)."""
    with get_connection() as conn:
        row = conn.execute("SELECT 1 FROM articles WHERE url = ? LIMIT 1", (url,)).fetchone()
        return row is not None


# ---------------------------------------------------------------------------
# Inserts
# ---------------------------------------------------------------------------
def insert_article(url: str, title: str, source: str, category: str,
                    summary: str = "", published_at: str = ""):
    """
    Insert a new article. Silently ignores the (rare) race where the same
    URL got inserted between our url_exists() check and this insert —
    the UNIQUE constraint protects us either way.
    """
    fetched_at = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        try:
            conn.execute(
                """
                INSERT INTO articles (url, title, source, category, summary, published_at, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (url, title.strip(), source, category, (summary or "").strip(),
                 published_at, fetched_at),
            )
        except sqlite3.IntegrityError:
            # Duplicate URL slipped in between check and insert — that's fine, skip it.
            pass


def record_feed_result(feed_url: str, success: bool, error_message: str = ""):
    """Track per-feed health so broken feeds are visible instead of failing silently."""
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT error_count FROM feed_health WHERE feed_url = ?", (feed_url,)
        ).fetchone()
        error_count = row["error_count"] if row else 0

        if success:
            conn.execute(
                """
                INSERT INTO feed_health (feed_url, last_success, last_error, error_count)
                VALUES (?, ?, NULL, 0)
                ON CONFLICT(feed_url) DO UPDATE SET
                    last_success = excluded.last_success,
                    error_count = 0
                """,
                (feed_url, now),
            )
        else:
            conn.execute(
                """
                INSERT INTO feed_health (feed_url, last_success, last_error, error_count)
                VALUES (?, NULL, ?, 1)
                ON CONFLICT(feed_url) DO UPDATE SET
                    last_error = excluded.last_error,
                    error_count = feed_health.error_count + 1
                """,
                (feed_url, error_message[:300]),
            )


# ---------------------------------------------------------------------------
# Reads (used by app.py)
# ---------------------------------------------------------------------------
def get_articles(category: str = None, page: int = 1, per_page: int = 24):
    """Return a page of articles, newest first, optionally filtered by category."""
    offset = (page - 1) * per_page
    with get_connection() as conn:
        if category and category in CATEGORIES:
            rows = conn.execute(
                """
                SELECT * FROM articles
                WHERE category = ?
                ORDER BY fetched_at DESC
                LIMIT ? OFFSET ?
                """,
                (category, per_page, offset),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM articles
                ORDER BY fetched_at DESC
                LIMIT ? OFFSET ?
                """,
                (per_page, offset),
            ).fetchall()
        return [dict(r) for r in rows]


def count_articles(category: str = None) -> int:
    with get_connection() as conn:
        if category and category in CATEGORIES:
            row = conn.execute(
                "SELECT COUNT(*) AS c FROM articles WHERE category = ?", (category,)
            ).fetchone()
        else:
            row = conn.execute("SELECT COUNT(*) AS c FROM articles").fetchone()
        return row["c"]


def get_category_counts() -> dict:
    """Return {category: count} for every one of the 8 categories (0 if empty)."""
    counts = {c: 0 for c in CATEGORIES}
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT category, COUNT(*) AS c FROM articles GROUP BY category"
        ).fetchall()
        for r in rows:
            if r["category"] in counts:
                counts[r["category"]] = r["c"]
    return counts


if __name__ == "__main__":
    # Running `python database.py` directly just (re)creates the schema.
    init_db()
    print(f"Database initialised at: {DB_PATH}")
