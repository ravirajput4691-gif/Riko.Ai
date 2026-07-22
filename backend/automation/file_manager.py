from __future__ import annotations

import os
import shutil
from pathlib import Path

try:
    from send2trash import send2trash
except Exception:  # pragma: no cover
    send2trash = None


def desktop_path() -> Path:
    return Path.home() / "Desktop"


def resolve_user_path(raw: str) -> Path:
    text = (raw or "").strip().strip('"')
    if not text:
        return desktop_path()
    lower = text.lower()
    if lower.startswith("desktop"):
        rest = text.split(" ", 1)[1] if " " in text else ""
        return desktop_path() / rest
    return Path(os.path.expandvars(os.path.expanduser(text)))


def create_folder(name: str, base: str = "desktop") -> str:
    base_path = desktop_path() if base.lower() == "desktop" else resolve_user_path(base)
    path = base_path / (name or "New Folder")
    path.mkdir(parents=True, exist_ok=True)
    return f"Folder created: {path}"


def create_file(name: str, content: str = "", base: str = "desktop") -> str:
    base_path = desktop_path() if base.lower() == "desktop" else resolve_user_path(base)
    path = base_path / (name or "riko_note.txt")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content or "", encoding="utf-8")
    return f"File created: {path}"


def delete_path(path_text: str) -> str:
    path = resolve_user_path(path_text)
    if not path.exists():
        return f"Path not found: {path}"
    if send2trash:
        send2trash(str(path))
        return f"Moved to Recycle Bin: {path}"
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink()
    return f"Deleted: {path}"


def rename_path(old_text: str, new_name: str) -> str:
    old = resolve_user_path(old_text)
    if not old.exists():
        return f"Path not found: {old}"
    new = old.with_name(new_name)
    old.rename(new)
    return f"Renamed to: {new}"


def move_path(src_text: str, dest_text: str) -> str:
    src = resolve_user_path(src_text)
    dest = resolve_user_path(dest_text)
    if not src.exists():
        return f"Source not found: {src}"
    dest.mkdir(parents=True, exist_ok=True) if dest.suffix == "" else dest.parent.mkdir(parents=True, exist_ok=True)
    final = shutil.move(str(src), str(dest))
    return f"Moved to: {final}"


def copy_path(src_text: str, dest_text: str) -> str:
    src = resolve_user_path(src_text)
    dest = resolve_user_path(dest_text)
    if not src.exists():
        return f"Source not found: {src}"
    if src.is_dir():
        final = shutil.copytree(str(src), str(dest), dirs_exist_ok=True)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        final = shutil.copy2(str(src), str(dest))
    return f"Copied to: {final}"


def search_file(name: str, root: str = "", max_depth: int = 6, time_budget_seconds: float = 8.0) -> str:
    """Search for files/folders by name under `root` (default: home folder).

    Bounded so it can never hang the UI:
    - skips known huge/irrelevant folders (AppData, OneDrive cache, node_modules, .git, venvs)
    - stops descending past `max_depth` levels
    - gives up after `time_budget_seconds` even if nothing was found yet
    """
    import time as _time

    start = resolve_user_path(root) if root else Path.home()
    start_depth = len(start.parts)
    matches = []
    needle = (name or "").lower()

    skip_dirs = {
        "appdata", "node_modules", ".git", "envriko", "envriko".lower(),
        ".venv", "venv", "__pycache__", "onedrive", "$recycle.bin",
        "windows", "program files", "program files (x86)",
    }

    deadline = _time.time() + time_budget_seconds

    for dirpath, dirnames, filenames in os.walk(start):
        if _time.time() > deadline:
            note = "\n(stopped early - search was taking too long)" if not matches else ""
            return ("Found:\n" + "\n".join(matches) + note) if matches else (
                "No matching files found in time. Try a more specific folder."
            )

        depth = len(Path(dirpath).parts) - start_depth
        if depth >= max_depth:
            dirnames[:] = []
            continue

        dirnames[:] = [d for d in dirnames if d.lower() not in skip_dirs]

        for item in filenames + dirnames:
            if needle in item.lower():
                matches.append(str(Path(dirpath) / item))
                if len(matches) >= 10:
                    return "Found:\n" + "\n".join(matches)

    return "Found:\n" + "\n".join(matches) if matches else "No matching files found."
