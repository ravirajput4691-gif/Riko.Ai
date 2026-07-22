"""Small helper module to share last-answer tracking across requests.

The app currently runs in-process; this keeps it explicit and avoids
circular imports.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class LastAnswerTracker:
    last_query: str = ""
    last_answer: str = ""

