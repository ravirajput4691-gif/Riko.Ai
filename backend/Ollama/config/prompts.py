from __future__ import annotations

from .settings import DEFAULT_SYSTEM_PROMPT


def get_system_prompt(system_prompt: str | None = None) -> str:
    return system_prompt or DEFAULT_SYSTEM_PROMPT

