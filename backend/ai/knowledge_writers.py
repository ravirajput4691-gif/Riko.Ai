"""backend.ai.knowledge_writers

Implements the *write* side of Riko training/memory.

How Riko learns from voice and typing
- main.py routes both voice->text and typed text into process_text_command(query)
- process_text_command runs parse_memory_command(query)
- if parser returns handled=True, we call these functions:
    - write short facts into SQLite memory
    - write longer learning into data/riko_knowledge/*.txt
    - log corrections into data/feedback.jsonl

Must never crash the app.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

from backend.database.memory_service import save_memory, get_memory, search_memory


_KB_DIR_REL = os.path.join("data", "riko_knowledge")
_FEEDBACK_JSONL_REL = os.path.join("data", "feedback.jsonl")


def _project_root() -> str:
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _kb_dir() -> str:
    return os.path.join(_project_root(), _KB_DIR_REL)


def _ensure_dirs() -> None:
    try:
        os.makedirs(_kb_dir(), exist_ok=True)
    except Exception:
        pass


def _safe_filename_from_field(field: str) -> str:
    s = (field or "").strip().lower().replace("/", "_")
    s = "".join(ch if ch.isalnum() or ch in {"_", "-", "."} else "_" for ch in s)
    s = s.strip("_")
    return s or "general"


def _write_kb_text(payload: str, field_hint: Optional[str] = None) -> str:
    """Append payload to a text file in the local knowledge base."""
    _ensure_dirs()
    try:
        hint = _safe_filename_from_field(field_hint or "general")
        fp = os.path.join(_kb_dir(), f"{hint}.txt")
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        block = f"\n\n---\n[{ts}]\n{payload.strip()}\n"
        with open(fp, "a", encoding="utf-8") as f:
            f.write(block)
        return "Learned and saved to local knowledge base."
    except Exception:
        return "Could not save to knowledge base right now."


def _parse_short_fact_payload(payload: str) -> Dict[str, str]:
    """Interpret remember/save payloads as either:
    - "my <key> is <value>"
    - "<key> is <value>"
    """
    p = (payload or "").strip()
    if not p:
        return {"key": "", "value": ""}

    pl = p.lower()

    # my <x> is <y>
    if pl.startswith("my ") and " is " in pl:
        # use original string indices by splitting on first " is " case-insensitively
        key_part = p[3:]
        k, v = key_part.split(" is ", 1)
        return {"key": k.strip(), "value": v.strip()}

    # <x> is <y>
    if " is " in pl:
        k, v = p.split(" is ", 1)
        return {"key": k.strip(), "value": v.strip()}

    # fallback: treat as repeated_instructions note
    return {"key": "repeated_instructions", "value": p}


def update_memory_field(field: str, value: str) -> str:
    """Overwrite a memory field in SQLite.

    This stores as key=user:<normalized field>.
    """
    from backend.ai.memory_manager import update_user_memory

    norm_field = (field or "").strip().lower()
    if not norm_field:
        return "Please provide a field to update."

    # Map some friendly aliases to expected memory fields.
    aliases = {
        "name": "name",
        "your name": "name",
        "preferred language": "language",
        "language": "language",
        "wake word": "wake_word",
        "wakeword": "wake_word",
        "company name": "company_name",
        "project details": "project_details",
        "repeated instructions": "repeated_instructions",
    }

    # Choose best alias by contains
    chosen = None
    for k_alias, v_alias in aliases.items():
        if k_alias in norm_field:
            chosen = v_alias
            break

    chosen_field = chosen or norm_field.replace(" ", "_")
    return update_user_memory(chosen_field, value)


def forget_memory_field_or_note(what: str) -> str:
    """Best-effort forget.

    memory_service.py currently only supports save/get/search, so for forget we:
    - if the memory key exists via search_memory(), we overwrite by saving empty? (not ideal)

    To stay compatible and avoid breaking DB schema, we implement forget as:
    - if we can find a concrete matching key, we save_memory(key, "") and rely on
      prompt injection to ignore empty values.
    """
    from backend.ai.memory_manager import get_user_memory

    w = (what or "").strip().lower()
    if not w:
        return "Please specify what to forget."

    # Try to locate existing memories that match w.
    hits = search_memory(w) or []
    if hits:
        # hits are like "key: value"; extract key.
        cleared = 0
        for item in hits:
            key = item.split(":", 1)[0].strip()
            if key:
                save_memory(key, "")
                cleared += 1
        return f"Forgot {cleared} item(s) matching: {what}" if cleared else "Could not forget right now."

    # If nothing matches, treat it as "clear company_name" etc by overwriting.
    # Map common aliases used in your examples.
    key = None
    if "company" in w:
        key = "user:company_name"
    elif "name" in w:
        key = "user:name"

    if key:
        save_memory(key, "")
        return "Forgot saved value (best-effort)."

    # last resort
    user_mem = get_user_memory()
    _ = user_mem  # keep import for possible future
    return "I could not find matching saved memory to forget."


def remember_or_save_short_fact(payload: str) -> str:
    parsed = _parse_short_fact_payload(payload)
    key = parsed.get("key")
    value = parsed.get("value")

    if not key:
        return "Please say: remember that my <field> is <value>."
    if not value:
        return "Please provide a value to remember."

    # Store under user:<field>
    field_norm = (key or "").strip().lower().replace(" ", "_")
    mem_key = f"user:{field_norm}"
    msg = save_memory(mem_key, value)
    return msg


def save_knowledge(payload: str) -> str:
    # Heuristic routing:
    # - Short facts ("my <key> is <value>" or "<key> is <value>") -> SQLite memory
    # - Long paragraphs/profile -> data/riko_knowledge/*.txt
    if not (payload or "").strip():
        return "Please provide knowledge text to save."

    text = payload.strip()

    # Short fact detection
    parsed = _parse_short_fact_payload(text)
    key = (parsed.get("key") or "").strip().lower()
    value = (parsed.get("value") or "").strip()

    # If it looks like a key/value fact and it's reasonably short, store in SQLite.
    if value and key and (len(text) <= 160):
        return remember_or_save_short_fact(text)

    # Otherwise treat as long knowledge/profile.
    hint = "general"
    lower = text.lower()
    if lower.startswith("company"):
        hint = "company"
    elif lower.startswith("project"):
        hint = "project"
    elif "profile" in lower:
        hint = "profile"

    return _write_kb_text(text, field_hint=hint)



def _feedback_jsonl_path() -> str:
    return os.path.join(_project_root(), _FEEDBACK_JSONL_REL)


def log_correction(query: str, old_answer: str, corrected_answer: str, meta: Optional[Dict[str, Any]] = None) -> str:
    """Append correction event to data/feedback.jsonl"""
    fp = _feedback_jsonl_path()
    try:
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        record = {
            "ts": time.time(),
            "query": query or "",
            "answer": old_answer or "",
            "corrected_answer": corrected_answer or "",
            "useful_response": False,
            "meta": meta or None,
        }
        with open(fp, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return "Correction saved for future training."
    except Exception:
        return "Could not save correction right now."


# Note: last-answer tracking lives in backend/ai/last_answer_tracker.py
# to avoid tight coupling.


