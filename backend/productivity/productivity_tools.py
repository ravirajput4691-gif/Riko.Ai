from __future__ import annotations

import json
import time
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "database"
DATA_DIR.mkdir(exist_ok=True)
NOTES_FILE = DATA_DIR / "riko_notes.jsonl"
TODO_FILE = DATA_DIR / "riko_todos.json"


def create_note(text: str) -> str:
    record = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "text": text}
    with NOTES_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return "Note saved."


def add_todo(text: str) -> str:
    todos = []
    if TODO_FILE.exists():
        try:
            todos = json.loads(TODO_FILE.read_text(encoding="utf-8"))
        except Exception:
            todos = []
    todos.append({"task": text, "done": False, "time": time.strftime("%Y-%m-%d %H:%M:%S")})
    TODO_FILE.write_text(json.dumps(todos, indent=2, ensure_ascii=False), encoding="utf-8")
    return "To-do added."


def list_todos() -> str:
    if not TODO_FILE.exists():
        return "No to-do items found."
    todos = json.loads(TODO_FILE.read_text(encoding="utf-8"))
    if not todos:
        return "No to-do items found."
    lines = [f"{i+1}. {'✓' if t.get('done') else '□'} {t.get('task')}" for i, t in enumerate(todos)]
    return "To-do list:\n" + "\n".join(lines)
