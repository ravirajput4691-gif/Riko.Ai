from __future__ import annotations

import os
import subprocess


def shutdown() -> str:
    os.system("shutdown /s /t 5")
    return "Shutdown started."


def restart() -> str:
    os.system("shutdown /r /t 5")
    return "Restart started."


def sleep() -> str:
    os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
    return "Sleep command sent."


def open_settings(section: str = "") -> str:
    uri = "ms-settings:" + (section or "")
    try:
        os.startfile(uri)  # type: ignore[attr-defined]
        return "Opening Windows Settings."
    except Exception as e:
        return f"Could not open settings: {e}"


def run_safe_command(command: str) -> str:
    # This function is intentionally conservative; safety_guard confirms before calling it.
    completed = subprocess.run(command, shell=True, text=True, capture_output=True, timeout=30)
    out = (completed.stdout or completed.stderr or "").strip()
    return out[:1500] if out else f"Command finished with code {completed.returncode}."
