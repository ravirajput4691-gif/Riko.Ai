from __future__ import annotations

import time

_LAST_NET = {"time": 0.0, "sent": 0, "recv": 0}


def get_system_stats() -> dict:
    try:
        import psutil
    except Exception as e:
        return {"ok": False, "error": f"psutil not installed: {e}"}

    # interval=None uses the delta since the last call — non-blocking.
    # This function is called every 2s from the HUD so the delta is accurate.
    cpu = psutil.cpu_percent(interval=None)
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    battery = None
    try:
        b = psutil.sensors_battery()
        if b:
            battery = {"percent": round(b.percent, 1), "plugged": bool(b.power_plugged)}
    except Exception:
        battery = None

    net_speed = {"upload_kbps": 0.0, "download_kbps": 0.0}
    try:
        now = time.time()
        net = psutil.net_io_counters()
        if _LAST_NET["time"]:
            dt = max(now - _LAST_NET["time"], 0.1)
            net_speed = {
                "upload_kbps": round((net.bytes_sent - _LAST_NET["sent"]) * 8 / 1024 / dt, 1),
                "download_kbps": round((net.bytes_recv - _LAST_NET["recv"]) * 8 / 1024 / dt, 1),
            }
        _LAST_NET.update({"time": now, "sent": net.bytes_sent, "recv": net.bytes_recv})
    except Exception:
        pass

    return {
        "ok": True,
        "cpu_percent": round(cpu, 1),
        "ram_percent": round(ram.percent, 1),
        "ram_used_gb": round(ram.used / (1024 ** 3), 2),
        "ram_total_gb": round(ram.total / (1024 ** 3), 2),
        "disk_percent": round(disk.percent, 1),
        "disk_used_gb": round(disk.used / (1024 ** 3), 2),
        "disk_total_gb": round(disk.total / (1024 ** 3), 2),
        "battery": battery,
        "network": net_speed,
        "process_count": len(psutil.pids()),
    }
