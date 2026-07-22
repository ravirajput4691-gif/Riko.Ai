from __future__ import annotations

import os
import time

import speech_recognition as sr


def listen_once() -> str:
    """Listen from the microphone once and return recognized text.

    Requirements:
    - Uses speech_recognition
    - Adjusts for ambient noise
    - Listens once
    - Uses recognize_google
    - Returns "" if not recognized / errors
    - Safe error handling
    - No Ollama calls
    - No speaking
    - No eel UI calls
    """

    stt_language = os.getenv("RIKO_STT_LANGUAGE", "en-IN")
    timeout = 5
    phrase_time_limit = 10

    recognizer = sr.Recognizer()

    try:
        mic = sr.Microphone()
    except Exception:
        return ""

    start_stt = time.time()

    try:
        with mic as source:
            # Short ambient adjustment for responsiveness.
            try:
                recognizer.adjust_for_ambient_noise(source, duration=0.5)
            except Exception:
                pass

            audio = None
            try:
                audio = recognizer.listen(
                    source,
                    timeout=timeout,
                    phrase_time_limit=phrase_time_limit,
                )
            except sr.WaitTimeoutError:
                print("[MIC] Timeout/no speech")
                return ""
            except sr.RequestError as e:
                print(f"[MIC] RequestError: {repr(e)}")
                return ""

        if audio is None:
            return ""

        try:
            query = recognizer.recognize_google(audio, language=stt_language)
        except sr.WaitTimeoutError:
            print("[MIC] Timeout/no speech")
            return ""
        except sr.UnknownValueError:
            print("[MIC] Timeout/no speech")
            return ""
        except sr.RequestError as e:
            print(f"[MIC] RequestError: {repr(e)}")
            return ""

        query = (query or "").strip()
        if query:
            print(f"[MIC] Recognized text: {query}")
        return query

    except Exception:
        return ""

    finally:
        elapsed = time.time() - start_stt
        try:
            print(f"STT time: {elapsed:.2f}s")
        except Exception:
            pass

