from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, AsyncGenerator, Dict, Optional

import ollama

from .context_builder import build_messages
from .conversation_manager import ConversationManager
from .model_manager import ModelManager
from ..config.prompts import get_system_prompt
from ..config.settings import Settings
from ..utils.logger import get_logger
from .streaming import stream_chat_tokens

logger = get_logger("riko-ollama-engine")


@dataclass
class OllamaEngineConfig:
    settings: Settings
    conv: ConversationManager
    model_manager: ModelManager


class OllamaEngine:
    """Unified Ollama engine.

    Chat box + mic must both route through this engine.
    """

    def __init__(self, cfg: OllamaEngineConfig) -> None:
        self.cfg = cfg

    def _choose_model(self, requested: str | None) -> str:
        chosen = requested or self.cfg.settings.model

        # Cache installed models to avoid repeated filesystem/ollama detection on every request.
        installed = self.cfg.model_manager.get_cached_installed_models()
        if installed is not None and chosen in installed:
            return chosen

        return self.cfg.model_manager.get_best_available_model(chosen)



    async def generate(
        self,
        *,
        conversation_id: str | None,
        user_input: str,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        streaming: bool = False,
        history_limit: int = 40,
    ) -> Dict[str, Any]:
        """Generate a response; supports non-streaming and returns full text."""

        conv_id = conversation_id
        if not conv_id:
            conv_id = self.cfg.conv.new_conversation_id()

        # SQLite I/O is normally fast, but on Windows real-time antivirus
        # scanning can add noticeable latency to every file write. Running
        # these on a thread keeps that off the event loop too.
        await asyncio.to_thread(self.cfg.conv.add_user, conv_id, user_input)

        history = await asyncio.to_thread(self.cfg.conv.get_history, conv_id, history_limit)
        system_prompt = get_system_prompt(self.cfg.settings.system_prompt)

        chosen_model = self._choose_model(model)

        # Fast defaults for voice assistant / general UI.
        temp = 0.6 if temperature is None else float(temperature)
        # Smaller default replies = faster latency.
        max_t = 80 if max_tokens is None else int(max_tokens)

        # Reduce context size to keep latency low.
        history_trimmed = history[:-1][-6:]

        messages = build_messages(system_prompt, history_trimmed, user_input)

        # generate timing logs
        start = asyncio.get_event_loop().time()
        try:
            # IMPORTANT: ollama.chat() is a blocking/synchronous network call.
            # Running it directly inside this async function would freeze the
            # entire FastAPI event loop (and every other request, including
            # /health) for the whole duration of generation. asyncio.to_thread
            # runs it on a worker thread instead, so the server stays responsive.
            # keep_alive keeps the model warm for subsequent calls.
            resp = await asyncio.to_thread(
                ollama.chat,
                model=chosen_model,
                messages=messages,
                keep_alive="30m",
                options={
                    "num_predict": max_t,
                    "temperature": temp,
                    "num_ctx": 2048,
                },
                stream=False,
            )


        except Exception as e:
            # Requirement: show real exception
            print("Ollama generation error:", repr(e))
            raise

        elapsed = asyncio.get_event_loop().time() - start
        print(f"Ollama response time: {elapsed:.2f}s")

        text = resp.get("message", {}).get("content", "") or ""
        if text.strip():
            await asyncio.to_thread(self.cfg.conv.add_assistant, conv_id, text)

        return {"conversation_id": conv_id, "message": text}

    async def stream_generate(
        self,
        *,
        conversation_id: str | None,
        user_input: str,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        history_limit: int = 40,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Stream response as dict events: start/delta/end."""

        conv_id = conversation_id
        if not conv_id:
            conv_id = self.cfg.conv.new_conversation_id()

        await asyncio.to_thread(self.cfg.conv.add_user, conv_id, user_input)

        history = await asyncio.to_thread(self.cfg.conv.get_history, conv_id, history_limit)
        system_prompt = get_system_prompt(self.cfg.settings.system_prompt)

        chosen_model = self._choose_model(model)
        temp = temperature if temperature is not None else self.cfg.settings.temperature
        max_t = max_tokens if max_tokens is not None else self.cfg.settings.max_tokens

        messages = build_messages(system_prompt, history[:-1], user_input)

        full = ""
        yield {"type": "start", "conversation_id": conv_id}

        async for delta in stream_chat_tokens(
            model=chosen_model,
            temperature=temp,
            max_tokens=max_t,
            messages=messages,
            system=self.cfg.settings.system_prompt,
        ):
            full += delta
            yield {"type": "delta", "conversation_id": conv_id, "text": delta}
            await asyncio.sleep(0)

        if full.strip():
            await asyncio.to_thread(self.cfg.conv.add_assistant, conv_id, full)

        yield {"type": "end", "conversation_id": conv_id, "text": full}

