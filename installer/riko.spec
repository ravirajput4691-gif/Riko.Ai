# -*- mode: python ; coding: utf-8 -*-
"""
riko.spec — PyInstaller build spec for Riko.

Run this ON WINDOWS (PyInstaller cannot cross-compile a .exe from another OS):

    pip install pyinstaller
    pyinstaller installer\riko.spec --noconfirm

Output lands in dist\Riko\ as a folder (Riko.exe + all its dependencies).
This "onedir" layout — not a single-file .exe — is deliberate: Riko pulls in
eel, edge-tts, pyttsx3/pywin32, pygame, and several AI SDKs, and onedir
starts faster and is far easier to debug (missing-module errors show up
immediately in Riko\_internal\ instead of failing inside a temp-extraction
step). The Inno Setup script (installer/riko_setup.iss) wraps this folder
into a normal single-file installer for distribution, so end users still
only ever see one Riko-Setup.exe to download.

If the built Riko.exe crashes with "ModuleNotFoundError: X" the first time
you run it, add 'X' to hiddenimports below and rebuild — that's the normal
iteration loop for a dependency stack this size; it isn't something that
can be fully verified without running on real Windows.
"""

import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(SPEC), ".."))

# ─────────────────────────────────────────────────────────────
#  Hidden imports — packages PyInstaller's static analysis tends to miss
#  because they're loaded dynamically (drivers, plugins, lazy imports).
# ─────────────────────────────────────────────────────────────
hiddenimports = [
    # pyttsx3's Windows driver is loaded by string name at runtime.
    "pyttsx3.drivers",
    "pyttsx3.drivers.sapi5",

    # pywin32 bits used by pyttsx3 / window & process control.
    "win32com.client",
    "win32timezone",   # classic PyInstaller+pywin32 gotcha, must be explicit
    "win32gui",
    "win32con",
    "win32api",
    "win32process",
    "pythoncom",
    "pywintypes",

    # pyautogui's small helper deps.
    "pymsgbox",
    "pytweening",
    "pyscreeze",
    "mouseinfo",

    # send2trash's Windows backend.
    "send2trash.win",

    # AI SDKs occasionally need their submodules spelled out explicitly.
    *collect_submodules("groq"),
    *collect_submodules("google.generativeai"),
    *collect_submodules("openai"),
]

# ─────────────────────────────────────────────────────────────
#  Data files — non-.py files that must ship alongside the code.
# ─────────────────────────────────────────────────────────────
datas = [
    # certifi's CA bundle — without this, HTTPS calls (Groq/Gemini/OpenAI/
    # edge-tts) can fail inside a frozen build with SSL verification errors.
    *collect_data_files("certifi"),
]

# eel ships a small eel.js it injects into the page; must travel with the app.
datas += collect_data_files("eel", includes=["*.js"])

# SpeechRecognition bundles flac-win32.exe, used internally to transcode
# audio before sending it to the Google Web Speech API.
try:
    import speech_recognition as _sr
    _sr_dir = os.path.dirname(_sr.__file__)
    _flac = os.path.join(_sr_dir, "flac-win32.exe")
    if os.path.exists(_flac):
        datas.append((_flac, "speech_recognition"))
except Exception:
    pass


a = Analysis(
    [os.path.join(PROJECT_ROOT, "main.py")],
    pathex=[PROJECT_ROOT],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # The standalone local-Ollama FastAPI backend (backend/Ollama/main.py,
        # run separately via run_ollama_backend.bat) is not part of this
        # build — it isn't imported at module level by main.py, so excluding
        # it keeps the exe smaller. Remove these excludes if you later want
        # to bundle that service into the same installer.
        "fastapi",
        "uvicorn",
    ],
    noarchive=False,
    cipher=block_cipher,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Riko",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,   # windowed app — no black console window behind the UI
    icon=os.path.join(PROJECT_ROOT, "installer", "assets", "icon.ico"),
)

# frontend/ (HTML/CSS/JS/assets) travels alongside Riko.exe, unmodified,
# so eel.init() can find it via backend.app_paths.get_install_dir().
frontend_tree = Tree(
    os.path.join(PROJECT_ROOT, "frontend"),
    prefix="frontend",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    frontend_tree,
    strip=False,
    upx=False,
    name="Riko",
)
