"""
text_to_speech.py — Riko TTS (English only)

ARCHITECTURE
════════════
Layer 1 — Microsoft Edge Neural TTS via `edge-tts` (pip install edge-tts)
    • Default voice: en-IN-NeerjaNeural (Indian English female, natural/expressive)
    • Override via RIKO_ENGLISH_VOICE in your .env, e.g. en-US-AriaNeural, en-GB-SoniaNeural
    • Free; uses Microsoft's Azure Neural TTS endpoint via Edge. Requires internet.

Layer 2 — pyttsx3  (fully offline backup, used only if edge-tts is unavailable
    or the network request fails — e.g. no internet connection)

Everything is spoken in English. There is no language detection and no
Hindi voice — this file used to also drive a Hindi voice via gTTS; both
have been removed so Riko always answers in English regardless of how the
question was phrased.

THREADING NOTE (kept from the original fix)
═════════════════════════════════════════════
pyttsx3 uses Windows SAPI via COM. COM objects must stay on the exact thread
they were created on. Eel creates a new thread per WebSocket call, so calling
pyttsx3 directly from an Eel handler breaks silently. All speech happens on
one dedicated background worker thread instead.
"""
from __future__ import annotations

import asyncio
import os
import queue
import threading
import time
import uuid

# ─────────────────────────────────────────────────────────────
#  Configuration — override in .env
# ─────────────────────────────────────────────────────────────
_ENGLISH_VOICE = os.getenv("RIKO_ENGLISH_VOICE", "en-IN-NeerjaNeural")

_TMP_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..", "tmp_tts")
)

# ─────────────────────────────────────────────────────────────
#  Worker state
# ─────────────────────────────────────────────────────────────
# Queue items are text strings; None = shutdown sentinel.
_tts_queue: "queue.Queue[str | None]" = queue.Queue()
_tts_thread: threading.Thread | None = None
_tts_lock = threading.Lock()
_interrupted = threading.Event()


# ─────────────────────────────────────────────────────────────
#  Layer 1 — Microsoft Edge Neural TTS  (best quality, needs internet)
# ─────────────────────────────────────────────────────────────
def _speak_edge_tts(text: str, voice: str) -> bool:
    """Generate audio with edge-tts and play via pygame.

    edge-tts is async; asyncio.run() creates a fresh event loop on this
    worker thread so it never interferes with Eel's main loop.
    """
    try:
        import edge_tts      # type: ignore
        import pygame        # type: ignore
    except ImportError as e:
        print(f"[TTS] edge-tts/pygame not installed: {e}")
        return False

    os.makedirs(_TMP_DIR, exist_ok=True)
    fname = os.path.join(_TMP_DIR, f"riko_{int(time.time())}_{uuid.uuid4().hex[:8]}.mp3")

    try:
        async def _gen() -> None:
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(fname)
        asyncio.run(_gen())
    except Exception as e:
        print(f"[TTS] edge-tts generation failed: {e}")
        return False

    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        pygame.mixer.music.load(fname)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            if _interrupted.is_set():
                pygame.mixer.music.stop()
                break
            time.sleep(0.05)
        return True
    except Exception as e:
        print(f"[TTS] pygame playback failed: {e}")
        return False
    finally:
        # pygame keeps the file handle open briefly after stop(); retry-delete.
        for _ in range(6):
            try:
                if os.path.exists(fname):
                    os.remove(fname)
                break
            except OSError:
                time.sleep(0.1)


# ─────────────────────────────────────────────────────────────
#  Layer 2 — pyttsx3  (offline backup, COM-safe on this thread)
# ─────────────────────────────────────────────────────────────
def _speak_pyttsx3(text: str) -> bool:
    """Must only ever be called from _tts_worker_main() for COM thread safety."""
    try:
        import pyttsx3  # type: ignore
    except ImportError:
        return False
    try:
        engine = pyttsx3.init()
        engine.setProperty("rate", 170)
        try:
            # Required: select a male voice when available.
            voices = engine.getProperty("voices") or []

            def _is_male(v) -> bool:
                name = (getattr(v, "name", "") or "").lower()
                vid = (getattr(v, "id", "") or "").lower()
                return "male" in name or "male" in vid

            def _is_preferred_male(v) -> bool:
                name = (getattr(v, "name", "") or "").lower()
                vid = (getattr(v, "id", "") or "").lower()
                return (
                    "microsoft david" in name
                    or "microsoft david" in vid
                    or "microsoft mark" in name
                    or "microsoft mark" in vid
                )

            selected_voice_id = None
            selected_voice_name = None

            # Prefer explicit Microsoft David/Mark.
            for v in voices:
                if _is_preferred_male(v):
                    selected_voice_id = v.id
                    selected_voice_name = getattr(v, "name", None)
                    break

            # Then any voice tagged male.
            if selected_voice_id is None:
                for v in voices:
                    if _is_male(v):
                        selected_voice_id = v.id
                        selected_voice_name = getattr(v, "name", None)
                        break

            # Fallback to default voice (no override).
            if selected_voice_id is not None:
                engine.setProperty("voice", selected_voice_id)
                selected_voice_name = selected_voice_name or selected_voice_id
            else:
                print("[TTS] WARNING: No male voice found; keeping default voice")

            # Required debug print
            print("[TTS_VOICE_SELECTED]", selected_voice_name)

        except Exception:
            # Keep existing behavior if voice enumeration fails.
            pass

        try:
            engine.setProperty("volume", 1.0)
        except Exception:
            pass

        engine.say(text)
        engine.runAndWait()
        engine.stop()
        return True
    except Exception as e:
        print(f"[TTS] pyttsx3 error: {e}")
        return False


# ─────────────────────────────────────────────────────────────
#  Worker thread — owns all TTS playback exclusively
# ─────────────────────────────────────────────────────────────
def _tts_worker_main() -> None:
    while True:
        item = _tts_queue.get()
        if item is None:
            _tts_queue.task_done()
            break

        text = item

        if _interrupted.is_set():
            _tts_queue.task_done()
            continue

        try:
            ok = _speak_edge_tts(text, _ENGLISH_VOICE)
            if not ok:
                print("[TTS] edge-tts unavailable/failed, falling back to offline pyttsx3...")
                _speak_pyttsx3(text)
        except Exception as e:
            print(f"[TTS] Worker error: {e}")
        finally:
            _tts_queue.task_done()


def _ensure_worker() -> None:
    global _tts_thread
    with _tts_lock:
        if _tts_thread is None or not _tts_thread.is_alive():
            _tts_thread = threading.Thread(
                target=_tts_worker_main, name="riko-tts-worker", daemon=True
            )
            _tts_thread.start()


# ─────────────────────────────────────────────────────────────
#  Public API
# ─────────────────────────────────────────────────────────────
def speak_text(text: str, lang: str | None = None) -> None:
    """Queue text for TTS. Returns instantly (non-blocking).

    - lang='hi' => Sarvam Hindi TTS (synchronous playback, best-effort)
    - otherwise => existing English TTS worker (edge-tts/mp3 -> pygame, fallback pyttsx3)

    This keeps the existing English behavior unchanged unless `lang` explicitly requests Hindi.
    """
    text = (text or "").strip()
    if not text:
        return

    print(f"[TTS] lang: {lang}")

    if (lang or "").lower() == "hi":
        try:
            print("[TTS] provider: Sarvam Hindi TTS")
            from backend.Ollama.voice.sarvam_hindi_tts import speak_hindi_sarvam

            ok = speak_hindi_sarvam(text)
            if not ok:
                print("[TTS ERROR] Sarvam failed; falling back to English/default TTS")
            return
        except Exception as e:
            print("[TTS ERROR] Sarvam failed:", repr(e))
            print("[TTS FALLBACK] English/default TTS used only because Sarvam failed")

    # Default: existing English behavior
    print("[TTS] provider: English/default TTS")
    print(f"Riko says: {text}")
    _ensure_worker()
    _tts_queue.put(text)



def stop_speaking() -> None:
    """Stop current speech and discard pending utterances."""
    _interrupted.set()
    try:
        import pygame  # type: ignore
        if pygame.mixer.get_init() and pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()
    except Exception:
        pass
    drained = 0
    while True:
        try:
            _tts_queue.get_nowait()
            _tts_queue.task_done()
            drained += 1
        except queue.Empty:
            break
    if drained:
        print(f"[TTS] Drained {drained} pending utterance(s)")
    _interrupted.clear()
