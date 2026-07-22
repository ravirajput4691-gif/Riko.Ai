from __future__ import annotations

import os
import subprocess
import webbrowser
from typing import Optional

APP_ALIASES = {
    "chrome": "chrome.exe",
    "google chrome": "chrome.exe",
    "edge": "msedge.exe",
    "microsoft edge": "msedge.exe",
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "paint": "mspaint.exe",
    "task manager": "taskmgr.exe",
    "control panel": "control.exe",
    "settings": "ms-settings:",
    "word": "winword.exe",
    "excel": "excel.exe",
    "powerpoint": "powerpnt.exe",
    "cmd": "cmd.exe",
    "terminal": "wt.exe",
    "vs code": "code.exe",
    "vscode": "code.exe",
}

SITE_ALIASES = {
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "whatsapp": "https://web.whatsapp.com",
    "gmail": "https://mail.google.com",
    "instagram": "https://www.instagram.com",
    "facebook": "https://www.facebook.com",
    "linkedin": "https://www.linkedin.com",
}


def open_app_or_site(target: str) -> str:
    target = (target or "").strip().lower()
    if not target:
        return "Tell me what to open."

    def _log(method: str, result: str | None = None, error: str | None = None):
        print(f"[APP_OPEN] target={target} method={method} result={result or ''} error={error or ''}")

    # Websites
    if target in SITE_ALIASES:
        try:
            webbrowser.open(SITE_ALIASES[target])
            _log("webbrowser.open", result=SITE_ALIASES[target])
            return f"Opening {target}."
        except Exception as e:
            _log("webbrowser.open", error=repr(e))

    # Direct URLs
    if target.startswith("http://") or target.startswith("https://"):
        try:
            webbrowser.open(target)
            _log("webbrowser.open", result=target)
            return "Opening website."
        except Exception as e:
            _log("webbrowser.open", error=repr(e))

    # Domain-like guesses
    if "." in target and " " not in target:
        try:
            webbrowser.open("https://" + target)
            _log("webbrowser.open", result="https://" + target)
            return f"Opening {target}."
        except Exception as e:
            _log("webbrowser.open", error=repr(e))

    # Apps
    app = APP_ALIASES.get(target, target)

    # 1) os.startfile if available
    try:
        if not app.startswith("ms-settings:"):
            os.startfile(app)  # type: ignore[attr-defined]
            _log("os.startfile", result=app)
            return f"Opening {target}."
    except Exception:
        pass

    # 2) subprocess.Popen shell=False (fast, reliable)
    try:
        if app.startswith("ms-settings:"):
            raise ValueError("use os.startfile for ms-settings")
        subprocess.Popen(app, shell=False)
        _log("subprocess.Popen(shell=False)", result=app)
        return f"Opening {target}."
    except Exception:
        pass

    # 3) subprocess.Popen shell=True fallback
    try:
        subprocess.Popen(app, shell=True)
        _log("subprocess.Popen(shell=True)", result=app)
        return f"Opening {target}."
    except Exception as e:
        _log("subprocess.Popen(shell=True)", error=repr(e))

    # 4) Final Windows start command
    try:
        subprocess.Popen(['start', '', app], shell=True)
        _log('start', result=app)
        return f"Opening {target}."
    except Exception as e:
        _log('start', error=repr(e))

    # 5) Last resort: google search
    try:
        webbrowser.open("https://www.google.com/search?q=" + target.replace(" ", "+"))
        _log("google_search_fallback", result=target)
        return f"I could not directly open {target}, so I searched it on Google."
    except Exception as e:
        _log("google_search_fallback", error=repr(e))
        return f"Could not open {target}."



def close_window(title_keyword: str = "") -> str:
    try:
        import pygetwindow as gw
        wins = gw.getAllWindows()
        keyword = (title_keyword or "").lower().strip()
        candidates = [w for w in wins if w.title and (not keyword or keyword in w.title.lower())]
        if not candidates:
            return "No matching window found."
        candidates[0].close()
        return f"Closed window: {candidates[0].title}"
    except Exception as e:
        return f"Could not close window: {e}"


def window_action(action: str, title_keyword: str = "") -> str:
    try:
        import pygetwindow as gw
        wins = gw.getAllWindows()
        keyword = (title_keyword or "").lower().strip()
        candidates = [w for w in wins if w.title and (not keyword or keyword in w.title.lower())]
        if not candidates:
            return "No matching window found."
        win = candidates[0]
        if action == "minimize":
            win.minimize()
        elif action == "maximize":
            win.maximize()
        elif action == "restore":
            win.restore()
        elif action == "activate":
            win.activate()
        else:
            return "Unknown window action."
        return f"{action.title()}d window: {win.title}"
    except Exception as e:
        return f"Window action failed: {e}"
