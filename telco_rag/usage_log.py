"""Usage log: one SQLite row per tool call (docs/SERVER.md). The query text is never stored."""
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from telco_rag import config

TABLE = """CREATE TABLE IF NOT EXISTS usage (
    time TEXT, role TEXT, query_chars INTEGER, status TEXT, result_count INTEGER,
    sources TEXT, refreshed INTEGER, duration_ms INTEGER, error TEXT)"""


def open_log(path=None):
    """Open data/usage.db (or path), creating the folder and table if missing."""
    path = Path(path or config.DATA_DIR / "usage.db")
    path.parent.mkdir(parents=True, exist_ok=True)
    # The server may call from another thread, so allow it; each insert is one commit.
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.execute(TABLE)
    conn.commit()
    return conn


def record_call(conn, role, query_chars, status, result_count=0, sources=(),
                refreshed=False, duration_ms=0, error=None):
    """Insert one row. A logging failure goes to stderr and never breaks the search."""
    try:
        conn.execute("INSERT INTO usage VALUES (?,?,?,?,?,?,?,?,?)",
                     (datetime.now(timezone.utc).isoformat(timespec="seconds"), role,
                      query_chars, status, result_count, ", ".join(sources),
                      int(refreshed), duration_ms, error))
        conn.commit()
    except Exception as e:
        print(f"usage log failed: {e}", file=sys.stderr)
