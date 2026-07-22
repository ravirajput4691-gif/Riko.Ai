"""backend.ai.feedback_logger

Feedback logging for Riko.

Goal:
- After each assistant answer, allow the user/UI to provide corrected answers
  or mark responses useful.
- Append records to a jsonl file for later analysis.

This does NOT fine-tune the online model.

File:
- data/feedback.jsonl

Each line contains:
{
  "ts": <unix seconds>,
  "query": ...,
  "answer": ...,
  "corrected_answer": ... | null,
  "useful_response": <bool>,
  "meta": {...} | null
}

The logger must never crash the UI.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, Optional


def _feedback_path() -> str:
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    return os.path.join(project_root, "data", "feedback.jsonl")


def log_feedback(
    query: str,
    answer: str,
    corrected_answer: str | None = None,
    useful_response: bool = False,
    meta: Optional[Dict[str, Any]] = None,
) -> str:
    """Append a feedback event to data/feedback.jsonl."""

    record = {
        "ts": time.time(),
        "query": query or "",
        "answer": answer or "",
        "corrected_answer": corrected_answer if corrected_answer is not None else None,
        "useful_response": bool(useful_response),
        "meta": meta if meta is not None else None,
    }

    fp = _feedback_path()
    try:
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        with open(fp, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return "Feedback saved."
    except Exception:
        return "Could not save feedback right now."

