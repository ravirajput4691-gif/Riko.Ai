from __future__ import annotations

from typing import Dict, List, Optional


def build_messages(system_prompt: str, history: List[Dict[str, str]], new_user_text: str) -> List[Dict[str, str]]:
    """Build chat prompt messages for ollama.chat."""
    messages: List[Dict[str, str]] = []

    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})

    # history should already include user/assistant roles
    messages.extend(history)

    # Add the new user request at end
    messages.append({"role": "user", "content": new_user_text})

    return messages

