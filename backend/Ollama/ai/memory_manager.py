from __future__ import annotations

import json
import os
import sqlite3
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class ChatMessage:
    role: str
    content: str
    at: float


class MemoryManager:
    """SQLite-backed chat memory with trimming for performance."""

    def __init__(self, sqlite_path: str) -> None:
        self.sqlite_path = sqlite_path
        os.makedirs(os.path.dirname(sqlite_path), exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.sqlite_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    created_at REAL,
                    updated_at REAL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT,
                    role TEXT,
                    content TEXT,
                    at REAL,
                    FOREIGN KEY(conversation_id) REFERENCES conversations(id)
                )
                """
            )
            conn.commit()

    def upsert_conversation(self, conversation_id: str, title: str | None = None) -> None:
        now = time.time()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()

            if row is None:
                conn.execute(
                    "INSERT INTO conversations(id, title, created_at, updated_at) VALUES(?,?,?,?)",
                    (conversation_id, title or "New chat", now, now),
                )
            else:
                if title is not None:
                    conn.execute(
                        "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                        (title, now, conversation_id),
                    )
                else:
                    conn.execute(
                        "UPDATE conversations SET updated_at = ? WHERE id = ?",
                        (now, conversation_id),
                    )
            conn.commit()

    def add_message(self, conversation_id: str, role: str, content: str, at: float | None = None) -> None:
        at = at or time.time()
        self.upsert_conversation(conversation_id)
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO messages(conversation_id, role, content, at) VALUES(?,?,?,?)",
                (conversation_id, role, content, at),
            )
            conn.commit()

    def get_recent_messages(self, conversation_id: str, limit: int = 40) -> List[ChatMessage]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT role, content, at
                FROM messages
                WHERE conversation_id = ?
                ORDER BY at DESC
                LIMIT ?
                """,
                (conversation_id, limit),
            ).fetchall()

        # Reverse chronological into chronological.
        msgs = [ChatMessage(role=r["role"], content=r["content"], at=r["at"]) for r in rows]
        msgs.reverse()
        return msgs

    def list_conversations(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, title, created_at, updated_at
                FROM conversations
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [
            {
                "id": r["id"],
                "title": r["title"],
                "createdAt": r["created_at"],
                "updatedAt": r["updated_at"],
            }
            for r in rows
        ]

    def delete_conversation(self, conversation_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
            conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            conn.commit()

