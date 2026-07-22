"""
settings_bridge.py — powers the in-app Settings screen.

Why this exists
================
Riko is configured via a `.env` file (API keys, voice choice, provider
mode). That's fine for a developer, but a stranger who just installed
"Riko.exe" has no reason to know what a `.env` file is, let alone how to
edit one safely. This module lets the frontend Settings modal read the
current configuration and write changes back, so setup is just filling
in a form.

Values live in `backend.app_paths.get_data_dir() / ".env"` — the project
root when running from source, or `%APPDATA%\\Riko\\.env` once installed.
Unknown keys already in the file (anything Riko doesn't ask about here)
are preserved untouched on save.
"""
from __future__ import annotations

import os
from typing import Dict

import eel
from dotenv import dotenv_values

from backend.app_paths import get_data_dir

_ENV_PATH = str(get_data_dir() / ".env")

# Keys this screen manages, in the order they should be written.
_MANAGED_KEYS = [
    "AI_PROVIDER",
    "GROQ_API_KEY",
    "GROQ_MODEL",
    "GEMINI_API_KEY",
    "OPENAI_API_KEY",
    "OPENROUTER_API_KEY",
    "RIKO_ENGLISH_VOICE",
    "OLLAMA_FALLBACK",
    "OLLAMA_MODEL",
]

_DEFAULTS = {
    "AI_PROVIDER": "auto",
    "GROQ_MODEL": "llama-3.1-8b-instant",
    "RIKO_ENGLISH_VOICE": "en-IN-NeerjaNeural",
    "OLLAMA_FALLBACK": "false",
    "OLLAMA_MODEL": "llama3.2:3b",
}


def _read_env() -> Dict[str, str]:
    if not os.path.exists(_ENV_PATH):
        return {}
    return dict(dotenv_values(_ENV_PATH))


def _has_any_key(values: Dict[str, str]) -> bool:
    return any(
        (values.get(k) or "").strip()
        for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY")
    )


@eel.expose
def is_first_run() -> bool:
    """True when Riko has no usable AI provider configured yet."""
    return not _has_any_key(_read_env())


@eel.expose
def get_settings() -> dict:
    """Return current settings for the Settings form, defaults filled in."""
    current = _read_env()
    out = {}
    for key in _MANAGED_KEYS:
        out[key] = current.get(key, _DEFAULTS.get(key, ""))
    out["_first_run"] = not _has_any_key(current)
    out["_env_path"] = _ENV_PATH
    return out


@eel.expose
def save_settings(payload: dict) -> dict:
    """Write submitted settings to .env, preserving any keys not managed here."""
    try:
        current = _read_env()
        for key in _MANAGED_KEYS:
            if key in payload:
                value = (payload.get(key) or "").strip()
                if value:
                    current[key] = value
                else:
                    current.pop(key, None)

        os.makedirs(os.path.dirname(_ENV_PATH), exist_ok=True)
        with open(_ENV_PATH, "w", encoding="utf-8") as f:
            f.write("# Written by Riko's in-app Settings screen.\n")
            for key, value in current.items():
                # Quote values that contain spaces so they round-trip cleanly.
                v = str(value)
                if " " in v and not (v.startswith('"') and v.endswith('"')):
                    v = f'"{v}"'
                f.write(f"{key}={v}\n")

        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}
