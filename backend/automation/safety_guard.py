"""Riko safety guard.

Keeps powerful laptop-control actions controlled instead of giving the AI unrestricted access.
Existing features can call this module without changing their own behavior.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable, Dict, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parents[1]
LOG_DIR = BASE_DIR / "database"
LOG_DIR.mkdir(exist_ok=True)
ACTION_LOG = LOG_DIR / "riko_action_history.jsonl"

LOW = "low"
MEDIUM = "medium"
HIGH = "high"
BLOCKED = "blocked"

PENDING_ACTION: Optional["PendingAction"] = None

BLOCKED_TERMS = [
    "format ", "format c:", "cipher /w", "del /f /s /q c:", "rd /s /q c:",
    "remove-item -recurse -force c:\\", "disable windows defender", "net user administrator",
    "bcdedit", "diskpart", "reg delete hklm", "takeown /f c:\\windows",
]

HIGH_RISK_KEYWORDS = [
    "delete", "remove", "trash", "shutdown", "restart", "sleep", "hibernate",
    "run command", "powershell", "cmd", "terminal", "uninstall", "kill process",
    "send whatsapp", "send message", "send email", "move file", "rename file",
]

MEDIUM_RISK_KEYWORDS = [
    "close", "type", "paste", "copy", "click", "press", "download", "fill form",
    "change volume", "brightness", "wifi", "bluetooth",
]

@dataclass
class PendingAction:
    label: str
    risk: str
    created_at: float
    command: str
    action_key: str
    payload: dict


def log_action(command: str, action: str, status: str, details: str = "") -> None:
    record = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "command": command,
        "action": action,
        "status": status,
        "details": details,
    }
    try:
        with ACTION_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass


def classify_risk(command: str) -> str:
    q = (command or "").lower()
    if any(term in q for term in BLOCKED_TERMS):
        return BLOCKED
    if any(term in q for term in HIGH_RISK_KEYWORDS):
        return HIGH
    if any(term in q for term in MEDIUM_RISK_KEYWORDS):
        return MEDIUM
    return LOW


def is_confirmation(command: str) -> bool:
    q = (command or "").lower().strip()
    return q in {"yes", "confirm", "confirm it", "confirm action", "do it", "yes do it", "proceed"}


def is_cancel(command: str) -> bool:
    q = (command or "").lower().strip()
    return q in {"no", "cancel", "stop", "stop everything", "abort", "don't do it", "dont do it"}


def set_pending(label: str, risk: str, command: str, action_key: str, payload: dict) -> str:
    global PENDING_ACTION
    PENDING_ACTION = PendingAction(label=label, risk=risk, created_at=time.time(), command=command, action_key=action_key, payload=payload)
    log_action(command, action_key, "waiting_confirmation", label)
    return f"This is a {risk} risk action: {label}. Say 'confirm' to continue or 'cancel' to stop."


def pop_pending() -> Optional[PendingAction]:
    global PENDING_ACTION
    action = PENDING_ACTION
    PENDING_ACTION = None
    return action


def peek_pending() -> Optional[PendingAction]:
    """Check whether an action is waiting for confirmation, without consuming it."""
    return PENDING_ACTION


def clear_pending() -> str:
    global PENDING_ACTION
    PENDING_ACTION = None
    return "Cancelled. No action was performed."


def guard_or_pending(command: str, label: str, action_key: str, payload: dict, force_risk: Optional[str] = None) -> Tuple[bool, str]:
    """Return (allowed_now, message). High/medium actions require confirmation."""
    risk = force_risk or classify_risk(command)
    if risk == BLOCKED:
        log_action(command, action_key, "blocked", label)
        return False, "Blocked for safety. I cannot perform actions that may damage Windows, erase drives, or weaken security."
    if risk in {HIGH, MEDIUM}:
        return False, set_pending(label, risk, command, action_key, payload)
    return True, ""
