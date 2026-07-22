"""backend/Ollama/main.py

Entrypoint for the Ollama-powered AI backend.

This service is implemented using FastAPI + WebSockets and is designed to be:
- Modular
- Streaming-capable
- Memory-aware (SQLite)
- Voice-ready (STT/TTS hooks; UI bridge only)

Integration note:
The existing project uses Eel (backend/command.py + backend/feature.py) for TTS + voice control.
This Ollama backend can be called by extending backend/command.py in the future.

To run:
  python -m backend.Ollama.main
or
  python backend/Ollama/main.py
or
  uvicorn backend.Ollama.api.server:app --reload

"""

try:
    # Works when executed via: python -m backend.Ollama.main
    from .api.server import app  # noqa: F401
except ImportError:
    # Works when executed via: python backend/Ollama/main.py
    import sys
    from pathlib import Path

    PROJECT_ROOT = Path(__file__).resolve().parents[2]
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))

    from backend.Ollama.api.server import app  # type: ignore  # noqa: F401


def main() -> None:
    # Uvicorn entrypoint is preferred; keep this function as a convenience.
    import uvicorn

    uvicorn.run(
        "backend.Ollama.api.server:app",
        host="127.0.0.1",
        port=8001,
        reload=False,
    )


if __name__ == "__main__":
    main()

