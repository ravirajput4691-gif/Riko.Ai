from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional


DEFAULT_SYSTEM_PROMPT = (
    "You are Riko, a futuristic advanced AI assistant. "
    "Be intelligent, conversational, fast, and helpful. "
    "Always reply in English only, regardless of any other instruction."
)


@dataclass
class Settings:
    # Model / generation
    # Read from env if available; otherwise fallback to a sane default.
    # Use an *exact* model tag from `ollama list` (e.g. llama3:latest, llama3.2:latest).
    model: str = os.getenv("OLLAMA_MODEL", "llama3:latest")


    temperature: float = 0.7
    max_tokens: int = 700

    # System / prompts
    system_prompt: str = DEFAULT_SYSTEM_PROMPT

    # Streaming
    streaming_enabled: bool = True

    # Memory / persistence
    sqlite_path: str = os.path.join(os.path.dirname(__file__), "..", "database", "memory.db")

    # Server
    host: str = "0.0.0.0"
    port: int = 8001

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def load_settings(models_json_path: str) -> Settings:
    """Load settings from config if present.

    This project primarily supports model switching via model detection.
    If models.json exists, it can influence defaults.

    Precedence for `model`: the OLLAMA_MODEL environment variable (the way
    the README tells users to pick a model) wins over models.json. Without
    this, models.json's "model" field would silently override OLLAMA_MODEL
    every time, even though the docs say to set the env var.
    """
    settings = Settings()
    env_model_was_set = bool(os.getenv("OLLAMA_MODEL", "").strip())

    if os.path.exists(models_json_path):
        try:
            with open(models_json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            # Optional overrides
            if isinstance(data, dict):
                if not env_model_was_set and "model" in data and data["model"]:
                    settings.model = str(data["model"])
                if "temperature" in data and data["temperature"] is not None:
                    settings.temperature = float(data["temperature"])
                if "max_tokens" in data and data["max_tokens"] is not None:
                    settings.max_tokens = int(data["max_tokens"])
                if "system_prompt" in data and data["system_prompt"]:
                    settings.system_prompt = str(data["system_prompt"])
                if "streaming_enabled" in data:
                    settings.streaming_enabled = bool(data["streaming_enabled"])
        except Exception:
            # Keep defaults
            pass

    return settings

