from __future__ import annotations

"""UI bridge helpers.

The current project uses Eel for frontend communications.
This module provides a clean place to translate between Eel events and Ollama backend APIs.

No frontend files should be created here.
"""

from typing import Any, Dict


def to_frontend_payload(delta: str) -> Dict[str, Any]:
    return {"type": "delta", "text": delta}

