"""backend.ai.memory_manager

Persistent user preferences + lightweight memory retrieval for Riko.

This module is intentionally backend-only and must never crash the UI.
It uses the existing SQLite helper:
- backend/database/memory_service.py

Where it is used:
- backend/ai/provider_manager.py loads *relevant* memory and injects it
  into the final prompt sent to the online provider.

How memory is stored:
- We store key/value pairs in SQLite table `memory`.
- Keys are normalized and namespaced as: user:<field>
  Examples:
    user:name
    user:language
    user:wake_word
    user:repeated_instructions
    user:project_details

This is NOT model fine-tuning.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Optional

from backend.database.memory_service import get_memory, save_memory, search_memory


# --- Namespacing helpers ---

def _ns_user_key(field: str) -> str:
    field = (field or "").strip().lower().replace(" ", "_")
    return f"user:{field}" if field else "user:"


@dataclass(frozen=True)
class UserMemory:
    """Convenience wrapper for known preference fields."""

    name: str = ""
    language: str = ""
    wake_word: str = ""
    project_details: str = ""
    repeated_instructions: str = ""

    def to_injection_text(self) -> str:
        """Render for injection into a system prompt."""

        parts = []
        if self.name:
            parts.append(f"Name: {self.name}")
        if self.language:
            parts.append(f"Preferred language: {self.language}")
        if self.project_details:
            parts.append(f"Project details: {self.project_details}")
        if self.wake_word:
            parts.append(f"Wake word: {self.wake_word}")
        if self.repeated_instructions:
            parts.append(f"Repeated instructions: {self.repeated_instructions}")

        if not parts:
            return "(no saved user preferences yet)"

        return "\n".join(parts)


def get_user_memory(user_id: str | None = None) -> UserMemory:
    """Load the latest stored preference fields.

    The app appears single-user today; `user_id` is accepted for future
    expansion but not required for current behavior.
    """

    # Single-user storage: ignore user_id for now.
    name = get_memory(_ns_user_key("name"))
    language = get_memory(_ns_user_key("language"))
    wake_word = get_memory(_ns_user_key("wake_word"))
    project_details = get_memory(_ns_user_key("project_details"))
    repeated_instructions = get_memory(_ns_user_key("repeated_instructions"))

    return UserMemory(
        name=name,
        language=language,
        wake_word=wake_word,
        project_details=project_details,
        repeated_instructions=repeated_instructions,
    )


def update_user_memory(field: str, value: str, user_id: str | None = None) -> str:
    """Save/overwrite a preference field.

    Returns a user-friendly status message.
    """

    field = (field or "").strip().lower()
    if not field:
        return "Please provide a memory field name."

    v = (value or "").strip()
    if not v:
        return "Please provide a non-empty value."

    # Single-user storage: ignore user_id for now.
    key = _ns_user_key(field)
    return save_memory(key, v)


# --- Query-time relevance ---

def _extract_candidate_tokens(query: str) -> list[str]:
    q = (query or "").strip().lower()
    if not q:
        return []

    # Keep tokens meaningful and short.
    tokens = re.findall(r"[a-z0-9_]{2,}", q)
    return list(dict.fromkeys(tokens))[:24]


def load_relevant_memory(query: str, user_id: str | None = None) -> str:
    """Load memory relevant to the user query.

    Strategy:
    1) Always load the known preference fields (name/language/etc.) because
       these impact tone + behavior.
    2) Additionally, use SQLite substring search to find any other
       saved memories that match the query.

    Return value is meant to be injected into the provider prompt.
    """

    try:
        user_mem = get_user_memory(user_id=user_id)
        base = user_mem.to_injection_text()

        # Additional free-form memories (if user uses remember that ...)
        tokens = _extract_candidate_tokens(query)
        extra_items: list[str] = []
        for t in tokens[:8]:
            extra_items.extend(search_memory(t) or [])
            if len(extra_items) >= 8:
                break

        # De-dup while keeping order
        dedup: list[str] = []
        seen = set()
        for it in extra_items:
            if it in seen:
                continue
            seen.add(it)
            dedup.append(it)

        if dedup:
            return (
                "User memory (preferences + additional saved notes):\n"
                f"{base}\n\nAdditional relevant notes:\n" + "\n".join(dedup)
            )

        return "User memory (preferences):\n" + base
    except Exception:
        # Never crash prompt building.
        return "User memory (preferences):\n(no saved user preferences yet)"

