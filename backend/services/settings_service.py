from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
from typing import Any, Dict, Optional


_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_DEFAULTS_PATH = os.path.join(_PROJECT_ROOT, "backend", "database", "settings.json")

_SETTINGS_LOCK = threading.RLock()


DEFAULT_SETTINGS: Dict[str, Any] = {
    "general": {
        "start_with_windows": False,
        "start_minimized": False,
        "auto_start_voice": True,
        "auto_load_last_chat": True,
        "default_mode": "both",
        "welcome_message": True,
    },
    "ai": {
        "provider": "groq",
        "model": "",
        "api_keys": {
            "groq": "",
            "gemini": "",
            "openai": "",
            "openrouter": "",
        },
        "response_mode": "balanced",
        "temperature": 0.7,
        "max_tokens": 1024,
        "local_fallback": True,
    },
    "language": {
        "response_language": "English",
        "always_english": True,
        "understand_hinglish_reply_english": True,
        "voice_language": "en-IN",
        "translation_mode": False,
    },
    "voice": {
        "enabled": True,
        "tts_provider": "system",
        "speed": 1.0,
        "pitch": 1.0,
        "volume": 1.0,
        "voice_gender": "default",
        "wake_word_enabled": True,
        "wake_word": "Riko",
        "mic_sensitivity": 0.5,
        "listening_timeout": 10,
    },
    "chat": {
        "save_history": True,
        "continue_last_chat": True,
        "context_messages": 12,
        "new_chat_behavior": "continue_last",
        "memory_enabled": True,
        "incognito_mode": False,
    },
    "weather": {
        "auto_location": True,
        "default_city": "Kanpur",
        "unit": "Celsius",
        "provider": "open-meteo",
        "ask_before_location": False,
        "show_location_used": True,
    },
    "automation": {
        "allow_open_apps": True,
        "allow_open_websites": True,
        "allow_youtube": True,
        "allow_whatsapp": True,
        "allow_file_operations": False,
        "allow_system_commands": False,
        "confirm_risky_actions": True,
        "block_while_speaking": False,
    },
    "appearance": {
        "theme": "dark",
        "accent_color": "#7c3aed",
        "font_size": "medium",
        "response_box_size": "normal",
        "siriwave_style": "default",
        "animations": True,
        "compact_mode": False,
        "show_response_card": True,
        "show_riko_hood": True,
    },
    "riko_hood": {
        "show_cpu": True,
        "show_ram": True,
        "show_disk": True,
        "show_battery": True,
        "show_network": True,
        "show_provider": True,
        "show_current_chat": True,
        "show_activity_feed": True,
        "auto_open": False,
        "refresh_interval": 3,
    },
    "performance": {
        "fast_response_mode": False,
        "disable_animations_low_end": False,
        "limit_chat_context": True,
        "auto_clean_temp": False,
        "online_ai_only": False,
        "local_ai_only": False,
        "ai_timeout": 60,
        "retry_failed_request": True,
    },
    "privacy": {
        "app_lock_enabled": False,
        "app_lock_hash": "",
        "hide_api_keys": True,
        "incognito_mode": False,
    },
    "developer": {
        "debug_mode": False,
        "show_logs": False,
    },
}


def _deep_merge_dict(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge_dict(out[k], v)
        else:
            out[k] = v
    return out


def _sanitize_settings(candidate: Any) -> Dict[str, Any]:
    if not isinstance(candidate, dict):
        return copy.deepcopy(DEFAULT_SETTINGS)
    merged = _deep_merge_dict(copy.deepcopy(DEFAULT_SETTINGS), candidate)
    return merged


def get_settings_path() -> str:
    return os.getenv("RIKO_SETTINGS_PATH", _DEFAULTS_PATH)


def _read_settings_file(path: str) -> Optional[Dict[str, Any]]:
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return raw if isinstance(raw, dict) else None
    except Exception:
        return None


def ensure_settings_file_exists() -> Dict[str, Any]:
    """Load settings; if missing/corrupt, create with defaults."""
    path = get_settings_path()
    with _SETTINGS_LOCK:
        existing = _read_settings_file(path)
        if existing is None:
            settings = copy.deepcopy(DEFAULT_SETTINGS)
            _write_settings(settings, path)
            return settings
        return _sanitize_settings(existing)


def _write_settings(settings: Dict[str, Any], path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # Atomic write
    fd, tmp = tempfile.mkstemp(prefix="settings_", suffix=".json", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass


def get_settings() -> Dict[str, Any]:
    return ensure_settings_file_exists()


def update_setting(section: str, key: str, value: Any) -> Dict[str, Any]:
    section = (section or "").strip()
    key = (key or "").strip()
    with _SETTINGS_LOCK:
        settings = ensure_settings_file_exists()
        if section not in settings:
            return settings
        if not isinstance(settings[section], dict):
            return settings
        settings[section][key] = value
        _write_settings(settings, get_settings_path())
        return settings


def update_settings(settingsObject: Dict[str, Any]) -> Dict[str, Any]:
    with _SETTINGS_LOCK:
        settings = ensure_settings_file_exists()
        if not isinstance(settingsObject, dict):
            return settings
        settings = _deep_merge_dict(settings, settingsObject)
        _write_settings(settings, get_settings_path())
        return settings


def reset_settings() -> Dict[str, Any]:
    with _SETTINGS_LOCK:
        settings = copy.deepcopy(DEFAULT_SETTINGS)
        _write_settings(settings, get_settings_path())
        return settings


def test_ai_provider() -> Dict[str, Any]:
    """Best-effort test stub. Full provider connectivity checks are handled elsewhere."""
    # Keep safe: no provider API keys printed.
    try:
        from backend.ai.provider_manager import ask_ai

        # This is a tiny prompt; provider_manager already handles timeouts/fallback.
        txt = ask_ai("Say: settings test ok", conversation_id=None, history_for_ai=None)
        return {"ok": True, "result": (txt or "").strip()[:120]}
    except Exception as e:
        return {"ok": False, "error": repr(e)}


def test_microphone() -> Dict[str, Any]:
    # Voice/mic testing requires backend speech_to_text module; keep safe.
    try:
        from backend.Ollama.voice.speech_to_text import listen_once

        q = listen_once()
        return {"ok": True, "heard": (q or "").strip()[:200]}
    except Exception as e:
        return {"ok": False, "error": repr(e)}


def test_tts() -> Dict[str, Any]:
    try:
        from backend.Ollama.voice.text_to_speech import speak_text

        speak_text("Riko test TTS.")
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": repr(e)}


def test_weather() -> Dict[str, Any]:
    try:
        from backend.automation.weather import get_weather

        # Use default city if auto-location is disabled.
        s = get_settings()
        w = s.get("weather") or {}
        if w.get("auto_location"):
            txt = get_weather("")
        else:
            txt = get_weather(w.get("default_city") or "")
        return {"ok": True, "result": txt}
    except Exception as e:
        return {"ok": False, "error": repr(e)}

