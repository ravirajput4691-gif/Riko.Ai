"""sarvam_hindi_tts.py — Sarvam AI Hindi TTS for Riko

Implements language-based Hindi/Hinglish (Devanagari) speech using Sarvam's
Text-to-Speech REST API.

Key points:
- Never touches the existing English TTS module.
- Provides a synchronous `speak_hindi_sarvam(text) -> bool` that plays audio.
- Uses pygame mixer for playback, matching the existing English TTS approach.
"""

from __future__ import annotations

import base64
import os
import re
import tempfile
import time
import uuid
from typing import Optional

import requests
from dotenv import load_dotenv


_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
load_dotenv(dotenv_path=os.path.join(_PROJECT_ROOT, ".env"), override=False)


_SPEAKER_DEFAULT = os.getenv("SARVAM_TTS_SPEAKER", "shubh")
_MODEL_DEFAULT = os.getenv("SARVAM_TTS_MODEL", "bulbul:v3")
_LANGUAGE_DEFAULT = os.getenv("SARVAM_TTS_LANGUAGE", "hi-IN")


_SARVAM_API_KEY = (os.getenv("SARVAM_API_KEY", "") or "").strip()


def _has_devanagari(text: str) -> bool:
    if not text:
        return False
    # Any common Devanagari block characters.
    return bool(re.search(r"[\u0900-\u097F]", text))


def is_hindi_or_hinglish(text: str) -> bool:
    """Heuristic language detection.

    Returns True when:
    - Devanagari characters are present, OR
    - Common Hinglish/Hindi keywords appear.

    Keep simple and reliable (low false negatives).
    """

    t = (text or "").strip()
    if not t:
        return False

    if _has_devanagari(t):
        return True

    tl = t.lower()

    # Common Hinglish/Hindi words/phrases.
    keywords = {
        "kya",
        "kaise",
        "kaise ho",
        "batao",
        "bata",
        "karo",
        "kar do",
        "khol" ,
        "kholo",
        "band",
        "mausam",
        "aaj",
        "kal",
        "mujhe",
        "mere",
        "mera",
        "meri",
        "tum",
        "tumhe",
        "apna",
        "suno",
        "chalo",
        "nahi",
        "haan",
        "theek",
        "kahan",
        "kab",
        "kitna",
        "kyu",
        "kyun",
        "kaun",
        "naam",
        "samjhao",
        "hindi",
        "hindustani",
    }

    # Also treat "&" or punctuation-separated forms lightly.
    # Check whole-word-ish matches.
    for k in keywords:
        if k in tl:
            return True

    return False


def _build_payload(text: str) -> dict:
    return {
        "text": text,
        "target_language_code": _LANGUAGE_DEFAULT,
        "speaker": _SPEAKER_DEFAULT,
        "model": _MODEL_DEFAULT,
        "pace": 1.0,
        "speech_sample_rate": 24000,
        "output_audio_codec": "wav",
        "temperature": 0.6,
    }


def _safe_remove(path: str) -> None:
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def speak_hindi_sarvam(text: str) -> bool:
    """Speak using Sarvam Hindi TTS.

    Returns:
        True on success, False on any failure (missing key, API error,
        decoding/playback issues).
    """

    text = (text or "").strip()
    if not text:
        return False

    print("[SarvamTTS] Hindi TTS selected")

    if not _SARVAM_API_KEY:

        print("[SarvamTTS] Missing SARVAM_API_KEY")
        return False

    url = "https://api.sarvam.ai/text-to-speech"
    headers = {
        "api-subscription-key": _SARVAM_API_KEY,
        "Content-Type": "application/json",
    }

    payload = _build_payload(text)

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=60)
        if resp.status_code != 200:
            print(
                "[SarvamTTS] API request failed",
                {"status_code": resp.status_code, "text": (resp.text or "")[:300]},
            )
            return False
        data = resp.json() if resp.content else {}
    except Exception as e:
        print("[SarvamTTS] API request failed", repr(e))
        return False

    try:
        audios = data.get("audios") or []
        if not audios:
            print("[SarvamTTS] No audios in response")
            return False
        b64_audio = audios[0]
        if not b64_audio:
            print("[SarvamTTS] Empty base64 audio")
            return False

        audio_bytes = base64.b64decode(b64_audio)
    except Exception as e:
        print("[SarvamTTS] base64 decode failed", repr(e))
        return False

    tmp_dir = os.path.abspath(os.path.join(_PROJECT_ROOT, "..", "..", "tmp_tts"))
    os.makedirs(tmp_dir, exist_ok=True)

    out_path = os.path.join(tmp_dir, f"sarvam_{int(time.time())}_{uuid.uuid4().hex[:8]}.wav")

    try:
        with open(out_path, "wb") as f:
            f.write(audio_bytes)

        import pygame  # type: ignore

        # Initialize mixer safely.
        if not pygame.mixer.get_init():
            pygame.mixer.init()

        pygame.mixer.music.load(out_path)
        pygame.mixer.music.play()

        # Block until finished or interrupted by pygame state changes from stop_speaking.
        # We don't have direct stop hooks here; speak_text routing handles stop_speaking
        # by stopping pygame mixer music.
        while pygame.mixer.music.get_busy():
            time.sleep(0.05)

        print("[SarvamTTS] Audio played successfully")
        return True

    except Exception as e:
        print("[SarvamTTS] Playback failed", repr(e))
        return False

    finally:
        # Best-effort cleanup.
        _safe_remove(out_path)

