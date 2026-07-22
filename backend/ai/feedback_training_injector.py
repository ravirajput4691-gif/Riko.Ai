"""backend.ai.feedback_training_injector

Loads and ranks correction/feedback events from data/feedback.jsonl and returns
context text to inject into the prompt.

This module must never crash the app; it should return "" on any error.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple


def _project_root() -> str:
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _feedback_path() -> str:
    return os.path.join(_project_root(), "data", "feedback.jsonl")


def _tokenize(q: str) -> List[str]:
    q = (q or "").lower()
    return re.findall(r"[a-z0-9_]{2,}", q)[:24]


@dataclass(frozen=True)
class FeedbackMatch:
    score: float
    record: Dict[str, Any]


def load_relevant_feedback(query: str, max_context_chars: int = 2500) -> str:
    q = (query or "").strip()
    if not q:
        return ""

    try:
        fp = _feedback_path()
        if not os.path.isfile(fp):
            return ""

        tokens = _tokenize(q)
        if not tokens:
            return ""

        matches: List[FeedbackMatch] = []
        with open(fp, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue

                q_text = (rec.get("query") or "")
                answer_text = (rec.get("answer") or "")
                corrected = (rec.get("corrected_answer") or "")

                hay = f"{q_text}\n{answer_text}\n{corrected}".lower()
                hits = sum(1 for t in tokens if t and t in hay)
                score = hits / max(1, len(tokens))
                if score <= 0:
                    continue

                matches.append(FeedbackMatch(score=score, record=rec))

        if not matches:
            return ""

        matches.sort(key=lambda m: m.score, reverse=True)
        top = matches[:4]

        chunks: List[str] = []
        used = 0
        for m in top:
            rec = m.record
            chunk = (
                "[FEEDBACK CORRECTION]\n"
                f"Query: {rec.get('query') or ''}\n"
                f"Old answer: {rec.get('answer') or ''}\n"
                f"Corrected answer: {rec.get('corrected_answer') or ''}"
            )
            if used + len(chunk) > max_context_chars:
                break
            chunks.append(chunk)
            used += len(chunk)

        if not chunks:
            return ""

        return "Relevant feedback/corrections:\n" + "\n\n".join(chunks)

    except Exception:
        return ""

