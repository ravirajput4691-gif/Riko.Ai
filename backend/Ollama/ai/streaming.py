from __future__ import annotations

import asyncio
import json
import threading
from typing import AsyncGenerator, Dict, Iterable, Optional

import ollama


_SENTINEL = object()


async def stream_chat_tokens(
    *,
    model: str,
    temperature: float,
    max_tokens: int,
    messages: list[dict[str, str]],
    system: str | None = None,
) -> AsyncGenerator[str, None]:
    """Stream tokens from Ollama.

    Yields incremental text chunks (string deltas).

    ollama.chat(..., stream=True) returns a *synchronous* iterator: each
    `next()` on it blocks on network I/O. Iterating it directly inside this
    async generator would freeze the whole FastAPI event loop between
    chunks. Instead we run the blocking iteration on a worker thread and
    hand chunks back to the event loop through a thread-safe queue, so other
    requests keep being served while a response streams.
    """

    loop = asyncio.get_event_loop()
    q: "asyncio.Queue[object]" = asyncio.Queue()

    def _produce() -> None:
        try:
            resp_iter = ollama.chat(
                model=model,
                messages=messages,
                options={"temperature": temperature, "num_predict": max_tokens},
                stream=True,
            )
            for chunk in resp_iter:
                content = ""
                try:
                    content = chunk.get("message", {}).get("content", "") or ""
                except Exception:
                    content = ""
                if content:
                    loop.call_soon_threadsafe(q.put_nowait, content)
        except Exception as e:
            loop.call_soon_threadsafe(q.put_nowait, e)
        finally:
            loop.call_soon_threadsafe(q.put_nowait, _SENTINEL)

    threading.Thread(target=_produce, daemon=True).start()

    while True:
        item = await q.get()
        if item is _SENTINEL:
            break
        if isinstance(item, Exception):
            raise item
        yield item


