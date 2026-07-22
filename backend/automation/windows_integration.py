from __future__ import annotations

import subprocess


def list_running_processes(limit: int = 15) -> str:
    try:
        import psutil
        items = []
        for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
            info = p.info
            items.append((info.get("memory_percent") or 0, info))
        items.sort(reverse=True, key=lambda x: x[0])
        lines = [f"{i['pid']} - {i['name']} - RAM {i.get('memory_percent', 0):.1f}%" for _, i in items[:limit]]
        return "Top processes:\n" + "\n".join(lines)
    except Exception as e:
        return f"Could not read processes: {e}"


def run_powershell(command: str) -> str:
    completed = subprocess.run(["powershell", "-NoProfile", "-Command", command], text=True, capture_output=True, timeout=30)
    out = (completed.stdout or completed.stderr or "").strip()
    return out[:1500] if out else f"PowerShell finished with code {completed.returncode}."
