from __future__ import annotations

"""SQLite-backed chat sessions + messages for Riko.

Storage is local-only.

Schema (created automatically if missing):
- conversations(id TEXT PRIMARY KEY, title TEXT, created_at TEXT, updated_at TEXT)
- messages(id INTEGER PRIMARY KEY AUTOINCREMENT,
           conversation_id TEXT NOT NULL,
           role TEXT NOT NULL,
           content TEXT NOT NULL,
           created_at TEXT NOT NULL,
           FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE)
- meta(key TEXT PRIMARY KEY, value TEXT)

Meta key:
- last_active_conversation_id
"""

import os
import sqlite3
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_DEFAULT_DB_PATH = os.path.join(_PROJECT_ROOT, "backend", "database", "riko.db")

_DB_PATH = os.getenv("RIKO_CHAT_DB_PATH", _DEFAULT_DB_PATH)


_lock = threading.RLock()


def _utc_iso(ts: Optional[float] = None) -> str:
    if ts is None:
        ts = time.time()
    return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(ts))


def _make_id() -> str:
    # short+unique; stable enough for local usage
    return "c_" + uuid.uuid4().hex


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_schema() -> None:
    with _lock:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id)
                        REFERENCES conversations(id)
                        ON DELETE CASCADE
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
                """
            )
            conn.commit()
        finally:
            conn.close()


_ensure_schema()


@dataclass(frozen=True)
class ChatConversation:
    id: str
    title: str
    created_at: str
    updated_at: str


def create_conversation(title: str = "New chat") -> str:
    conv_id = _make_id()
    now = _utc_iso()

    with _lock:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO conversations (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (conv_id, title or "New chat", now, now),
            )
            # set as last active
            cur.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                ("last_active_conversation_id", conv_id),
            )
            conn.commit()
        finally:
            conn.close()

    return conv_id


def set_last_active_conversation(conversation_id: str) -> None:
    if not conversation_id:
        return
    with _lock:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                ("last_active_conversation_id", conversation_id),
            )
            conn.commit()
        finally:
            conn.close()


def get_last_active_conversation_id() -> Optional[str]:
    with _lock:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT value FROM meta WHERE key=?",
                ("last_active_conversation_id",),
            )
            row = cur.fetchone()
            if not row:
                return None
            v = row["value"]
            return v or None
        finally:
            conn.close()


def list_conversations(limit: int = 200) -> List[ChatConversation]:
    limit = max(1, int(limit))
    with _lock:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT id, title, created_at, updated_at
                FROM conversations
                ORDER BY datetime(updated_at) DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = cur.fetchall()
            return [
                ChatConversation(
                    id=r["id"],
                    title=r["title"],
                    created_at=r["created_at"],
                    updated_at=r["updated_at"],
                )
                for r in rows
            ]
        finally:
            conn.close()


def load_conversation(conversation_id: str) -> Dict[str, Any]:
    with _lock:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, title, created_at, updated_at FROM conversations WHERE id=?",
                (conversation_id,),
            )
            c = cur.fetchone()
            if not c:
                return {}

            cur.execute(
                "SELECT role, content, created_at FROM messages WHERE conversation_id=? ORDER BY datetime(created_at) ASC, id ASC",
                (conversation_id,),
            )
            msgs = cur.fetchall()
            return {
                "id": c["id"],
                "title": c["title"],
                "createdAt": c["created_at"],
                "updatedAt": c["updated_at"],
                "messages": [
                    {"role": r["role"], "content": r["content"], "at": r["created_at"]} for r in msgs
                ],
            }
        finally:
            conn.close()


def set_conversation_title(conversation_id: str, title: str) -> None:
    if not conversation_id:
        return
    title = (title or "").strip() or "Untitled"
    with _lock:
        conn = _connect()
        try:
            cur = conn.cursor()
            now = _utc_iso()
            cur.execute(
                "UPDATE conversations SET title=?, updated_at=? WHERE id=?",
                (title, now, conversation_id),
            )
            conn.commit()
        finally:
            conn.close()


def delete_conversation(conversation_id: str) -> None:
    if not conversation_id:
        return
    with _lock:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute("DELETE FROM conversations WHERE id=?", (conversation_id,))
            conn.commit()
        finally:
            conn.close()


def add_message(conversation_id: str, role: str, content: str) -> None:
    if not conversation_id:
        return
    role = (role or "").strip().lower()
    if role not in {"user", "assistant"}:
        return
    content = (content or "").strip()
    if not content:
        return

    now = _utc_iso()

    with _lock:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (conversation_id, role, content, now),
            )
            cur.execute(
                "UPDATE conversations SET updated_at=? WHERE id=?",
                (now, conversation_id),
            )
            # always mark last active when we add something
            cur.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                ("last_active_conversation_id", conversation_id),
            )
            conn.commit()
        finally:
            conn.close()


def get_recent_messages(conversation_id: str, limit_messages: int = 20) -> List[Dict[str, str]]:
    limit_messages = max(1, int(limit_messages))
    with _lock:
        conn = _connect()
        try:
            cur = conn.cursor()
            # order desc for efficiency then reverse
            cur.execute(
                """
                SELECT role, content, created_at
                FROM messages
                WHERE conversation_id=?
                ORDER BY datetime(created_at) DESC, id DESC
                LIMIT ?
                """,
                (conversation_id, limit_messages),
            )
            rows = cur.fetchall()
            rows.reverse()
            return [
                {"role": r["role"], "content": r["content"], "at": r["created_at"]}
                for r in rows
            ]
        finally:
            conn.close()


def get_conversation_message_count(conversation_id: str) -> int:
    with _lock:
        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT COUNT(1) AS cnt FROM messages WHERE conversation_id=?",
                (conversation_id,),
            )
            row = cur.fetchone()
            return int(row["cnt"]) if row else 0
        finally:
            conn.close()

