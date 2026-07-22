import eel
from backend.feature import *
from backend.command import *

eel.init("frontend")


# ----------------------
# Settings (JSON, backend-driven)
# ----------------------
try:
    from backend.services.settings_service import (
        get_settings as _get_settings,
        update_setting as _update_setting,
        update_settings as _update_settings,
        reset_settings as _reset_settings,
        test_ai_provider as _test_ai_provider,
        test_microphone as _test_microphone,
        test_tts as _test_tts,
        test_weather as _test_weather,
    )
except Exception:
    _get_settings = None
    _update_setting = None
    _update_settings = None
    _reset_settings = None
    _test_ai_provider = None
    _test_microphone = None
    _test_tts = None
    _test_weather = None


@eel.expose
def get_settings():
    if _get_settings is None:
        return {}
    try:
        return _get_settings()
    except Exception:
        return {}


@eel.expose
def update_setting(section, key, value):
    if _update_setting is None:
        return {}
    try:
        return _update_setting(section, key, value)
    except Exception:
        return get_settings()


@eel.expose
def update_settings(settingsObject):
    if _update_settings is None:
        return {}
    try:
        return _update_settings(settingsObject)
    except Exception:
        return get_settings()


@eel.expose
def reset_settings():
    if _reset_settings is None:
        return {}
    try:
        return _reset_settings()
    except Exception:
        return get_settings()


@eel.expose
def test_ai_provider():
    if _test_ai_provider is None:
        return {"ok": False, "error": "test_ai_provider unavailable"}
    try:
        return _test_ai_provider()
    except Exception as e:
        return {"ok": False, "error": repr(e)}


@eel.expose
def test_microphone():
    if _test_microphone is None:
        return {"ok": False, "error": "test_microphone unavailable"}
    try:
        return _test_microphone()
    except Exception as e:
        return {"ok": False, "error": repr(e)}


@eel.expose
def test_tts():
    if _test_tts is None:
        return {"ok": False, "error": "test_tts unavailable"}
    try:
        return _test_tts()
    except Exception as e:
        return {"ok": False, "error": repr(e)}


@eel.expose
def test_weather():
    if _test_weather is None:
        return {"ok": False, "error": "test_weather unavailable"}
    try:
        return _test_weather()
    except Exception as e:
        return {"ok": False, "error": repr(e)}


import os

# ---- Continuous chat history (SQLite) via backend/services/chat_session.py ----
try:
    from backend.services.chat_session import (
        create_conversation,
        list_conversations,
        load_conversation,
        add_message,
        get_last_active_conversation_id,
        set_conversation_title,
        delete_conversation,
    )
except Exception:
    create_conversation = None
    list_conversations = None
    load_conversation = None
    add_message = None
    get_last_active_conversation_id = None
    set_conversation_title = None
    delete_conversation = None





# ---- Continuous chat history Eel API (SQLite-backed) ----
@eel.expose
def get_last_chat():
    try:
        if get_last_active_conversation_id is None:
            return None
        return get_last_active_conversation_id()
    except Exception:
        return None


@eel.expose
def create_new_chat():
    try:
        if create_conversation is None:
            return None
        conv_id = create_conversation("New chat")
        return conv_id
    except Exception:
        return None


@eel.expose
def get_chat_list():
    """Return recent chats for sidebar."""
    try:
        if list_conversations is None:
            return []
        items = list_conversations(limit=200)
        return [{"id": x.id, "title": x.title, "updatedAt": x.updated_at} for x in items]
    except Exception:
        return []


@eel.expose
def load_chat(chat_id):
    try:
        if not chat_id or load_conversation is None:
            return {}
        return load_conversation(chat_id)
    except Exception:
        return {}


@eel.expose
def save_message(chat_id, role, content):
    """Save a single message.

    Backend is the main persistence source. Frontend should call this only
    if you later choose to save client-side events; the current flow saves
    messages in backend.command.process_text_command.
    """
    try:
        if not chat_id or add_message is None:
            return False
        add_message(chat_id, role, content)
        return True
    except Exception:
        return False


@eel.expose
def delete_chat(chat_id):
    try:
        if not chat_id or delete_conversation is None:
            return False
        delete_conversation(chat_id)
        return True
    except Exception:
        return False


# Eel bridge for the AI Monitoring Panel (real-time system telemetry)
@eel.expose
def get_system_stats():

    try:
        from backend.monitoring.system_monitor import get_system_stats as _get
        return _get()
    except Exception as e:
        # Always return a safe shape so the frontend never breaks.
        return {
            "ok": False,
            "error": str(e),
            "battery": {"available": False},
        }


# --- assistant memory/training command routing ---
@eel.expose
def analyze_uploaded_image(image_base64, user_prompt="What is in this image?"):
    """Analyze an uploaded image using a Groq vision-capable model.

    Frontend passes base64 (no data URL prefix required).
    """
    try:
        from backend.automation.image_vision import analyze_image_with_groq

        answer = analyze_image_with_groq(image_base64, user_prompt)
        try:
            eel.DisplayMessage(answer)
        except Exception:
            pass

        # Speak if speak_text is available (always safe)
        try:
            from backend.Ollama.voice.text_to_speech import speak_text
            speak_text(answer)
        except Exception:
            # speaking is optional
            pass

        return answer
    except Exception as e:
        msg = f"Image analysis failed: {e}"
        try:
            eel.DisplayMessage(msg)
        except Exception:
            pass
        try:
            from backend.Ollama.voice.text_to_speech import speak_text
            speak_text(msg)
        except Exception:
            pass
        return msg


@eel.expose
def process_text_command(query, conversation_id=None):


    """Eel entry for typed text + voice text.

    This function keeps existing automation + ask_ai routing intact, but
    adds an early memory/training command parser.

    Comments:
    - Voice is already converted to text (speech-to-text) before it reaches
      this function.
    - We reuse the same backend.command_memory_parser for both voice and
      typing so learning behavior stays consistent.
    """

    from backend.Ollama.voice.text_to_speech import speak_text, stop_speaking

    try:
        stop_speaking()
    except Exception:
        pass

    query = (query or "").strip()
    if not query:
        eel.DisplayMessage("")
        return

    # 1) Detect training/memory commands (voice + typing use same parser)
    try:
        from backend.command_memory_parser import parse_memory_command

        from backend.ai.knowledge_writers import (
            remember_or_save_short_fact,
            save_knowledge,
            update_memory_field,
            forget_memory_field_or_note,
            log_correction,
        )
        from backend.ai.last_answer_tracker import LastAnswerTracker

        # In-process singleton: survives until app restart.
        if not hasattr(process_text_command, "_last_tracker"):
            process_text_command._last_tracker = LastAnswerTracker()

        print("[MEMORY_PARSER] received:", query)
        action = parse_memory_command(query)
        handled = action.get("handled")
        print("[MEMORY_PARSER] handled:", handled, "action:", action.get("action"))
        if handled is True:
            act = action.get("action")
            data = action.get("data") or {}


            if act == "remember_or_save_short_fact":
                msg = remember_or_save_short_fact(data.get("payload") or "")
            elif act == "save_knowledge":
                msg = save_knowledge(data.get("payload") or "")
            elif act == "update_memory_field":
                msg = update_memory_field(data.get("field") or "", data.get("value") or "")
            elif act == "forget_memory_field_or_note":
                msg = forget_memory_field_or_note(data.get("what") or "")
            elif act == "correct_last_answer":
                corrected = data.get("corrected_answer") or ""
                tracker = process_text_command._last_tracker
                if not tracker.last_query or not tracker.last_answer:
                    msg = "I don't have a previous answer to correct yet. Ask something first, then say your correction."
                else:
                    msg = log_correction(tracker.last_query, tracker.last_answer, corrected)
            else:
                msg = "I couldn't process that training command right now."

            eel.DisplayMessage(msg)
            speak_text(msg)
            return


    except Exception:
        # Never break UI.
        pass

    # 2) If not a training command, keep the existing full command routing.
    # Import lazily to avoid circular imports during startup.
    try:
        from backend.command import process_text_command as legacy_process

        # legacy_process already handles automation + ask_ai + TTS.
        # NOTE: we intentionally do NOT call memory writer again here.
        # But we still want our correction tracker to update for later corrections.
        try:
            from backend.ai.last_answer_tracker import LastAnswerTracker
            if not hasattr(process_text_command, "_last_tracker"):
                process_text_command._last_tracker = LastAnswerTracker()
        except Exception:
            pass

        legacy_process(query, conversation_id)

    except Exception:
        # As a last resort, just ask AI via provider_manager.
        from backend.ai.provider_manager import ask_ai

        answer = ask_ai(query, conversation_id)
        eel.DisplayMessage(answer)
        speak_text(answer)


# ---- existing Eel start wrapper ----

def start_eel():

    # Use non-default port to avoid bind conflicts while restoring core UI
    eel.start("index.html", mode="edge", host="localhost", port=8081, block=True)


start_eel()

