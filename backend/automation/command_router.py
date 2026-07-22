from __future__ import annotations

import re
from typing import Callable, Dict, Tuple

from backend.automation import app_control, browser_control, file_manager, mouse_keyboard, screen_vision, system_control, weather, whatsapp_control, windows_integration
from backend.productivity import productivity_tools
from backend.automation.safety_guard import (
    clear_pending,
    guard_or_pending,
    is_cancel,
    is_confirmation,
    log_action,
    peek_pending,
    pop_pending,
)

try:
    from backend.config import CONTACTS
except Exception:
    CONTACTS = {}


def _clean(q: str) -> str:
    return (q or "").strip()


def _after(text: str, prefix: str) -> str:
    return text[len(prefix):].strip()


def _run_action(action_key: str, payload: dict) -> str:
    if action_key == "open":
        return app_control.open_app_or_site(payload["target"])
    if action_key == "close_window":
        return app_control.close_window(payload.get("target", ""))
    if action_key == "window_action":
        return app_control.window_action(payload["action"], payload.get("target", ""))
    if action_key == "google_search":
        return browser_control.google_search(payload["query"])
    if action_key == "youtube_search":
        return browser_control.youtube_search(payload["query"])
    if action_key == "create_folder":
        return file_manager.create_folder(payload["name"], payload.get("base", "desktop"))
    if action_key == "create_file":
        return file_manager.create_file(payload["name"], payload.get("content", ""), payload.get("base", "desktop"))
    if action_key == "delete_path":
        return file_manager.delete_path(payload["path"])
    if action_key == "rename_path":
        return file_manager.rename_path(payload["old"], payload["new"])
    if action_key == "move_path":
        return file_manager.move_path(payload["src"], payload["dest"])
    if action_key == "copy_path":
        return file_manager.copy_path(payload["src"], payload["dest"])
    if action_key == "search_file":
        return file_manager.search_file(payload["name"], payload.get("root", ""))
    if action_key == "click":
        return mouse_keyboard.click(payload.get("x"), payload.get("y"))
    if action_key == "type_text":
        return mouse_keyboard.type_text(payload["text"])
    if action_key == "press_key":
        return mouse_keyboard.press_key(payload["key"])
    if action_key == "hotkey":
        return mouse_keyboard.hotkey(*payload["keys"])
    if action_key == "scroll":
        return mouse_keyboard.scroll(payload["amount"])
    if action_key == "screenshot":
        return screen_vision.take_screenshot(payload.get("path"))
    if action_key == "read_screen":
        return screen_vision.read_screen_text()
    if action_key == "shutdown":
        return system_control.shutdown()
    if action_key == "restart":
        return system_control.restart()
    if action_key == "sleep":
        return system_control.sleep()
    if action_key == "settings":
        return system_control.open_settings(payload.get("section", ""))
    if action_key == "run_command":
        return system_control.run_safe_command(payload["command"])
    if action_key == "whatsapp":
        return whatsapp_control.send_whatsapp_web(payload["to"], payload["message"], CONTACTS)
    if action_key == "processes":
        return windows_integration.list_running_processes()
    if action_key == "create_note":
        return productivity_tools.create_note(payload["text"])
    if action_key == "add_todo":
        return productivity_tools.add_todo(payload["text"])
    if action_key == "list_todos":
        return productivity_tools.list_todos()
    if action_key == "weather":
        return weather.get_weather(payload.get("location", ""))
    return "Unknown action."


def _maybe_confirm(command: str, label: str, action_key: str, payload: dict, force_risk: str | None = None) -> Tuple[str, bool]:
    allowed, msg = guard_or_pending(command, label, action_key, payload, force_risk=force_risk)
    if not allowed:
        return msg, True
    try:
        result = _run_action(action_key, payload)
        log_action(command, action_key, "done", result)
        return result, True
    except Exception as e:
        log_action(command, action_key, "error", repr(e))
        return f"Action failed: {e}", True


def route_command(command: str) -> Tuple[str, bool]:
    """Route typed/voice commands into safe laptop automation.

    Returns (answer, handled). Existing legacy commands can still run if handled is False.
    """
    raw = _clean(command)
    q = raw.lower()
    if not q:
        return "", False

    # Words like "yes", "no", "cancel", "stop" only mean "confirm/cancel the
    # pending automation action" when one is actually waiting. Otherwise they
    # are ordinary conversation (e.g. "no I don't think so") and should fall
    # through to the AI instead of being swallowed here.
    has_pending = peek_pending() is not None

    if has_pending and is_cancel(raw):
        return clear_pending(), True

    if has_pending and is_confirmation(raw):
        pending = pop_pending()
        if not pending:
            return "There is no pending action to confirm.", True
        try:
            result = _run_action(pending.action_key, pending.payload)
            log_action(pending.command, pending.action_key, "confirmed_done", result)
            return result, True
        except Exception as e:
            log_action(pending.command, pending.action_key, "confirmed_error", repr(e))
            return f"Confirmed action failed: {e}", True

    if q in {"stop everything", "emergency stop", "riko stop", "stop riko"}:
        return clear_pending(), True

    # Open apps/sites
    for p in ("open ", "launch ", "start "):
        if q.startswith(p):
            target = raw[len(p):].strip()
            return _maybe_confirm(raw, f"open {target}", "open", {"target": target}, force_risk="low")

    # Search/browser
    if q.startswith("google "):
        query = _after(raw, "google ")
        return _maybe_confirm(raw, f"search Google for {query}", "google_search", {"query": query}, force_risk="low")
    if q.startswith("search for "):
        query = _after(raw, "search for ")
        return _maybe_confirm(raw, f"search Google for {query}", "google_search", {"query": query}, force_risk="low")
    if q.startswith("youtube search "):
        query = _after(raw, "youtube search ")
        return _maybe_confirm(raw, f"search YouTube for {query}", "youtube_search", {"query": query}, force_risk="low")
    if q.startswith("play "):
        query = _after(raw, "play ")
        return _maybe_confirm(raw, f"search/play YouTube for {query}", "youtube_search", {"query": query}, force_risk="low")

    # WhatsApp: save contact
    #   save whatsapp contact ravi 919876543210
    m_save = re.match(r"^save\s+whatsapp\s+contact\s+(.+?)\s+(.+)$", raw, flags=re.I)
    if m_save:
        name = m_save.group(1).strip()
        phone_raw = m_save.group(2).strip()
        # Normalize phone (10-digit Indian => +91)
        import re as _re
        digits = _re.sub(r"\D", "", phone_raw)
        if len(digits) == 10:
            phone_norm = "+91" + digits
        elif digits:
            phone_norm = "+" + digits
        else:
            phone_norm = phone_raw

        try:
            # Import and update backend/contacts_local.py CONTACTS dict.
            import importlib
            import backend.contacts_local as contacts_local  # type: ignore
            importlib.reload(contacts_local)
            if not hasattr(contacts_local, "CONTACTS"):
                contacts_local.CONTACTS = {}
            contacts_local.CONTACTS[name] = phone_norm

            # Persist to file by editing the module source is complex;
            # instead, rely on the in-memory dict for this session.
            # (If you want persistence across restarts, we'll later implement
            # a JSON file-based store.)

            return (
                f"Saved WhatsApp contact '{name}' with number '{phone_norm}'."
            ), True
        except Exception as e:
            return f"Failed to save contact: {e}", True

    # WhatsApp formats
    if q.startswith("send whatsapp") or q.startswith("send message"):
        rest = re.sub(r"^(send whatsapp|send message)( to)?", "", raw, flags=re.I).strip()
        to = ""
        msg = ""
        if " message " in rest.lower():
            parts = re.split(r"\s+message\s+", rest, maxsplit=1, flags=re.I)
            to, msg = parts[0].strip(), parts[1].strip()
        elif ":" in rest:
            to, msg = rest.split(":", 1)
        else:
            parts = rest.split(" ", 1)
            if len(parts) == 2:
                to, msg = parts
        if to and msg:
            return _maybe_confirm(raw, f"send WhatsApp message to {to}: {msg}", "whatsapp", {"to": to, "message": msg}, force_risk="medium")
        return "Use: send whatsapp to contact message your message", True


    # File/folder commands
    m = re.match(r"^(create|make) folder(?: on desktop)?(?: named| name)?\s+(.+)$", q)
    if m:
        name = raw[raw.lower().find(m.group(2)):].strip()
        return _maybe_confirm(raw, f"create folder {name} on Desktop", "create_folder", {"name": name, "base": "desktop"}, force_risk="low")

    m = re.match(r"^(create|make) file(?: on desktop)?(?: named| name)?\s+(.+)$", q)
    if m:
        name = raw[raw.lower().find(m.group(2)):].strip()
        return _maybe_confirm(raw, f"create file {name} on Desktop", "create_file", {"name": name, "base": "desktop"}, force_risk="low")

    if q.startswith("delete ") or q.startswith("remove "):
        path = re.sub(r"^(delete|remove)\s+", "", raw, flags=re.I).strip()
        return _maybe_confirm(raw, f"move {path} to Recycle Bin", "delete_path", {"path": path}, force_risk="high")

    m = re.match(r"^rename\s+(.+?)\s+to\s+(.+)$", raw, flags=re.I)
    if m:
        return _maybe_confirm(raw, f"rename {m.group(1)} to {m.group(2)}", "rename_path", {"old": m.group(1), "new": m.group(2)}, force_risk="medium")

    m = re.match(r"^move\s+(.+?)\s+to\s+(.+)$", raw, flags=re.I)
    if m:
        return _maybe_confirm(raw, f"move {m.group(1)} to {m.group(2)}", "move_path", {"src": m.group(1), "dest": m.group(2)}, force_risk="medium")

    m = re.match(r"^copy\s+(.+?)\s+to\s+(.+)$", raw, flags=re.I)
    if m:
        return _maybe_confirm(raw, f"copy {m.group(1)} to {m.group(2)}", "copy_path", {"src": m.group(1), "dest": m.group(2)}, force_risk="low")

    if q.startswith("find file ") or q.startswith("search file "):
        name = re.sub(r"^(find file|search file)\s+", "", raw, flags=re.I).strip()
        return _maybe_confirm(raw, f"search files named {name}", "search_file", {"name": name}, force_risk="low")

    # Mouse/keyboard
    if q == "click" or q.startswith("click "):
        nums = re.findall(r"\d+", q)
        payload = {"x": int(nums[0]), "y": int(nums[1])} if len(nums) >= 2 else {}
        return _maybe_confirm(raw, "click mouse", "click", payload, force_risk="medium")

    if q.startswith("type "):
        text = raw[5:].strip()
        return _maybe_confirm(raw, f"type text: {text}", "type_text", {"text": text}, force_risk="medium")

    if q.startswith("press "):
        key = raw[6:].strip().lower().replace(" ", "")
        return _maybe_confirm(raw, f"press {key}", "press_key", {"key": key}, force_risk="medium")

    if q.startswith("shortcut ") or q.startswith("hotkey "):
        keys_text = re.sub(r"^(shortcut|hotkey)\s+", "", raw, flags=re.I).strip().lower()
        keys = [k.strip() for k in re.split(r"\+| ", keys_text) if k.strip()]
        return _maybe_confirm(raw, f"press shortcut {'+'.join(keys)}", "hotkey", {"keys": keys}, force_risk="medium")

    if q.startswith("scroll up"):
        return _maybe_confirm(raw, "scroll up", "scroll", {"amount": 600}, force_risk="medium")
    if q.startswith("scroll down"):
        return _maybe_confirm(raw, "scroll down", "scroll", {"amount": -600}, force_risk="medium")

    # Screen vision
    if q in {"take screenshot", "screenshot", "capture screen"}:
        return _maybe_confirm(raw, "take screenshot", "screenshot", {}, force_risk="low")
    if q in {"read screen", "read screen text", "what is on my screen"}:
        return _maybe_confirm(raw, "read screen text", "read_screen", {}, force_risk="low")

    # Weather — auto-detects the user's location from their IP when no city
    # is named, so "what's the weather" needs nothing else spoken.
    m = re.match(r"^weather (?:in|for|at)\s+(.+)$", q)
    if m:
        city = raw[raw.lower().find(m.group(1)):].strip()
        return _maybe_confirm(raw, f"check weather in {city}", "weather", {"location": city}, force_risk="low")
    if q in {
        "weather", "what's the weather", "whats the weather", "how's the weather",
        "hows the weather", "weather today", "current weather", "weather update",
        "weather report", "what is the weather", "what is the weather like",
        "temperature outside", "what's the temperature", "whats the temperature",
        "is it raining", "how hot is it", "how cold is it", "will it rain today",
    }:
        return _maybe_confirm(raw, "check current weather", "weather", {}, force_risk="low")


    # Productivity
    if q.startswith("create note ") or q.startswith("save note "):
        text = re.sub(r"^(create note|save note)\s+", "", raw, flags=re.I).strip()
        return _maybe_confirm(raw, "save note", "create_note", {"text": text}, force_risk="low")

    if q.startswith("add todo ") or q.startswith("add task "):
        text = re.sub(r"^(add todo|add task)\s+", "", raw, flags=re.I).strip()
        return _maybe_confirm(raw, "add to-do", "add_todo", {"text": text}, force_risk="low")

    if q in {"show todo", "show todos", "list todo", "list todos", "to do list", "todo list"}:
        return _maybe_confirm(raw, "show to-do list", "list_todos", {}, force_risk="low")

    # Windows/system
    if q == "shutdown laptop" or q == "shutdown computer":
        return _maybe_confirm(raw, "shutdown laptop", "shutdown", {}, force_risk="high")
    if q == "restart laptop" or q == "restart computer":
        return _maybe_confirm(raw, "restart laptop", "restart", {}, force_risk="high")
    if q in {"sleep laptop", "sleep computer"}:
        return _maybe_confirm(raw, "sleep laptop", "sleep", {}, force_risk="high")
    if q.startswith("open settings"):
        return _maybe_confirm(raw, "open Windows Settings", "settings", {"section": ""}, force_risk="low")
    if q in {"show processes", "running processes", "top processes"}:
        return _maybe_confirm(raw, "show running processes", "processes", {}, force_risk="low")

    if q.startswith("run command "):
        cmd = raw[len("run command "):].strip()
        return _maybe_confirm(raw, f"run terminal command: {cmd}", "run_command", {"command": cmd}, force_risk="high")

    return "", False
