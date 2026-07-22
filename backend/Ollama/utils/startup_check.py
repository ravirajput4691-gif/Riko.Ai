from __future__ import annotations

import socket
import subprocess
from typing import List

from .logger import get_logger


logger = get_logger()


def is_ollama_installed() -> bool:
    try:
        subprocess.run(["ollama", "--version"], capture_output=True, text=True, check=False)
        return True
    except Exception:
        return False


def is_ollama_service_running(host: str = "127.0.0.1", port: int = 11434, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def validate_startup() -> List[str]:
    """Return a list of problems detected. Empty list means ok."""
    problems: List[str] = []

    if not is_ollama_installed():
        problems.append("Ollama CLI not detected in PATH.")

    if not is_ollama_service_running():
        problems.append("Ollama service not reachable at 127.0.0.1:11434.")

    # Optional: attempt to start Ollama on some systems is intentionally omitted here
    # (platform-specific). The UI can instruct user to start Ollama.

    if problems:
        logger.warning("Ollama startup validation problems: %s", problems)
    else:
        logger.info("Ollama startup validation passed.")

    return problems

