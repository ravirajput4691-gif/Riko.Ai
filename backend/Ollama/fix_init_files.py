"""Create missing __init__.py files for backend.Ollama package imports.

This script is intentionally idempotent.
"""

from __future__ import annotations

import pathlib


ROOT = pathlib.Path(__file__).resolve().parent

TARGETS = [
    ROOT,
    ROOT / "ai",
    ROOT / "api",
    ROOT / "config",
    ROOT / "utils",
    ROOT / "voice",
    ROOT / "ui_bridge",
]

for d in TARGETS:
    d.mkdir(parents=True, exist_ok=True)
    init_file = d / "__init__.py"
    if not init_file.exists():
        init_file.write_text("", encoding="utf-8")

print("__init__.py fix complete")

