from __future__ import annotations

import os
import base64
import re
from typing import Optional

from dotenv import load_dotenv

import requests

load_dotenv()


_TIMEOUT = 60


def _get_env(name: str) -> str:
    v = (os.getenv(name, "") or "").strip()
    return v


def _strip_data_url_prefix(b64: str) -> str:
    if not b64:
        return ""
    b64 = b64.strip()
    # Accept either raw base64 or a data URL.
    m = re.match(r"^data:image\/\w+;base64,(.*)$", b64, flags=re.IGNORECASE)
    return (m.group(1) if m else b64)


def _ensure_max_base64_size(b64: str, max_bytes: int = 4 * 1024 * 1024) -> str:
    """Hard safety: if base64 is too large, truncate to fit approximately.

    NOTE: UI should already compress. This is a last-resort guard to avoid
    sending huge payloads.
    """
    if not b64:
        return b64

    # base64 expands by ~4/3; approximate bytes.
    approx_bytes = (len(b64) * 3) / 4
    if approx_bytes <= max_bytes:
        return b64

    # Trim characters so that approx bytes <= max_bytes
    target_len = int((max_bytes * 4) / 3)
    return b64[:target_len]


def analyze_image_with_groq(image_base64: str, prompt: str) -> str:
    """Analyze an uploaded image using Groq vision-capable model.

    image_base64: base64 string without the data URL prefix.
    prompt: user prompt.
    """

    api_key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv(
        "GROQ_VISION_MODEL",
        "meta-llama/llama-4-scout-17b-16e-instruct",
    ).strip() or "meta-llama/llama-4-scout-17b-16e-instruct"

    print("[VISION_MODEL]", model)
    print("[GROQ_API_KEY_FOUND]", bool(api_key))

    if not api_key:
        return "Groq API key is missing. Set GROQ_API_KEY in your .env."


    b64 = _strip_data_url_prefix(image_base64)
    b64 = _ensure_max_base64_size(b64)
    if not b64:
        return "No image data received. Please attach an image and try again."

    data_url = f"data:image/jpeg;base64,{b64}"

    # Vision prompt: keep it deterministic and cover description/OCR/document understanding.
    user_prompt = (prompt or "").strip() or "What is in this image?"
    system_prompt = (
        "You are Riko, an AI assistant. "
        "You must answer based only on the provided image. "
        "If the user asks for OCR/text reading, extract the visible text. "
        "If the user asks about a screenshot or document, describe key elements clearly. "
        "Be concise and helpful. Reply in English."
    )

    # Groq OpenAI-compatible vision endpoint.
    url = "https://api.groq.com/openai/v1/chat/completions"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }



    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": user_prompt,
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": data_url
                        },
                    },
                ],
            },
        ],
        "temperature": 0.2,
        "max_tokens": 800,
    }

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=_TIMEOUT)
        resp.raise_for_status()
        data = resp.json() or {}

        # OpenAI-style response
        choices = data.get("choices") or []
        if not choices:
            return "Groq returned an empty response."

        msg = choices[0].get("message") or {}
        content = msg.get("content")
        if not content:
            return "Groq returned no text answer."
        return str(content).strip()

    except requests.exceptions.RequestException as e:
        return f"Could not reach Groq vision API: {e}"
    except Exception as e:
        return f"Groq vision analysis failed: {e}"

