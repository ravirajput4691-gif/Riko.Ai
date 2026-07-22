from __future__ import annotations

"""SQLite database helpers for Riko.

Keeps a single connection per call (simple + safe for the current codebase).
"""

import os
import sqlite3
from typing import Optional


_DB_PATH = os.path.join(os.path.dirname(__file__), "riko.db")


def get_db_path() -> str:
    return _DB_PATH


def get_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    path = db_path or _DB_PATH
    conn = sqlite3.connect(path)
    # Return rows as tuples; keep minimal.
    return conn

