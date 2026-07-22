from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from .memory_manager import MemoryManager


class ConversationManager:
    """High-level conversation operations on top of MemoryManager."""

    def __init__(self, memory: MemoryManager) -> None:
        self.memory = memory

    def new_conversation_id(self) -> str:
        return "c_" + uuid.uuid4().hex

    def ensure_conversation(self, conversation_id: str, first_user_text: str | None = None) -> None:
        title = None
        if first_user_text:
            # Basic title strategy; frontend can also do this.
            t = first_user_text.strip().replace("\n", " ")
            title = t[:60] + ("…" if len(t) > 60 else "")
        self.memory.upsert_conversation(conversation_id, title=title)

    def add_user(self, conversation_id: str, text: str) -> None:
        self.ensure_conversation(conversation_id, first_user_text=text)
        self.memory.add_message(conversation_id, role="user", content=text, at=time.time())

    def add_assistant(self, conversation_id: str, text: str) -> None:
        self.ensure_conversation(conversation_id)
        self.memory.add_message(conversation_id, role="assistant", content=text, at=time.time())

    def get_history(self, conversation_id: str, limit: int = 40) -> List[Dict[str, str]]:
        msgs = self.memory.get_recent_messages(conversation_id, limit=limit)
        return [{"role": m.role, "content": m.content} for m in msgs]

    def list_conversations(self, limit: int = 50) -> List[Dict[str, Any]]:
        return self.memory.list_conversations(limit=limit)

