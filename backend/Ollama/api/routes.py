from __future__ import annotations

import asyncio
import time
from typing import Any, Dict

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from ..ai.conversation_manager import ConversationManager
from ..ai.memory_manager import MemoryManager
from ..ai.model_manager import ModelManager
from ..ai.ollama_engine import OllamaEngine, OllamaEngineConfig
from ..config.settings import load_settings

from ..utils.logger import get_logger
from ..utils.startup_check import validate_startup


# --- validate_startup TTL cache (used by /chat only) ---
_validate_startup_cache_last_run: float | None = None
_validate_startup_cache_last_issues: list[str] | None = None
_VALIDATE_STARTUP_CACHE_TTL_SECONDS = 12.0


def _validate_startup_cached_for_chat() -> list[str]:
    """Return validate_startup() results, cached for a short TTL.

    This reduces per-request overhead for /chat.
    """
    global _validate_startup_cache_last_run, _validate_startup_cache_last_issues

    now = time.time()
    if (
        _validate_startup_cache_last_run is not None
        and _validate_startup_cache_last_issues is not None
        and (now - _validate_startup_cache_last_run) <= _VALIDATE_STARTUP_CACHE_TTL_SECONDS
    ):
        return _validate_startup_cache_last_issues

    issues = validate_startup()
    _validate_startup_cache_last_run = now
    _validate_startup_cache_last_issues = issues
    return issues


logger = get_logger()
router = APIRouter()


# --- Initialize core components (single shared pipeline) ---
from pathlib import Path

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"
SETTINGS = load_settings(models_json_path=str(CONFIG_DIR / "models.json"))
MEMORY = MemoryManager(sqlite_path=SETTINGS.sqlite_path)
CONV = ConversationManager(memory=MEMORY)
MODEL_MANAGER = ModelManager()

ENGINE = OllamaEngine(
    OllamaEngineConfig(settings=SETTINGS, conv=CONV, model_manager=MODEL_MANAGER)
)


class ChatRequest(BaseModel):
    conversation_id: str | None = None
    message: str
    model: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    streaming: bool = True


@router.get("/models")
def models() -> Dict[str, Any]:
    installed = MODEL_MANAGER.detect_installed_models()
    supported_installed = MODEL_MANAGER.list_supported_models()
    return {"installed": installed, "supported_installed": supported_installed}


@router.get("/memory")
def memory_list(limit: int = 50) -> Dict[str, Any]:
    return {"conversations": CONV.list_conversations(limit=limit)}


@router.post("/settings")
def set_settings(payload: Dict[str, Any]) -> Dict[str, Any]:
    return {"ok": True, "received": payload}


@router.get("/health")
def health() -> Dict[str, Any]:
    """Healthcheck for the FastAPI backend and underlying Ollama service."""

    issues = validate_startup()
    ok = len(issues) == 0

    # If Ollama is down, ModelManager detection can throw. Keep /health safe.
    installed_models: list[str] = []
    selected_model: str | None = None

    try:
        installed_models = MODEL_MANAGER.detect_installed_models()
        selected_model = ENGINE.cfg.model_manager.get_best_available_model(ENGINE.cfg.settings.model)
    except Exception:
        # Leave defaults; below we still attempt to detect running.
        selected_model = None

    model_installed = False
    try:
        if selected_model and selected_model != "__NO_OLLAMA_MODEL_FOUND__":
            model_installed = selected_model in installed_models
    except Exception:
        model_installed = False

    ollama_running = False
    ollama_error = None
    try:
        import ollama as _ollama

        _ollama.list()
        ollama_running = True
    except Exception as e:
        ollama_running = False
        ollama_error = repr(e)

    if not ollama_running:
        return {
            "ok": False,
            "ollama_running": False,
            "installed_models": [],
            "selected_model": None,
            "model_installed": False,
            "model_error": "Ollama is not running",
            "details": repr(ollama_error),
        }

    # Ollama is running here. Determine selected-model status/errors.
    if not selected_model or selected_model == "__NO_OLLAMA_MODEL_FOUND__":
        model_error = "No Ollama model found. Run: ollama pull llama3.2:3b"
    else:
        model_error = None

    return {
        "ok": ok,
        "issues": issues,
        "ollama_running": ollama_running,
        "installed_models": installed_models,
        "selected_model": selected_model,
        "model_installed": model_installed,
        "model_error": model_error,
        "details": None,
        "backend": {
            "host": "127.0.0.1",
            "port": 8001,
        },
    }


@router.post("/chat")
async def chat(req: ChatRequest) -> Dict[str, Any]:
    """Chat endpoint."""

    start_total = time.time()
    start_received = start_total
    prompt = (req.message or "").strip()

    prompt_len = len(prompt)

    # validate_startup() can shell out to `ollama --version` and open a raw
    # socket on a cache-miss; run it off the event loop so it can't stall
    # other requests while it does that I/O.
    issues = await asyncio.to_thread(_validate_startup_cached_for_chat)
    if issues:
        return {
            "ok": False,
            "error": "Ollama is not running",
            "issues": issues,
            "fix": "Start Ollama and the Riko Ollama backend, then try again.",
            "conversation_id": req.conversation_id,
        }

    # Validate Ollama is running and a model is selected.
    # get_best_available_model() can call ollama.list() on a cache-miss,
    # which is a blocking network call - keep it off the event loop too.
    selected_model = await asyncio.to_thread(
        ENGINE.cfg.model_manager.get_best_available_model,
        req.model or ENGINE.cfg.settings.model,
    )
    if selected_model == "__NO_OLLAMA_MODEL_FOUND__":
        return {
            "ok": False,
            "error": "No Ollama model found",
            "model": req.model or ENGINE.cfg.settings.model,
            "fix": "No Ollama model found. Run: ollama pull llama3.2:3b",
            "conversation_id": req.conversation_id,
        }

    logger.info("/chat received: len=%s conv_id=%s model=%s", prompt_len, req.conversation_id, selected_model)

    start_ai = time.time()
    try:
        result = await ENGINE.generate(
            conversation_id=req.conversation_id,
            user_input=prompt,
            model=selected_model,
            temperature=req.temperature,
            max_tokens=req.max_tokens,
            streaming=False,
        )
    except Exception as e:
        # Requirement: show real error in logs/terminal
        print("Ollama generation error:", repr(e))
        details = repr(e)

        # Keep model-missing messaging actionable
        msg = str(e)
        msg_lower = msg.lower()
        model_not_found = (
            ("model" in msg_lower and "not found" in msg_lower)
            or ("404" in msg_lower)
            or (selected_model in msg)
        )

        if model_not_found:
            elapsed_ai = time.time() - start_ai
            elapsed_total = time.time() - start_total
            logger.error(
                "/chat failed: model_not_found len=%s model=%s ai=%.2fs total=%.2fs",
                prompt_len,
                selected_model,
                elapsed_ai,
                elapsed_total,
            )
            return {
                "ok": False,
                "error": "Ollama model not found",
                "model": selected_model,
                "details": details,
                "fix": f"Run: ollama pull {selected_model}",
                "conversation_id": req.conversation_id,
            }

        elapsed_ai = time.time() - start_ai
        elapsed_total = time.time() - start_total
        logger.exception(
            "/chat failed len=%s model=%s ai=%.2fs total=%.2fs",
            prompt_len,
            selected_model,
            elapsed_ai,
            elapsed_total,
        )
        return {
            "ok": False,
            "error": "Ollama generation failed. Check terminal for details.",
            "details": details,
            "conversation_id": req.conversation_id,
        }

    elapsed_ai = time.time() - start_ai
    elapsed_total = time.time() - start_total

    logger.info(
        "/chat done len=%s ai=%.2fs total=%.2fs",
        prompt_len,
        elapsed_ai,
        elapsed_total,
    )

    return {"ok": True, **result}


@router.websocket("/stream")
async def stream_ws(ws: WebSocket) -> None:
    await ws.accept()

    try:
        while True:
            data = await ws.receive_json()
            req = ChatRequest(**data)

            await asyncio.to_thread(validate_startup)

            async for event in ENGINE.stream_generate(
                conversation_id=req.conversation_id,
                user_input=req.message,
                model=req.model,
                temperature=req.temperature,
                max_tokens=req.max_tokens,
            ):
                await ws.send_json(event)

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
    except Exception as e:
        logger.exception("Stream WS error: %s", e)
        try:
            await ws.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass

