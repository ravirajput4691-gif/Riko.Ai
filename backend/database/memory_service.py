from __future__ import annotations

"""Minimal local memory service backed by SQLite.

Table: memory(id, key, value, created_at)

- save_memory(key, value)
- get_memory(key)
- search_memory(query)

Includes friendly error handling (no stack traces for UI).
"""

import time
import sqlite3
from typing import List, Optional

from backend.database.db import get_connection


def init_db() -> None:
    """Create the memory table if it doesn't exist."""
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT NOT NULL,
                value TEXT NOT NULL,
                created_at REAL NOT NULL
            )
            """
        )
        # Optional index for faster lookups.
        cur.execute("CREATE INDEX IF NOT EXISTS idx_memory_key ON memory(key)")
        conn.commit()
    except Exception:
        # No UI here; caller should handle success/failure.
        pass
    finally:
        if conn is not None:
            conn.close()


def _normalize_key(key: str) -> str:
    return (key or "").strip()


def save_memory(key: str, value: str) -> str:
    """Persist memory. Returns a user-friendly status message."""

    k = _normalize_key(key)
    v = (value or "").strip()

    if not k or not v:
        return "Please provide both a memory key and value."

    conn = None
    try:
        init_db()
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO memory(key, value, created_at) VALUES (?, ?, ?)",
            (k, v, time.time()),
        )
        conn.commit()
        return "Saved."
    except sqlite3.Error:
        return "Could not save memory right now."
    except Exception:
        return "Could not save memory right now."
    finally:
        if conn is not None:
            conn.close()


def get_memory(key: str) -> str:
    """Get the most recent memory value for a key."""

    k = _normalize_key(key)
    if not k:
        return ""

    conn = None
    try:
        init_db()
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT value FROM memory WHERE key=? ORDER BY id DESC LIMIT 1",
            (k,),
        )
        row = cur.fetchone()
        return (row[0] if row else "").strip()
    except sqlite3.Error:
        return ""
    except Exception:
        return ""
    finally:
        if conn is not None:
            conn.close()


def search_memory(query: str) -> List[str]:
    """Search memory by key or value substring (case-insensitive)."""

    q = (query or "").strip()
    if not q:
        return []

    conn = None
    try:
        init_db()
        conn = get_connection()
        cur = conn.cursor()
        # Use LIKE for simple substring search.
        cur.execute(
            """
            SELECT key, value, created_at
            FROM memory
            WHERE LOWER(key) LIKE LOWER(?) OR LOWER(value) LIKE LOWER(?)
            ORDER BY created_at DESC
            LIMIT 8
            """,
            (f"%{q}%", f"%{q}%"),
        )
        rows = cur.fetchall() or []
        out: List[str] = []
        for key, value, _created_at in rows:
            value_s = (value or "").strip()
            if value_s:
                out.append(f"{key}: {value_s}")
        return out
    except Exception:
        return []
    finally:
        if conn is not None:
            conn.close()

