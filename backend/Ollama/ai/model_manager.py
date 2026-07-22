from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional

import ollama


@dataclass
class ModelInfo:
    name: str


class ModelManager:
    """Detect and switch Ollama models safely across ollama-python versions."""

    SUPPORTED_MODEL_FAMILIES: List[str] = [
        "llama3",
        "llama3.1",
        "llama3.2",
        "deepseek-r1",
        "mistral",
        "gemma3",
        "codellama",
        "gemma",
        "qwen2",
    ]

    # Required task behavior: exact selection preference.
    # Ordered by speed preference (must use exact names from `ollama list`).
    SMART_PREFERENCE: List[str] = [
        "llama3.2:3b",
        "qwen2.5:3b",
        "gemma3:1b",
        "gemma:2b",
        "mistral:latest",
        "llama3:latest",
    ]


    def _get_value(self, obj: Any, key: str):
        if isinstance(obj, dict):
            return obj.get(key)
        return getattr(obj, key, None)

    _installed_cache: Optional[List[str]] = None
    _installed_cache_ts: float = 0.0
    _cache_ttl_seconds: float = 15.0

    def get_cached_installed_models(self) -> Optional[List[str]]:
        """Return cached installed model list if still fresh; otherwise None."""
        import time as _time

        now = _time.time()
        if self._installed_cache is not None and (now - self._installed_cache_ts) <= self._cache_ttl_seconds:
            return list(self._installed_cache)
        return None

    def detect_installed_models(self) -> List[str]:

        import time as _time

        now = _time.time()
        if (
            self._installed_cache is not None
            and (now - self._installed_cache_ts) <= self._cache_ttl_seconds
        ):
            return list(self._installed_cache)

        resp = ollama.list()
        models = self._get_value(resp, "models") or []
        names: List[str] = []
        for model in models:
            name = self._get_value(model, "name") or self._get_value(model, "model")
            if name:
                names.append(str(name))

        self._installed_cache = list(names)
        self._installed_cache_ts = now
        return names


    def get_best_available_model(self, preferred: str) -> str:
        installed = self.detect_installed_models()
        if not installed:
            return "__NO_OLLAMA_MODEL_FOUND__"

        # 1) Exact preferred match (must match ollama list exactly)
        if preferred in installed:
            return preferred

        # 2) Prefer required speed order
        for candidate in self.SMART_PREFERENCE:
            if candidate in installed:
                return candidate

        # 3) Any installed model
        return installed[0]


    def list_supported_models(self) -> List[str]:
        installed = self.detect_installed_models()
        result: List[str] = []
        for family in self.SUPPORTED_MODEL_FAMILIES:
            for name in installed:
                if name == family or name.startswith(family + ":"):
                    result.append(name)
        # de-dupe while preserving order
        seen = set()
        out: List[str] = []
        for n in result:
            if n not in seen:
                out.append(n)
                seen.add(n)
        return out

