"""
app_paths.py — resolves where Riko's writable *user data* lives.

Why this exists
================
Running from source (`python main.py`), the project folder is writable, so
config, the database, logs, etc. can live right next to the code — that's
what Riko has always done.

Once Riko is packaged into a Windows installer, it normally lands in
C:\\Program Files\\Riko\\, which standard (non-admin) users cannot write to.
Writing a .env file, a SQLite DB, or a log there would silently fail or
force the app to demand admin rights just to answer a question. The fix
used by virtually every installed Windows app: keep the *program* in
Program Files, but keep *user data* in the user's own profile.

This module is the single place that decides where "writable Riko data"
lives, so every other module (settings, database, notes, action log,
TTS temp files) asks here instead of hardcoding a path relative to itself.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    """True once this code is running inside a PyInstaller-built .exe."""
    return bool(getattr(sys, "frozen", False))


def get_data_dir() -> Path:
    """Writable directory for Riko's user data (.env, database, logs, tmp_tts).

    - Installed (.exe):     %APPDATA%\\Riko  (e.g. C:\\Users\\you\\AppData\\Roaming\\Riko)
    - Running from source:  the project root — unchanged from Riko's original behaviour,
      so your existing .env / database keep working exactly as before.
    """
    if is_frozen():
        base = os.getenv("APPDATA") or os.path.expanduser("~")
        data_dir = Path(base) / "Riko"
    else:
        # backend/app_paths.py -> backend/.. -> project root
        data_dir = Path(__file__).resolve().parent.parent

    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_install_dir() -> Path:
    """Read-only directory Riko's own code/assets live in (bundled or source).

    Use this to locate frontend/ or other bundled assets — never write here,
    it may be inside Program Files.
    """
    if is_frozen():
        # PyInstaller (onedir): sys.executable is Riko.exe sitting in the dist folder.
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent
