"""backend.command_memory_parser

Parses Riko voice + typed commands into structured actions.

IMPORTANT design goal
- main.py (both voice via speech-to-text and typed input) must route through
  the *same* parser to avoid divergence.

Supported command families (case-insensitive, leading optional wake mention):
- "Riko, remember that my name is Ravi"
- "Riko, save this information: ..."
- "Riko, learn this: ..."
- "Riko, update my company name to Dataman Computers"
- "Riko, forget my old company name"
- "Riko, your last answer was wrong, correct answer is ..."

Returned structure:
    {"handled": bool, "action": str, "data": {...}}

The returned structure is interpreted by backend.ai.knowledge_writers.
"""

from __future__ import annotations

import re
from typing import Any, Dict


_WAKE_WORDS = {"riko", "riko,"}


def _strip_wake_word(query: str) -> str:
    q = (query or "").strip()
    # Allow optional leading "Riko," or "Riko ...".
    m = re.match(r"^(riko\s*,\s*|riko\s+)(.+)$", q, flags=re.IGNORECASE)
    if m:
        return (m.group(2) or "").strip()
    return q


def parse_memory_command(query: str) -> Dict[str, Any]:
    raw = (query or "").strip()
    if not raw:
        return {"handled": False, "action": None, "data": {}}

    # Always accept commands even if the wake word is missing.

    # This supports both typed and voice (where wake word may be present).
    q = _strip_wake_word(raw)
    qn = q.lower().strip()

    # Debug prints (temporary)
    print("[MEMORY_PARSER] received:", query)
    print("[MEMORY_PARSER] normalized:", q)



    # 1) remember that ...
    # Supports:
    # - "remember that my name is Ravi"
    # - "Riko, remember that my name is Ravi"
    if qn.startswith("remember that "):
        rest = q[len("remember that") :].strip()
        return {
            "handled": True,
            "action": "remember_or_save_short_fact",
            "data": {"payload": rest, "source": "remember"},
        }

    # 1b) direct wake + remember phrase: "riko remember that ..." (without comma)
    if qn.startswith("riko remember that "):
        rest = q[len("riko ") :].strip()
        # rest now starts with "remember that ..."
        return {
            "handled": True,
            "action": "remember_or_save_short_fact",
            "data": {"payload": rest[len("remember that") :].strip(), "source": "remember"},
        }




    # 2) save this information: ...
    m = re.match(r"^save\s+this\s+information\s*:\s*(.+)$", q, flags=re.IGNORECASE)
    if m:
        return {
            "handled": True,
            "action": "save_knowledge",
            "data": {"payload": (m.group(1) or "").strip(), "source": "save_information"},
        }

    # 2b) handle: "Riko, remember this basic profile about me: ..."
    m = re.match(
        r"^remember\s+this\s+basic\s+profile\s+about\s+me\s*:\s*(.+)$",
        q,
        flags=re.IGNORECASE,
    )
    if m:
        return {
            "handled": True,
            "action": "save_knowledge",
            "data": {"payload": (m.group(1) or "").strip(), "source": "basic_profile"},
        }

    m = re.match(
        r"^remember\s+this\s+basic\s+profile\s+about\s+me\s+(.+)$",
        q,
        flags=re.IGNORECASE,
    )
    if m:
        return {
            "handled": True,
            "action": "save_knowledge",
            "data": {"payload": (m.group(1) or "").strip(), "source": "basic_profile"},
        }


    # 3) save this: ...
    m = re.match(r"^save\s+this\s*:\s*(.+)$", q, flags=re.IGNORECASE)
    if m:
        return {
            "handled": True,
            "action": "save_knowledge",
            "data": {"payload": (m.group(1) or "").strip(), "source": "save"},
        }

    # 4) learn this: ...
    m = re.match(r"^learn\s+this\s*:\s*(.+)$", q, flags=re.IGNORECASE)
    if m:
        return {
            "handled": True,
            "action": "save_knowledge",
            "data": {"payload": (m.group(1) or "").strip(), "source": "learn"},
        }

    # 5) update my <field> to <value>
    # Example: update my company name to Dataman Computers
    m = re.match(r"^update\s+my\s+(.+?)\s+to\s+(.+)$", q, flags=re.IGNORECASE)
    if m:
        field = (m.group(1) or "").strip()
        value = (m.group(2) or "").strip()
        return {
            "handled": True,
            "action": "update_memory_field",
            "data": {"field": field, "value": value},
        }

    # 6) forget ...
    # Examples:
    #  - forget my old company name
    #  - forget company name
    m = re.match(r"^forget\s+(my\s+)?(.+)$", q, flags=re.IGNORECASE)
    if m:
        what = (m.group(2) or "").strip()
        return {
            "handled": True,
            "action": "forget_memory_field_or_note",
            "data": {"what": what},
        }

    # 7) correct answer...
    # Example:
    #  - your last answer was wrong, correct answer is ...
    if qn.startswith("your last answer was wrong"):
        # split on "correct answer is"
        # Support "... correct answer is ..." or "... correct answer: ..."
        m = re.match(
            r"^your\s+last\s+answer\s+was\s+wrong\s*,?\s*correct\s+answer\s+is\s+(.+)$",
            q,
            flags=re.IGNORECASE,
        )
        if m:
            corrected = (m.group(1) or "").strip()
            return {"handled": True, "action": "correct_last_answer", "data": {"corrected_answer": corrected}}

        m = re.match(
            r"^your\s+last\s+answer\s+was\s+wrong\s*,?\s*correct\s+answer\s*:\s*(.+)$",
            q,
            flags=re.IGNORECASE,
        )
        if m:
            corrected = (m.group(1) or "").strip()
            return {"handled": True, "action": "correct_last_answer", "data": {"corrected_answer": corrected}}

    return {"handled": False, "action": None, "data": {}}

