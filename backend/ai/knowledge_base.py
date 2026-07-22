"""backend.ai.knowledge_base

Local knowledge base (RAG-lite) for Riko.

Folder:
- data/riko_knowledge

This module searches text files within that folder and returns a context
string to be injected into the LLM system prompt.

Notes:
- This is intentionally simple and must never crash the UI.
- No embeddings; we do token overlap / substring scoring.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Iterable, List, Tuple


_KB_RELATIVE_DIR = os.path.join("data", "riko_knowledge")

# Only parse likely text formats to avoid binary reads.
_ALLOWED_EXTENSIONS = {".txt", ".md", ".json", ".csv", ".log"}


@dataclass(frozen=True)
class KBMatch:
    filename: str
    snippet: str
    score: float


def _kb_dir() -> str:
    # Project root is two levels up: backend/ai -> backend -> repo root
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    return os.path.join(project_root, _KB_RELATIVE_DIR)


def _iter_text_files() -> Iterable[str]:
    kb_root = _kb_dir()
    if not os.path.isdir(kb_root):
        return []

    out: list[str] = []
    for root, _dirs, files in os.walk(kb_root):
        for fn in files:
            ext = os.path.splitext(fn)[1].lower()
            if ext in _ALLOWED_EXTENSIONS:
                out.append(os.path.join(root, fn))
    return out


def _tokenize(q: str) -> list[str]:
    q = (q or "").lower()
    return re.findall(r"[a-z0-9_]{2,}", q)


def _score_text(tokens: List[str], text: str) -> float:
    if not tokens or not text:
        return 0.0

    low = text.lower()
    hits = 0
    for t in tokens:
        if t in low:
            hits += 1
    return hits / max(1, len(tokens))


def _make_snippet(text: str, tokens: List[str], max_chars: int = 600) -> str:
    """Extract a best-effort snippet around the first token hit."""

    if not text:
        return ""

    low = text.lower()
    idx = -1
    for t in tokens:
        i = low.find(t)
        if i >= 0:
            idx = i
            break

    if idx < 0:
        # fallback: beginning
        return (text or "").strip()[:max_chars]

    start = max(0, idx - 250)
    end = min(len(text), start + max_chars)
    snippet = (text[start:end] or "").strip()
    return snippet


def search_knowledge(query: str, max_context_chars: int = 2500) -> str:
    """Search local knowledge files and return injected context text."""

    q = (query or "").strip()
    if not q:
        return ""

    try:
        tokens = _tokenize(q)[:24]
        if not tokens:
            return ""

        matches: list[KBMatch] = []

        for fp in _iter_text_files():
            try:
                with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
            except Exception:
                continue

            score = _score_text(tokens, content)
            if score <= 0:
                continue

            snippet = _make_snippet(content, tokens)
            matches.append(KBMatch(filename=os.path.basename(fp), snippet=snippet, score=score))

        if not matches:
            return ""

        matches.sort(key=lambda m: m.score, reverse=True)
        top = matches[:4]

        chunks: list[str] = []
        used_chars = 0
        for m in top:
            chunk = f"[KB: {m.filename} | score={m.score:.2f}]\n{m.snippet}"
            if used_chars + len(chunk) > max_context_chars:
                break
            chunks.append(chunk)
            used_chars += len(chunk)

        if not chunks:
            return ""

        return "Relevant knowledge base context:\n" + "\n\n".join(chunks)
    except Exception:
        # Never crash prompt building.
        return ""

