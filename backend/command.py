import time
import threading

import eel
import requests


from backend.Ollama.voice import speech_to_text
from backend.Ollama.voice.text_to_speech import speak_text, stop_speaking
from backend.command_tts_router import speak_routed





from backend.feature import browser_search, open_target, send_whatsapp, youtube_play
from backend.automation.weather_control import get_live_weather


# Enhanced laptop-control router added without removing legacy commands.
try:
    from backend.automation.command_router import route_command as enhanced_route_command
except Exception as _riko_router_error:
    enhanced_route_command = None
    print("Enhanced automation router unavailable:", repr(_riko_router_error))

try:
    from backend.monitoring.system_stats import get_system_stats as _riko_get_system_stats
except Exception as _riko_stats_error:
    _riko_get_system_stats = None
    print("System stats module unavailable:", repr(_riko_stats_error))

# Used when Ollama backend doesn't provide an exact missing-model name.
ENGINE_MODEL_FALLBACK = "llama3:latest"

OLLAMA_BASE_URL = "http://127.0.0.1:8001"
OLLAMA_API_URL = f"{OLLAMA_BASE_URL}/chat"
OLLAMA_HEALTH_URL = f"{OLLAMA_BASE_URL}/health"

# ---- Assistant lifecycle controls (for safe shutdown) ----
assistant_running = True

listening_active = False

# Single shared guard for all microphone operations (wake word, clap, and manual question listening)
audio_input_lock = threading.RLock()


def _safe_eel_call(function_name: str, *args) -> None:
    """Call an exposed frontend function without crashing backend flow."""
    try:
        fn = getattr(eel, function_name, None)
        if fn is not None:
            fn(*args)
    except Exception:
        pass


def _mark_mic_done() -> None:
    # Lets the frontend clear window.isListening even if the normal Eel callback
    # is delayed or a voice branch returns early.
    _safe_eel_call("RikoMicDone")


# Wake word mode uses these helpers to listen without starting a second mic loop.


def is_ollama_backend_running(timeout: float = 1.0) -> bool:
    """Check whether the Riko FastAPI Ollama backend is up."""
    try:
        resp = requests.get(OLLAMA_HEALTH_URL, timeout=timeout)
        return resp.status_code == 200
    except requests.exceptions.RequestException:
        return False


def speak(text: str) -> None:
    """Backward-compatible speak.

    Speaks using existing English TTS exactly as before.
    Language routing is handled in the main command flow via speak_routed().
    """
    speak_text(text)




def ask_ollama(message, conversation_id=None):
    """Send a normal question to the local Riko Ollama API.

    Returns: (answer, conversation_id)
    - On ok=true: (data["message"], data["conversation_id"])
    - On ok=false: logs payload and returns a friendly message
    - If connection refused: returns the required user-friendly instruction

    IMPORTANT: This function must NOT call speak() or eel.DisplayMessage().
    """

    payload = {
        "conversation_id": conversation_id,
        "message": message,
        "model": None,
        "streaming": False,
    }

    start = time.time()

    try:
        resp = requests.post(OLLAMA_API_URL, json=payload, timeout=180)
        resp.raise_for_status()
        data = resp.json()

    except requests.exceptions.ConnectionError:
        return (
            "Ollama backend is not running. Please start it using python -m backend.Ollama.main",
            conversation_id,
        )
    except requests.exceptions.HTTPError:
        # HTTP status != 2xx
        try:
            payload_json = resp.json()
            print("Backend HTTP error payload:", payload_json)
        except Exception:
            print("Backend HTTP error text:", getattr(resp, "text", ""))

        return (
            "Ollama backend error. Check terminal for details.",
            conversation_id,
        )
    except Exception as e:
        print("Backend error payload:", {"ok": False, "details": repr(e)})
        return (
            "Ollama backend error. Check terminal for details.",
            conversation_id,
        )

    elapsed = time.time() - start
    print(f"Backend /chat total time: {elapsed:.2f}s")

    # ok=false
    if isinstance(data, dict) and data.get("ok") is False:
        print("Backend error payload:", data)
        print("Backend error details:", repr(data.get("details") or data.get("error") or data))

        friendly = (
            data.get("message")
            or data.get("error")
            or "Ollama returned an error. Please try again."
        )
        return str(friendly), data.get("conversation_id")

    if isinstance(data, dict) and data.get("ok") is True:
        return data.get("message", ""), data.get("conversation_id")

    return str(data.get("message") or data.get("error") or data), data.get("conversation_id")


def _is_automation_command(query: str) -> bool:
    q = (query or "").lower().strip()

    # Strict automation patterns only (avoid false positives like "binary search").
    return (
        q in {
            "open chrome",
            "open chrome now",
            "open chrome please",
            "open youtube",
            "open youtube now",
            "open youtube please",
            "open whatsapp",
            "open whatsapp now",
            "open whatsapp please",
        }
        or q.startswith("open chrome and search ")
        or q.startswith("open chrome and search")
        or q.startswith("open chrome and search ")
        or q.startswith("play ")
        or q.startswith("send whatsapp")
        or q.startswith("open whatsapp ")
        or q in {"open notepad", "open notepad now", "open notepad please"}
        or q in {"open calculator", "open calculator now", "open calculator please"}
        or q.startswith("search for ")
        or q.startswith("google ")
    )




def _route_automation(query: str):
    """Route known automation commands. Returns (answer_text, is_handled)."""

    q = (query or "").lower().strip()

    allowed_youtube = {"open youtube", "open youtube now", "open youtube please"}
    if q in allowed_youtube:
        try:
            open_target("youtube")
            return "Opening YouTube...", True
        except Exception as e:
            return f"Could not open YouTube: {e}", True

    allowed_whatsapp = {"open whatsapp", "open whatsapp now", "open whatsapp please"}
    if q in allowed_whatsapp:
        try:
            open_target("whatsapp")
            return "Opening WhatsApp...", True
        except Exception as e:
            return f"Could not open WhatsApp: {e}", True


    # open chrome and search <query>
    if q.startswith("open chrome and search "):
        try:
            search_query = q.replace("open chrome and search ", "", 1).strip()
            browser_search("chrome", search_query)
            return "Searching on Chrome...", True
        except Exception as e:
            return f"Could not search in Chrome: {e}", True

    # google <query>
    if q.startswith("google "):
        try:
            search_query = q.replace("google ", "", 1).strip()
            browser_search("chrome", search_query)
            return "Searching on Chrome...", True
        except Exception as e:
            return f"Could not search in Chrome: {e}", True

    # search for <query>
    if q.startswith("search for "):
        try:
            search_query = q.replace("search for ", "", 1).strip()
            browser_search("chrome", search_query)
            return "Searching on Chrome...", True
        except Exception as e:
            return f"Could not search in Chrome: {e}", True

    # open chrome (no search query) - strict allowlist
    if q in {"open chrome", "open chrome now", "open chrome please"}:
        try:
            open_target("chrome")
            return "Opening Chrome...", True
        except Exception as e:
            return f"Could not open Chrome: {e}", True


    # play <query>
    if q.startswith("play "):
        try:
            search_query = q.replace("play ", "", 1).strip()
            youtube_play(search_query)
            return "Playing on YouTube...", True
        except Exception as e:
            return f"Could not play on YouTube: {e}", True

    # send whatsapp ...
    if (
        q.startswith("send whatsapp")
        or q.startswith("send whatsapp ")
        or q.startswith("send whatsapp to")
        or q.startswith("send whatsapp ")
    ):

        try:
            # supported formats:
            # 1) send whatsapp to <contact> message <message>
            # 2) send whatsapp <contact> <message>
            rest = q.replace("send whatsapp", "", 1).strip()

            if rest.startswith("to "):
                rest = rest.replace("to ", "", 1).strip()

            if " message " in rest:
                # <contact> message <message>
                contact_name, msg = rest.split(" message ", 1)
                contact_name = contact_name.strip()
                message = msg.strip()
                if contact_name and message:
                    result = send_whatsapp(contact_name, message)
                    return result, True

            # try: <contact> <message>
            parts = rest.split(" ", 1)
            if len(parts) == 2:
                contact_name, message = parts[0].strip(), parts[1].strip()
                if contact_name and message:
                    result = send_whatsapp(contact_name, message)
                    return result, True

            return "Please say: send whatsapp to contact name message your message", True
        except Exception:
            return "Please say: send whatsapp to contact name message your message", True

    if q.startswith("whatsapp"):
        try:
            # unsupported/ambiguous without 'send whatsapp' prefix -> instruct
            return "Please say: send whatsapp to contact name message your message", True
        except Exception:
            return "Please say: send whatsapp to contact name message your message", True

    allowed_notepad = {"open notepad", "open notepad now", "open notepad please"}
    if q in allowed_notepad:
        try:
            open_target("notepad")
            return "Opening Notepad...", True
        except Exception as e:
            return f"Could not open Notepad: {e}", True

    allowed_calculator = {"open calculator", "open calculator now", "open calculator please"}
    if q in allowed_calculator:
        try:
            open_target("calculator")
            return "Opening Calculator...", True
        except Exception as e:
            return f"Could not open Calculator: {e}", True


    return "", False


def listen_once_and_process():
    """Listen once for the user's question and route it to process_text_command."""

    global listening_active, assistant_running

    if not assistant_running:
        return {"success": False, "error": "Assistant not running"}

    if listening_active:
        print("Listening is already active (listen_once_and_process skipped)")
        return {"success": False, "error": "Already listening"}

    # User pressed the mic — stop talking so we can hear them.
    stop_speaking()

    listening_active = True

    try:
        _safe_eel_call("ShowSiriWave")
        _safe_eel_call("ClearResponse")
        eel.DisplayStatus("I'm listening...")
        with audio_input_lock:
            query = speech_to_text.listen_once()
        eel.DisplayStatus("Recognizing...")


        query = (query or "").strip()
        if not query:
            eel.DisplayStatus("I could not hear you clearly")
            return {"success": False, "error": "I could not hear you clearly"}

        process_text_command(query, None)
        return {"success": True, "text": query}

    except Exception as e:
        print("listen_once_and_process error:", repr(e))
        try:
            eel.DisplayStatus("Microphone error")
        except Exception:
            pass
        return {"success": False, "error": "Microphone error"}
    finally:
        # Always reset so wakeword/manual listening cannot get stuck.
        listening_active = False
        _mark_mic_done()




def process_text_command(query, conversation_id=None):
    """Eel entry for typed text + automation + Ollama."""

    # Backend is the source of truth for chat persistence.
    # Frontend may pass an active conversation_id, but it should not save messages.

    query = (query or "").strip()

    print("process_text_command called:", query)
    print("Text command:", query)

        # Stop any speech from a previous response immediately — don't keep
    # talking over the new command.
    stop_speaking()

    # When invoked outside an Eel runtime (e.g., unit tests), eel.DisplayStatus
    # may not exist. Keep routing logic working regardless.
    try:
        eel.DisplayStatus("Thinking...")
    except Exception:
        pass
    try:
        eel.ShowThinking()
    except Exception:
        pass


    # --- Hard Weather Routing (must run before ANY AI/chat fallback) ---
    # NOTE: Must return early for any weather-like input so Groq/Ollama/AI fallback
    # is never used for weather.
    try:
        import re as _re
        import datetime as _dt

        q0 = (query or "").strip().lower()

        # Ignore filler words while detecting intent.
        _filler_words = {
            "riko",
            "please",
            "can you",
            "tell me",
            "give me",
            "show me",
            "i ask to you",
            "i ask to",
            "i ask",
            "what is",
            "today",
            "to",
            "the",
            "a",
            "an",
            "for",
            "at",
            "in",
            "on",
            "update",
            "report",
            "current",
            "live",
            "now",
        }

        # Quick intent keywords: detect if any appear anywhere in the sentence.
        _weather_keywords = (
            "weather",
            "mausam",
            "temperature",
            "temp",
            "forecast",
            "rain",
            "rain update",
            "raining",
            "baarish",
        )

        # Normalize whitespace for easier regex extraction.
        q_norm = _re.sub(r"\s+", " ", q0).strip()

        weather_intent = False

        # English/Hinglish intent detection anywhere in sentence.
        if any(k in q_norm for k in _weather_keywords):
            weather_intent = True

        # Explicit patterns that should count as weather even with unusual order.
        if ("mausam" in q_norm and "ka" in q_norm) or ("ka" in q_norm and "mausam" in q_norm):
            weather_intent = True

        if "rain update" in q_norm or "weather update" in q_norm or "weather report" in q_norm:
            weather_intent = True

        city = None

        def _clean_city_name(name: str) -> str:
            name = (name or "").strip()
            # Drop common trailing filler words/punctuation.
            name = _re.sub(r"[\s\.,;:!?]+$", "", name)
            return name.strip()

        def _get_default_city() -> str:
            # settings.weather.default_city > Kanpur
            try:
                from backend.services.settings_service import get_settings
                s = get_settings() or {}
                w = (s.get("weather") or {}) if isinstance(s, dict) else {}
                dc = (w.get("default_city") or "").strip()
                if dc:
                    return dc
            except Exception:
                pass
            return "Kanpur"

        if weather_intent:
            # City extraction rules: prioritize explicit city-in-phrase patterns.
            # Note: run against q_norm which includes fillers, so regexes must be robust.

            # weather in/at/for <City>
            m = _re.search(r"\bweather\s+(?:in|at|for)\s+(.+?)(?:\s*$)", q_norm)
            if m:
                city = _clean_city_name(m.group(1))

            # weather report for <City>
            if city is None:
                m = _re.search(r"\bweather\s+report\s+(?:for|in|at)\s+(.+?)(?:\s*$)", q_norm)
                if m:
                    city = _clean_city_name(m.group(1))

            # current weather in <City>
            if city is None:
                m = _re.search(r"\bcurrent\s+weather\s+(?:in|at|for)\s+(.+?)(?:\s*$)", q_norm)
                if m:
                    city = _clean_city_name(m.group(1))

            # today weather in <City>
            if city is None:
                m = _re.search(r"\btoday\s+weather\s+(?:in|at|for)\s+(.+?)(?:\s*$)", q_norm)
                if m:
                    city = _clean_city_name(m.group(1))

            # forecast in <City>
            if city is None:
                m = _re.search(r"\bforecast\s+(?:in|at|for)\s+(.+?)(?:\s*$)", q_norm)
                if m:
                    city = _clean_city_name(m.group(1))

            # temperature in/at/for <City>
            if city is None:
                m = _re.search(r"\b(?:temperature|temp)\s+(?:in|at|for)\s+(.+?)(?:\s*$)", q_norm)
                if m:
                    city = _clean_city_name(m.group(1))

            # rain update in/for <City>
            if city is None:
                m = _re.search(r"\brain\s+update\s+(?:in|at|for)\s+(.+?)(?:\s*$)", q_norm)
                if m:
                    city = _clean_city_name(m.group(1))

            # mausam <City> ka
            if city is None:
                m = _re.search(r"\bmausam\s+(.+?)\s+ka\b", q_norm)
                if m:
                    city = _clean_city_name(m.group(1))

            # <City> ka mausam
            if city is None:
                m = _re.search(r"\b(.+?)\s+ka\s+mausam\b", q_norm)
                if m:
                    city = _clean_city_name(m.group(1))

            # mausam batao / mausam ka <City> (slightly loose)
            if city is None and "mausam" in q_norm:
                m = _re.search(r"\bmausam\s+(.+?)(?:\s+ka)?\s*$", q_norm)
                if m:
                    maybe = _clean_city_name(m.group(1))
                    # Avoid extracting the generic word "batao"
                    if maybe and maybe not in {"batao", "karo", "do"}:
                        city = maybe

            # Fallback default city from settings
            default_city = _get_default_city()
            city = city or default_city

            print("[WEATHER_ROUTER_HIT]", city)

            try:
                answer = get_live_weather(city=city)
            except Exception as e:
                print("[WEATHER_ROUTER_ERROR]", repr(e))
                answer = "I couldn't fetch live weather right now. Please check your internet connection and try again."

            # Required debug print: answer
            print("[WEATHER_API_ANSWER]", answer)

            now_str = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            answer = f"Live API weather update fetched at {now_str}. {answer}"

            try:
                eel.DisplayMessage(answer)
            except Exception:
                pass
            speak_routed(answer, user_input=query)
            return
    except Exception as e:
        # Never allow weather-like inputs to fall through to AI fallback.
        try:
            q_check = (query or "").strip().lower()
            if _re.search(r"\b(weather|mausam|temperature|rain\s*update|forecast)\b", q_check):
                default_city = "Kanpur"
                print("[WEATHER_ROUTER_HIT]", default_city)
                print("[WEATHER_ROUTER_ERROR]", repr(e))
                answer = "I couldn't fetch live weather right now. Please check your internet connection and try again."
                print("[WEATHER_API_ANSWER]", answer)
                try:
                    eel.DisplayMessage(answer)
                except Exception:
                    pass
                speak_routed(answer, user_input=query)
                return
        except Exception:
            pass
        # fall through



    # --- YouTube-first routing (must run before generic open<target> parsing) ---





    # Supports:

    #   - open youtube and search <query>
    #   - youtube search <query>
    #   - search <query> on youtube
    #   - play <query> on youtube
    #   - play <query>
    try:
        import re, urllib.parse, webbrowser
        q_norm = (query or "").strip().lower()


        def _open_youtube_results(search_query: str) -> str:
            encoded = urllib.parse.quote(search_query or "")
            url = f"https://www.youtube.com/results?search_query={encoded}"
            try:
                webbrowser.open(url)
            except Exception:
                open_target(url)
            return url


        m = re.match(r"^open\s+youtube\s+and\s+search\s+(.+)$", q_norm)
        if m:
            search_query = (m.group(1) or "").strip()

            answer = f"Searching YouTube for {search_query}..."
            eel.DisplayMessage(answer)
            speak(answer)
            _open_youtube_results(search_query)
            return

        m = re.match(r"^youtube\s+search\s+(.+)$", q_norm)
        if m:
            search_query = (m.group(1) or "").strip()
            answer = f"Searching YouTube for {search_query}..."
            eel.DisplayMessage(answer)
            speak(answer)
            _open_youtube_results(search_query)
            return

        m = re.match(r"^search\s+(.+)\s+on\s+youtube$", q_norm)
        if m:
            search_query = (m.group(1) or "").strip()
            answer = f"Searching YouTube for {search_query}..."
            eel.DisplayMessage(answer)
            speak(answer)
            _open_youtube_results(search_query)
            return

        m = re.match(r"^play\s+(.+)\s+on\s+youtube$", q_norm)
        if m:
            search_query = (m.group(1) or "").strip()
            answer = f"Playing on YouTube: {search_query}..."
            eel.DisplayMessage(answer)
            speak(answer)
            _open_youtube_results(search_query)
            return

        # play <query> => YouTube search
        m = re.match(r"^play\s+(.+)$", q_norm)
        if m:
            play_query = (m.group(1) or "").strip()
            answer = f"Playing {play_query} on YouTube..."
            eel.DisplayMessage(answer)
            speak(answer)
            _open_youtube_results(play_query)
            return
    except Exception:
        # fall through to existing routing logic
        pass



    try:
        # 0) Fast allowlist routing for simple low-risk app/site commands.
        # These must bypass LLM/Groq/Ollama and any confirmation/safety routing.
        q_norm = (query or "").strip().lower()

        # open <app/site>
        fast_open_map = {


            "youtube": "youtube",
            "chrome": "chrome",
            "google": "google",
            "whatsapp": "whatsapp",
            "notepad": "notepad",
            "calculator": "calculator",
            "task manager": "task manager",
            "paint": "paint",
            "vs code": "vs code",
            "vscode": "vs code",
        }

        # Exact "open <target>" patterns
        m_open = __import__("re").match(r"^open\s+(.+)$", q_norm)
        if m_open:
            target = (m_open.group(1) or "").strip()
            if target in fast_open_map:
                answer = f"Opening {target.title() if target != 'vs code' else 'VS Code'}..."
                eel.DisplayMessage(answer)
                speak(answer)
                open_target(fast_open_map[target])
                return

        # google <query>
        m_google = __import__("re").match(r"^google\s+(.+)$", q_norm)
        if m_google:
            search_query = (m_google.group(1) or "").strip()
            answer = f"Searching Google for {search_query}..."
            eel.DisplayMessage(answer)
            speak(answer)
            browser_search("chrome", search_query)
            return

        # search <query> / search for <query>
        m_search_for = __import__("re").match(r"^(search\s+for)\s+(.+)$", q_norm)
        if m_search_for:
            search_query = (m_search_for.group(2) or "").strip()
            answer = f"Searching for {search_query}..."
            eel.DisplayMessage(answer)
            speak(answer)
            browser_search("chrome", search_query)
            return

        m_search = __import__("re").match(r"^search\s+(.+)$", q_norm)
        if m_search and not q_norm.startswith("search for "):
            search_query = (m_search.group(1) or "").strip()
            answer = f"Searching for {search_query}..."
            eel.DisplayMessage(answer)
            speak(answer)
            browser_search("chrome", search_query)
            return

        # play <query> => YouTube search
        m_play = __import__("re").match(r"^play\s+(.+)$", q_norm)
        if m_play:
            play_query = (m_play.group(1) or "").strip()
            answer = f"Playing {play_query} on YouTube..."
            eel.DisplayMessage(answer)
            speak(answer)
            youtube_play(play_query)
            return

        # 1) New safe modular automation router. It handles laptop control, files,
        # WhatsApp, screen vision, keyboard/mouse, and confirmation commands.
        if enhanced_route_command is not None:
            try:
                answer, handled = enhanced_route_command(query)
                if handled:
                    print("Enhanced automation answer:", answer)
                    try:
                        eel.DisplayMessage(answer)
                    except Exception:
                        pass
                    speak_routed(answer, user_input=query)
                    return
            except Exception as e:
                print("Enhanced automation router error:", repr(e))

            # If not handled, fall through to next routing steps.


        # 2) Existing legacy automation kept as fallback, unchanged.
        if _is_automation_command(query):
            answer, handled = _route_automation(query)
            if handled:
                print("Ollama answer:", answer)
                try:
                    eel.DisplayMessage(answer)
                except Exception:
                    pass
                speak_routed(answer, user_input=query)
                return



        # Note: previously, any message starting with "open ", "launch ",
        # "start ", "google ", "search ", or "play " that wasn't claimed by
        # one of the routers above was hard-refused here with a canned
        # message, even for ordinary conversation like "search for meaning
        # in life" or "start a story about...". Both routers above already
        # mark every one of those prefixes as handled=True (success or
        # failure), so this only used to matter when a router was unavailable
        # or raised - and in that case, refusing outright was worse than just
        # asking the AI. So we now simply let it fall through below.



        if not query:
            eel.DisplayMessage("")
            return

        # 3) Local memory (SQLite) quick commands
        from backend.database.memory_service import save_memory, get_memory

        q_lower = query.lower().strip()

        if q_lower.startswith("remember that "):
            rest = (query[len("remember that ") :]).strip()
            # Expected: "my <thing> is <value>" -> store as key=<thing>, value=<value>
            # Minimal parsing, safe fallback.
            key = None
            value = None
            if " is " in rest:
                k, v = rest.split(" is ", 1)
                key = k.strip()
                value = v.strip()
            elif rest.startswith("my ") and " is " in rest:
                # not reachable due to previous check, kept for safety
                pass

            if key and value:
                msg = save_memory(key, value)
                eel.DisplayMessage(msg)
                speak(msg)
                return
            else:
                msg = "Please say it like: remember that my laptop ram is 16 gb"
                eel.DisplayMessage(msg)
                speak(msg)
                return

        if q_lower.startswith("what is my "):
            key = query[len("what is my ") :].strip()
            val = get_memory(key)
            if val:
                msg = f"Your {key} is {val}."
            else:
                msg = f"I don't have a saved value for {key} yet."
            eel.DisplayMessage(msg)
            speak(msg)
            return

        # 4) Continuous chat: persist user + assistant and include last N messages as AI context.
        # Backend is the source of truth for chat storage.
        try:
            from backend.services.chat_session import (
                create_conversation,
                get_last_active_conversation_id,
                add_message,
                get_recent_messages,
                set_conversation_title,
            )
        except Exception:
            create_conversation = None
            get_last_active_conversation_id = None
            add_message = None
            get_recent_messages = None
            set_conversation_title = None

        # If we got no conversation_id from frontend/voice, continue last or create.
        conv_id = conversation_id
        if not conv_id and get_last_active_conversation_id is not None:
            try:
                conv_id = get_last_active_conversation_id()
            except Exception:
                conv_id = None

        if not conv_id and create_conversation is not None:
            try:
                conv_id = create_conversation("New chat")
            except Exception:
                conv_id = None

        # Save user message early (so sidebar can reflect it later if needed).
        # Avoid double-saving: frontend must not persist.
        try:
            from backend.services.settings_service import get_settings
            _s = get_settings()
        except Exception:
            _s = None

        _chat_cfg = (_s or {}).get('chat') or {}
        _save_history = bool(_chat_cfg.get('save_history', True))
        _incognito = bool(_chat_cfg.get('incognito_mode', False))

        if conv_id and add_message is not None and _save_history and not _incognito:
            try:
                add_message(conv_id, "user", query)
            except Exception:
                pass


        # Build conversation-aware history (last 12 messages user+assistant) for provider.
        # We do NOT include the current query here because it was just saved; provider will receive
        # history + current query separately to avoid duplication.
        history_for_ai: list[dict] = []
        if conv_id and get_recent_messages is not None:
            try:
                history_for_ai = get_recent_messages(conv_id, limit_messages=12)
            except Exception:
                history_for_ai = []

        # Trim current user message from the history_for_ai if it exists at the end.
        if history_for_ai and history_for_ai[-1].get("role") == "user" and history_for_ai[-1].get("content") == query:
            history_for_ai = history_for_ai[:-1]

        # Apply context message count setting
        try:
            context_limit = int((_chat_cfg or {}).get('context_messages', 12))
        except Exception:
            context_limit = 12
        context_limit = max(1, min(50, context_limit))
        history_for_ai = history_for_ai[-context_limit:]

        # Ask AI with provider_manager. We pass chat history via a prefixed prompt wrapper

        # implemented below in provider_manager.
        from backend.ai.provider_manager import ask_ai

        answer = ask_ai(query, conv_id, history_for_ai=history_for_ai)

        # Language-split requirement:
        # - English: display + speech are the same (English).
        # - Hindi/Hinglish/Devanagari: speech must be Devanagari Hindi for Sarvam,
        #   but UI/chat display must be Hinglish/Roman Hindi (NOT Devanagari).
        #
        # NOTE: provider_manager currently generates Hindi for both UI and speech.
        # Until we add true dual-generation, we approximate display_text by romanizing
        # common Devanagari -> Hinglish tokens.
        from backend.ai.lang_detection import detect_lang
        detected_lang = detect_lang(query)
        if detected_lang == "hi":
            print("[LangMode] Hindi/Hinglish detected")
            display_text = answer  # fallback if romanization fails
            speech_text = answer

            # Very lightweight Devanagari->Roman Hindi approximation for UI.
            # This is best-effort and intended to avoid showing Devanagari in the UI.
            try:
                mapping = {
                    "अ":"a","आ":"aa","इ":"i","ई":"ee","उ":"u","ऊ":"oo","ए":"e","ऐ":"ai","ओ":"o","औ":"au",
                    "क":"k","ख":"kh","ग":"g","घ":"gh","च":"ch","छ":"chh","ज":"j","झ":"jh",
                    "ट":"t","ठ":"th","ड":"d","ढ":"dh","त":"t","थ":"th","द":"d","ध":"dh","न":"n",
                    "प":"p","फ":"ph","ब":"b","भ":"bh","म":"m","य":"y","र":"r","ल":"l","व":"v",
                    "स":"s","श":"sh","ह":"h",
                    "ा":"aa","ि":"i","ी":"ee","ु":"u","ू":"oo","े":"e","ै":"ai","ो":"o","ौ":"au",
                    "ं":"n","ः":"h","ँ":"n",
                }
                roman = "".join(mapping.get(ch, "" if ch == "्" else ch) for ch in (speech_text or ""))
                # Clean multiple spaces
                display_text = " ".join(roman.split())
            except Exception:
                print("[DisplayText] Romanization fallback failed")

            print("[DisplayText] Using Hinglish/Roman display text")
            # Debug logs for TTS flow
            # (Actual TTS router will also log its own path.)
            print("[LangMode] Hindi/Hinglish detected")
            print("[DisplayText] Using Hinglish/Roman display text")
            print("[SpeechText] Using Devanagari Hindi for Sarvam")
        else:
            display_text = answer
            speech_text = answer

        # Send display_text to frontend/chat box
        eel.DisplayMessage(display_text)

        # Debug + language detection + routing

        user_text = query
        try:
            from backend.ai.lang_detection import detect_lang

            detected_lang = detect_lang(user_text)
        except Exception:
            detected_lang = "en"

        llm_mode = "hi-devanagari" if detected_lang == "hi" else "en"

        print("[USER TEXT]", user_text)
        print("[LANG DETECTED]", detected_lang)
        print("[LLM LANGUAGE MODE]", llm_mode)
        print("[AI ANSWER]", (answer or "")[:150])

        # Keep existing TTS router behavior: it uses user_input to choose Sarvam vs English.
        # Provider name/route is inferred from detected language.
        print("[TTS ROUTE]", "sarvam_hindi" if detected_lang == "hi" else "english")


        # Respect Settings: speak only when voice is enabled
        try:
            from backend.services.settings_service import get_settings
            _s = get_settings()
            if (_s.get('voice') or {}).get('enabled', True):
                # Primary router decides Sarvam vs English using user_input
                speak_routed(speech_text, user_input=query)
        except Exception:
            speak_routed(speech_text, user_input=query)




        # Save assistant response (respect save_history/incognito)
        if conv_id and add_message is not None and answer and _save_history and not _incognito:
            try:
                add_message(conv_id, "assistant", answer)
            except Exception:
                pass


        # Auto-set title from first user message.
        try:
            if conv_id and set_conversation_title is not None:
                if answer and query:
                    # If title is still default, update it.
                    # Keep it simple: set every time; function clamps.
                    set_conversation_title(conv_id, (query.strip()[:60] or "New chat"))
        except Exception:
            pass

    




    finally:
        try:
            eel.HideThinking()
        except Exception:
            pass



@eel.expose
def takeAllCommands():
    """Listen once from the mic and process the recognized command."""
    print("takeAllCommands called")
    return listen_once_and_process()


@eel.expose
def start_wakeword_mode():
    global assistant_running
    assistant_running = True

    from backend.Ollama.voice.wakeword import start_wakeword_listener

    start_wakeword_listener()
    print("Wake word mode started")


@eel.expose
def stop_wakeword_mode():
    from backend.Ollama.voice.wakeword import stop_wakeword_listener

    stop_wakeword_listener()
    print("Wake word mode stopped")


@eel.expose
def start_clap_mode():
    from backend.Audio.clap_detection import start_clap_listener

    start_clap_listener()
    print("Clap mode started")


@eel.expose
def stop_clap_mode():
    from backend.Audio.clap_detection import stop_clap_listener

    stop_clap_listener()
    print("Clap mode stopped")



@eel.expose
def get_live_system_stats():
    """Return live CPU/RAM/disk/battery/network stats for Rikohood."""
    if _riko_get_system_stats is None:
        return {"ok": False, "error": "System stats module unavailable"}
    try:
        return _riko_get_system_stats()
    except Exception as e:
        return {"ok": False, "error": str(e)}


@eel.expose
def shutdown_assistant():
    """Shutdown assistant from UI (beforeunload)."""

    global assistant_running, listening_active
    assistant_running = False
    listening_active = False

    # Stop wake word
    try:
        from backend.Ollama.voice.wakeword import stop_wakeword_listener

        stop_wakeword_listener()
    except Exception:
        pass

    # Stop clap listener
    try:
        from backend.Audio.clap_detection import stop_clap_listener

        stop_clap_listener()
    except Exception:
        pass

    # Stop mic-based listening loop (listen_once_and_process guards via listening_active)
    # No extra thread/mic loop is started from here.

    print("Riko shutdown requested from UI")

    try:
        global auto_engine
        if auto_engine is not None:
            auto_engine.stop()
    except Exception:
        pass


