from __future__ import annotations

import re
from typing import Literal

Lang = Literal["en", "hi"]


def detect_lang(text: str | None) -> Lang:
    """Heuristic language detection.

    Default is EN. Returns HI only when Hindi/Hinglish is clearly detected.
    """
    t = (text or "").strip()
    if not t:
        return "en"

    # Devanagari
    if any("\u0900" <= ch <= "\u097F" for ch in t):
        return "hi"

    tl = t.lower()

    # Common Hinglish/Hindi tokens (word-boundary-ish via substring in lowercased text)
    hinglish_tokens = [
        " kya ",
        "kaise",
        "kaisa",
        "kaisi",
        "mujhe",
        "mere",
        "mera",
        "meri",
        "tumhe",
        "tum ",
        " tum",
        "aap ",
        "batao",
        "bata ",
        "karo",
        "nahi",
        "kyu",
        "kyun",
        "hai",
        "ho",
        "hoga",
        "chahiye",
        "samjhao",
        "suno",
        "aaj",
        "kal",
        "mausam",
        "band",
        "hindustani",
    ]

    for tok in hinglish_tokens:
        if tok in tl:
            return "hi"

    # Also catch common Devanagari-less Hindi abbreviations.
    # Keep conservative to avoid false HI for English.
    if re.search(r"\b(kyun|kyu|kaise|kahan|kab|kaun|naam)\b", tl):
        return "hi"

    return "en"

