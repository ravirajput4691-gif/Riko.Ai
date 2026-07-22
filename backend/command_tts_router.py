from __future__ import annotations

"""Central TTS routing (English vs Sarvam Hindi).

This module must NOT expose new eel endpoints.
"""

import re
from typing import Optional

from backend.Ollama.voice.text_to_speech import speak_text
from backend.Ollama.voice.sarvam_hindi_tts import is_hindi_or_hinglish, speak_hindi_sarvam


def speak_routed(answer_text: str, user_input: Optional[str] = None) -> None:
    """Speak answer_text using:
    - English (existing TTS) if user_input is English
    - Sarvam Hindi TTS if user_input is Hindi/Hinglish/Devanagari
      and fallback to English if Sarvam fails.

    Returns nothing; enqueues/speaks.
    """

    answer_text = (answer_text or "").strip()
    if not answer_text:
        return

    user_input = (user_input or "").strip()

    # If user_input clearly indicates Hindi/Hinglish/Devanagari => Sarvam.
    if user_input and is_hindi_or_hinglish(user_input):
        try:
            print("[TTSRouter] Hindi/Hinglish detected -> Sarvam Hindi TTS")
            ok = speak_hindi_sarvam(answer_text)
            if ok:
                return
            print("[TTSRouter] Sarvam failed, falling back to English TTS")
        except Exception as e:
            print("[TTSRouter] Sarvam exception, falling back to English TTS", repr(e))

    # Default: existing English behavior.
    speak_text(answer_text)

