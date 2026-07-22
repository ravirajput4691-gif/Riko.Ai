from __future__ import annotations

"""System monitoring utilities for the Riko frontend.

This module is intentionally defensive:
- If a sensor/API is not available (e.g., battery on desktop), it returns a safe shape.
- It never crashes the UI polling loop.

Front-end integration (Eel):
    @eel.expose
    def get_system_stats():
        from backend.monitoring.system_monitor import get_system_stats
        return get_system_stats()

Then call from JS every ~1s and render the returned JSON.
"""

from dataclasses import dataclass
import os
import platform
import shutil
from typing import Any, Dict, List, Optional


def _safe_int(x: Any) -> Optional[int]:
    try:
        return int(x)
    except Exception:
        return None


def _bytes_to_human(num_bytes: float) -> str:
    """Return human readable bytes with binary units."""
    try:
        units = ["B", "KB", "MB", "GB", "TB", "PB"]
        i = 0
        n = float(num_bytes)
        while n >= 1024 and i < len(units) - 1:
            n /= 1024.0
            i += 1
        # Show one decimal for non-integers to look nicer in HUD
        if i == 0:
            return f"{int(n)} {units[i]}"
        return f"{n:.1f} {units[i]}"
    except Exception:
        return "N/A"


def _format_frequency_mhz(mhz: Optional[float]) -> Optional[str]:
    if mhz is None:
        return None
    try:
        return f"{int(round(mhz))} MHz"
    except Exception:
        return str(mhz)


def get_system_stats() -> Dict[str, Any]:
    """Return monitoring JSON for the UI.

    Shape (best-effort):
    {
      "cpu": {"percent": 35, "cores": 8, "frequency": "2400 MHz"},
      "memory": {"total": "16 GB", ...},
      "battery": {"available": false} OR {"percent": 76, "plugged": true, ...},
      "disk": {"total": ..., "used": ..., "free": ..., "percent": 55},
      "network": {"connected": true, "upload_speed": "0.5 MB/s", "download_speed": "2.3 MB/s", "ip": "x.x.x.x"},
      "processes": [{"name": "chrome.exe", "cpu": 12, "memory": 450}, ...],
      "ai_status": {"state": "Idle", ...},
      "safety": {"safe_mode": true, "emergency_stop": false, ...}
    }

    Notes:
    - AI/safety fields are currently placeholders and are safe for UI.
    - Some metrics (GPU/temps) are not included because requirement says: do not crash if not supported.
    """

    try:
        import psutil # type: ignore
    except Exception:
        # Minimal safe response for the UI
        return {
            "ok": False,
            "error": "psutil not installed",
            "battery": {"available": False},
        }

    # ---------- CPU ----------
    # interval=None reuses the delta since the last call instead of blocking
    # for 0.1s every single poll - this function gets called every 1-2s from
    # the HUD, so the previous call's timestamp is recent enough to be accurate.
    cpu_percent = psutil.cpu_percent(interval=None)
    cores = psutil.cpu_count(logical=True) or 0

    freq_label = None
    try:
        freq = psutil.cpu_freq()
        if freq and getattr(freq, "current", None) is not None:
            freq_label = _format_frequency_mhz(float(freq.current))
    except Exception:
        freq_label = None

    cpu = {
        "percent": round(cpu_percent, 1),
        "cores": int(cores),
        "frequency": freq_label or "Unknown",
    }

    # ---------- Memory ----------
    vm = psutil.virtual_memory()
    memory = {
        "total": _bytes_to_human(vm.total),
        "used": _bytes_to_human(vm.used),
        "available": _bytes_to_human(vm.available),
        "percent": round(vm.percent, 1),
    }

    # ---------- Battery ----------
    battery: Dict[str, Any] = {"available": False}
    try:
        b = psutil.sensors_battery()
        if b:
            battery = {
                "available": True,
                "percent": round(float(b.percent), 1),
                "plugged": bool(getattr(b, "power_plugged", False)),
                "status": "Charging" if bool(getattr(b, "power_plugged", False)) else "On Battery",
                "time_left": "Calculating",
            }
            # Estimated time left may be -1 or None
            try:
                secs = getattr(b, "secsleft", None)
                if secs is not None and secs > 0:
                    # Convert seconds to hh:mm
                    hh = secs // 3600
                    mm = (secs % 3600) // 60
                    battery["time_left"] = f"{int(hh)}h {int(mm)}m"
            except Exception:
                pass
    except Exception:
        # Keep available:false
        battery = {"available": False}

    # ---------- Disk (Windows focus: C:\) ----------
    disk_total = disk_used = disk_free = 0
    disk_percent = 0.0
    disk_path = "C:\\" if os.name == "nt" else "/"

    # If C:\ doesn't exist, fall back gracefully.
    if os.name == "nt" and not os.path.exists(disk_path):
        disk_path = os.path.abspath(os.sep)

    try:
        du = psutil.disk_usage(disk_path)
        disk_total, disk_used, disk_free, disk_percent = du.total, du.used, du.free, du.percent
    except Exception:
        disk_path = "N/A"

    disk = {
        "path": disk_path,
        "total": _bytes_to_human(disk_total),
        "used": _bytes_to_human(disk_used),
        "free": _bytes_to_human(disk_free),
        "percent": round(float(disk_percent), 1),
    }

    # ---------- Network ----------
    connected = False
    ip = None
    upload_human = "0.0 MB/s"
    download_human = "0.0 MB/s"

    # Speed calculation requires deltas; keep it simple by using psutil.net_io_counters and local cache.
    # Use a module-level cache stored on the function attribute.
    if not hasattr(get_system_stats, "_last_net"):
        get_system_stats._last_net = {"time": None, "sent": None, "recv": None}  # type: ignore[attr-defined]

    _cache = get_system_stats._last_net  # type: ignore[attr-defined]

    try:
        # Connectivity check (best-effort): try to resolve default gateway/route.
        # We avoid external network calls; instead use psutil to infer.
        conns = psutil.net_if_stats()
        # If any interface is up, mark as connected.
        connected = any(getattr(st, "isup", False) for st in conns.values())

        # IP (best-effort): pick first non-loopback IPv4
        try:
            for ifname, addrs in psutil.net_if_addrs().items():
                for addr in addrs:
                    if getattr(addr, "family", None) and str(addr.family).lower().endswith("addressfamily.inet"):
                        # psutil uses socket.AddressFamily; string match is defensive.
                        ip_val = getattr(addr, "address", None)
                        if ip_val and ip_val != "127.0.0.1":
                            ip = ip_val
                            break
                if ip:
                    break
        except Exception:
            pass

        net = psutil.net_io_counters()
        now = psutil.time.time() if hasattr(psutil, "time") else None
    except Exception:
        net = None

    # compute speed
    try:
        import time as _time
        now = _time.time()
        net = psutil.net_io_counters()
        if _cache["time"] is not None and _cache["sent"] is not None and _cache["recv"] is not None:
            dt = max(now - float(_cache["time"]), 0.1)
            up_bps = max(net.bytes_sent - int(_cache["sent"]), 0) / dt
            down_bps = max(net.bytes_recv - int(_cache["recv"]), 0) / dt

            upload_human = _bytes_to_human(up_bps) + "/s" if not upload_human.endswith("/s") else upload_human
            download_human = _bytes_to_human(down_bps) + "/s" if not download_human.endswith("/s") else download_human

        _cache.update({"time": now, "sent": net.bytes_sent, "recv": net.bytes_recv})
    except Exception:
        pass

    network = {
        "connected": bool(connected),
        "ip": ip or "",
        "upload_speed": upload_human,
        "download_speed": download_human,
    }

    # ---------- Processes (top 5 by CPU, refreshed every few seconds) ----------
    # This used to do two full psutil.process_iter() passes over every running
    # process *every second* (once to prime cpu_percent, once to read it, plus
    # a memory_info() syscall per process) just to feed a decorative HUD list.
    # On a normal Windows machine with 200+ processes that's 400+ extra
    # syscalls a second competing with real chat requests for CPU/thread time.
    # We now keep a small cached Process list and only do the expensive scan
    # every few seconds, reusing the previous result in between.
    PROCESS_REFRESH_SECONDS = 4.0

    if not hasattr(get_system_stats, "_proc_cache"):
        get_system_stats._proc_cache = {"time": 0.0, "processes": [], "tracked": []}  # type: ignore[attr-defined]

    proc_cache = get_system_stats._proc_cache  # type: ignore[attr-defined]
    processes: List[Dict[str, Any]] = proc_cache["processes"]

    try:
        import time as _time

        now_p = _time.time()
        if now_p - proc_cache["time"] >= PROCESS_REFRESH_SECONDS or not proc_cache["tracked"]:
            # Re-discover the process list (cheap: no per-process syscalls yet).
            tracked = list(psutil.process_iter(attrs=["pid", "name"]))
            # Prime cpu_percent() for each (non-blocking - just resets the counter).
            for p in tracked:
                try:
                    p.cpu_percent(interval=None)
                except Exception:
                    pass
            proc_cache["tracked"] = tracked
            proc_cache["time"] = now_p
            # First call after (re)discovery has no delta yet to measure CPU
            # against, so keep showing the previous list this one cycle.
        else:
            candidates = []
            for p in proc_cache["tracked"]:
                try:
                    cpu_p = p.cpu_percent(interval=None)
                    name = p.info.get("name") or "unknown"
                    candidates.append((cpu_p, name, p))
                except Exception:
                    continue

            candidates.sort(key=lambda t: t[0], reverse=True)
            top = candidates[:5]

            # Only the top few pay the extra memory_info() syscall cost.
            new_processes = []
            for cpu_p, name, p in top:
                try:
                    mem_mb = p.memory_info().rss / (1024 ** 2)
                except Exception:
                    mem_mb = 0.0
                new_processes.append({"name": name, "cpu": round(cpu_p, 1), "memory": round(mem_mb, 1)})

            proc_cache["processes"] = new_processes
            processes = new_processes
    except Exception:
        processes = proc_cache.get("processes", [])

    # ---------- AI Status + Safety (placeholders until wired to backend events) ----------
    ai_status = {
        "state": "Idle",
        "wake_word": "Inactive",
        "last_command": "",
        "last_action": "",
    }

    safety = {
        "safe_mode": True,
        "pending_confirmation": False,
        "emergency_stop": False,
        "dangerous_command_blocked_count": 0,
    }

    return {
        "ok": True,
        "cpu": cpu,
        "memory": memory,
        "battery": battery,
        "disk": disk,
        "network": network,
        "processes": processes,
        "ai_status": ai_status,
        "safety": safety,
    }

