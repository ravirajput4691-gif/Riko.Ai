from __future__ import annotations

"""AI Provider Manager.

Goal:
- Provide a single `ask_ai(prompt, conversation_id)` function.
- Prefer fast online providers (Groq -> Gemini -> OpenAI/OpenRouter) with timeouts.
- Fall back to local Ollama (existing FastAPI endpoint) when offline or APIs fail.

API keys:
- Put keys in a `.env` file at the project root (same level as main.py / requirements.txt).

Switching provider:
- AI_PROVIDER=auto (default): Groq, then Gemini, then OpenAI/OpenRouter, then Ollama.
- AI_PROVIDER=fast: Groq only, then Ollama.
- AI_PROVIDER=budget: Gemini Flash only, then Ollama.
- AI_PROVIDER=offline: Ollama only.

Notes:
- This module must never crash the app.
- Frontend must only receive clean final text via existing eel.DisplayMessage().
- We keep provider health checks lightweight via a short TTL cache.

Language behavior (required):
- If the USER prompt is English => reply in English.
- If the USER prompt is Hindi/Hinglish/Devanagari => reply in natural Hindi using Devanagari.
  Do not reply in Romanized Hindi unless the user explicitly asks.
"""

import os
import time
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

import requests
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

# ---- .env loading (project root) ----
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_DOTENV_PATH = os.path.join(_PROJECT_ROOT, ".env")
load_dotenv(dotenv_path=_DOTENV_PATH, override=False)


def _env_value(name: str) -> str | None:
    value = (os.getenv(name, "") or "").strip().strip('"').strip("'")
    if not value:
        return None
    low = value.lower()
    placeholder_markers = (
        "your_",
        "paste_",
        "replace_",
        "example",
        "dummy",
        "api_key_here",
        "key_here",
        "xxxx",
    )
    if any(marker in low for marker in placeholder_markers):
        return None
    return value


# ---- Local Ollama fallback endpoint (keep existing) ----
OLLAMA_CHAT_URL = "http://127.0.0.1:8001/chat"


# ---- env configuration ----
GROQ_API_KEY = _env_value("GROQ_API_KEY")
GROQ_MODEL = _env_value("GROQ_MODEL")

GEMINI_API_KEY = _env_value("GEMINI_API_KEY")
OPENAI_API_KEY = _env_value("OPENAI_API_KEY")
OPENROUTER_API_KEY = _env_value("OPENROUTER_API_KEY")

AI_PROVIDER_MODE = (os.getenv("AI_PROVIDER", "auto").strip() or "auto").lower()

OLLAMA_FALLBACK = os.getenv("OLLAMA_FALLBACK", "false").strip().lower() == "true"
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "").strip() or None


# ---- timeout ----
REQUEST_TIMEOUT_SECONDS = float(os.getenv("AI_PROVIDER_TIMEOUT_SECONDS", "12"))


# ---- short cache to avoid repeated health checks ----
_PROVIDER_UP_TTL_SECONDS = 45.0
_provider_up_cache: Dict[str, tuple[float, bool]] = {}


def _get_cached_up(key: str) -> Optional[bool]:
    v = _provider_up_cache.get(key)
    if not v:
        return None
    ts, ok = v
    if (time.time() - ts) <= _PROVIDER_UP_TTL_SECONDS:
        return ok
    return None


def _set_cached_up(key: str, ok: bool) -> None:
    _provider_up_cache[key] = (time.time(), ok)


def _have_key(provider: str) -> bool:
    if provider == "groq":
        return bool(GROQ_API_KEY)
    if provider == "gemini":
        return bool(GEMINI_API_KEY)
    if provider == "openai_openrouter":
        return bool(OPENAI_API_KEY or OPENROUTER_API_KEY)
    return False


def _provider_sequence() -> List[str]:
    if AI_PROVIDER_MODE in {"ollama", "offline"}:
        return ["ollama"]
    if AI_PROVIDER_MODE in {"groq", "fast"}:
        return ["groq"] + (["ollama"] if OLLAMA_FALLBACK else [])
    if AI_PROVIDER_MODE == "budget":
        return ["gemini"] + (["ollama"] if OLLAMA_FALLBACK else [])

    seq: List[str] = ["groq", "gemini", "openai_openrouter"]
    if OLLAMA_FALLBACK:
        seq.append("ollama")
    return seq


@dataclass
class ProviderResult:
    ok: bool
    text: str | None = None
    error: str | None = None


def _strip_text(s: str) -> str:
    return (s or "").strip()


def _run_with_timeout(func: Callable[[], ProviderResult], timeout_seconds: float) -> ProviderResult:
    ex = ThreadPoolExecutor(max_workers=1)
    future = ex.submit(func)
    try:
        return future.result(timeout=timeout_seconds)
    except FuturesTimeoutError:
        future.cancel()
        return ProviderResult(ok=False, error="AI provider request timed out")
    except Exception:
        return ProviderResult(ok=False, error="AI provider request failed")
    finally:
        ex.shutdown(wait=False, cancel_futures=True)


def _language_system_prompt() -> str:
    return (
        "You are Riko, a helpful desktop assistant. Reply naturally, briefly, and clearly.\n\n"
        "Language output rule:\n"
        "- If the USER prompt is English -> respond in English.\n"
        "- If the USER prompt is Hindi/Hinglish/Devanagari -> respond in natural Hindi in Devanagari script.\n"
        "Do not respond in Romanized Hindi unless the user explicitly asks for Romanized text."
    )


def _ask_groq(prompt: str, conversation_id: str | None) -> ProviderResult:
    try:
        if not GROQ_API_KEY:
            return ProviderResult(ok=False, error="Missing GROQ_API_KEY in .env")

        from groq import Groq

        client = Groq(api_key=GROQ_API_KEY)
        model = GROQ_MODEL or "llama-3.1-8b-instant"

        def _call() -> ProviderResult:
            completion = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": _language_system_prompt()},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.6,
            )
            text = completion.choices[0].message.content or ""
            return ProviderResult(ok=True, text=_strip_text(text))

        return _run_with_timeout(_call, REQUEST_TIMEOUT_SECONDS)
    except Exception as e:
        return ProviderResult(ok=False, error=f"{repr(e)}")


def _ask_gemini(prompt: str, conversation_id: str | None) -> ProviderResult:
    try:
        if not GEMINI_API_KEY:
            return ProviderResult(ok=False, error="Missing GEMINI_API_KEY in .env")

        import google.generativeai as genai

        genai.configure(api_key=GEMINI_API_KEY)

        model_name = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
        model = genai.GenerativeModel(model_name)

        def _call() -> ProviderResult:
            # Gemini API takes a single text prompt; embed the language rule.
            full_prompt = _language_system_prompt() + "\n\n" + prompt
            resp = model.generate_content(full_prompt, generation_config={"temperature": 0.6})
            text = getattr(resp, "text", None) or ""
            return ProviderResult(ok=True, text=_strip_text(text))

        return _run_with_timeout(_call, REQUEST_TIMEOUT_SECONDS)
    except Exception:
        return ProviderResult(ok=False, error="AI provider request failed")


def _ask_openai_or_openrouter(prompt: str, conversation_id: str | None) -> ProviderResult:
    try:
        api_key = OPENAI_API_KEY or OPENROUTER_API_KEY
        if not api_key:
            return ProviderResult(ok=False, error="Missing OPENAI_API_KEY or OPENROUTER_API_KEY in .env")

        from openai import OpenAI

        is_openrouter = bool(OPENROUTER_API_KEY) and not bool(OPENAI_API_KEY)

        base_url = None
        model = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")
        if is_openrouter:
            base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
            model = os.getenv("OPENROUTER_MODEL", "openai/gpt-3.5-turbo")

        client_kwargs = {"api_key": api_key}
        if base_url:
            client_kwargs["base_url"] = base_url

        client = OpenAI(**client_kwargs)

        def _call() -> ProviderResult:
            completion = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": _language_system_prompt()},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.6,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            text = completion.choices[0].message.content or ""
            return ProviderResult(ok=True, text=_strip_text(text))

        return _run_with_timeout(_call, REQUEST_TIMEOUT_SECONDS)

    except Exception:
        return ProviderResult(ok=False, error="AI provider request failed")


def _ask_ollama(prompt: str, conversation_id: str | None) -> ProviderResult:
    try:
        payload = {
            "conversation_id": conversation_id,
            "message": prompt,
            "model": OLLAMA_MODEL or None,
            "streaming": False,
        }

        resp = requests.post(OLLAMA_CHAT_URL, json=payload, timeout=REQUEST_TIMEOUT_SECONDS)
        resp.raise_for_status()
        data = resp.json()

        if isinstance(data, dict) and data.get("ok") is False:
            return ProviderResult(ok=False, error=str(data.get("error") or data.get("message") or "Ollama error"))

        if isinstance(data, dict) and data.get("ok") is True:
            return ProviderResult(ok=True, text=_strip_text(data.get("message") or ""))

        return ProviderResult(ok=False, error=str(data))

    except Exception as e:
        return ProviderResult(ok=False, error=repr(e))


_PROVIDER_HANDLERS: Dict[str, Callable[[str, str | None], ProviderResult]] = {
    "groq": _ask_groq,
    "gemini": _ask_gemini,
    "openai_openrouter": _ask_openai_or_openrouter,
    "ollama": _ask_ollama,
}


def _build_final_prompt(query: str, conversation_id: str | None = None) -> str:
    # Keep existing personality + memory + KB logic, and rely on the per-provider
    # system prompt for strict language output rules.
    try:
        from backend.config import ASSISTANT_NAME
        from backend.ai.memory_manager import load_relevant_memory
        from backend.ai.knowledge_base import search_knowledge
        from backend.ai.feedback_training_injector import load_relevant_feedback
        from backend.ai.lang_detection import detect_lang

        detected_lang = "en"
        try:
            detected_lang = detect_lang(query)
        except Exception:
            detected_lang = "en"

        personality = (
            f"You are {ASSISTANT_NAME}, a helpful desktop AI assistant. "
            "Behave naturally and clearly. "
            "If context is missing, ask a brief clarifying question."
        )

        user_memory_text = load_relevant_memory(query, user_id=None)
        kb_context = search_knowledge(query)
        kb_block = kb_context if kb_context else "(no relevant knowledge found)"

        try:
            feedback_block = load_relevant_feedback(query)
        except Exception:
            feedback_block = ""
        if not feedback_block:
            feedback_block = "(no relevant feedback/corrections found)"

        final = (
            "[PERSONALITY]\n"
            f"{personality}\n\n"
            "[USER MEMORY]\n"
            f"{user_memory_text}\n\n"
            "[KNOWLEDGE BASE]\n"
            f"{kb_block}\n\n"
            "[FEEDBACK / CORRECTIONS]\n"
            f"{feedback_block}\n\n"
            "[CURRENT USER QUERY]\n"
            f"{query}"
        )

        # Optional additional constraint for Hindi inputs.
        if detected_lang == "hi":
            final += "\n\n[ADDITIONAL CONSTRAINT] Reply in natural Hindi using Devanagari script."
        return final

    except Exception:
        return query


def ask_ai(prompt: str, conversation_id: str | None = None, history_for_ai: List[dict] | None = None) -> str:
    prompt = (prompt or "").strip()
    if not prompt:
        return ""

    final_prompt = _build_final_prompt(prompt, conversation_id=conversation_id)

    # Inject recent chat history (if provided).
    if history_for_ai:
        try:
            last_lines: list[str] = []
            for m in history_for_ai[-20:]:
                role = (m.get("role") or "").strip().lower()
                content = (m.get("content") or "").strip()
                if not content:
                    continue
                if role == "user":
                    last_lines.append(f"User: {content}")
                elif role == "assistant":
                    last_lines.append(f"Assistant: {content}")
            if last_lines:
                final_prompt = "[CHAT HISTORY (recent)]\n" + "\n".join(last_lines) + "\n\n" + final_prompt
        except Exception:
            pass

    seq = _provider_sequence()
    allow_ollama = "ollama" in seq

    last_groq_error: str | None = None
    missing_key_errors: list[str] = []

    for provider in seq:
        if provider != "ollama" and not _have_key(provider):
            msg = f"Missing required API key for {provider}"
            missing_key_errors.append(msg)
            if provider == "groq":
                last_groq_error = "Missing or placeholder GROQ_API_KEY in .env"
                if not allow_ollama:
                    return (
                        "Groq is selected, but GROQ_API_KEY is missing or still a placeholder in .env. "
                        "Paste your real Groq API key, or set OLLAMA_FALLBACK=true if you want local fallback."
                    )
            continue

        cached = _get_cached_up(provider)
        if cached is False:
            continue

        handler = _PROVIDER_HANDLERS.get(provider)
        if not handler:
            continue

        result = handler(final_prompt, conversation_id)
        if result.ok and result.text:
            _set_cached_up(provider, True)
            return result.text

        _set_cached_up(provider, False)

        if provider == "groq":
            last_groq_error = result.error or "Groq request failed"
            if not allow_ollama:
                return (
                    "Groq request failed and Ollama fallback is disabled. "
                    f"Error: {last_groq_error}"
                )

    if last_groq_error and not allow_ollama:
        return (
            "Groq request failed and Ollama fallback is disabled. "
            f"Error: {last_groq_error}"
        )

    if missing_key_errors and not allow_ollama:
        return "No online AI provider is configured. Check your .env API keys. " + "; ".join(missing_key_errors)

    return (
        "Sorry - I could not reach any AI service right now, and the offline fallback also failed. "
        "Please check your internet connection, API key, provider model name, or enable Ollama fallback."
    )

