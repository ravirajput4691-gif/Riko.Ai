from __future__ import annotations

import threading
import time

import eel
import speech_recognition as sr

wakeword_running = False
wakeword_thread: threading.Thread | None = None


def is_wakeword_running() -> bool:
    return bool(wakeword_running and wakeword_thread and wakeword_thread.is_alive())


def stop_wakeword_listener():
    global wakeword_running
    wakeword_running = False
    print("Wake word listener stopped")


def _listen_once_for_wakeword(recognizer: sr.Recognizer, mic: sr.Microphone) -> str | None:
    try:
        with mic as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.2)
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=3)

        try:
            text = recognizer.recognize_google(audio)
            text = (text or "").strip().lower()
            return text or None
        except Exception:
            return None

    except sr.WaitTimeoutError:
        return None
    except Exception as e:
        print("Wake word listen error:", repr(e))
        return None


def _wakeword_loop():
    global wakeword_running

    import backend.command as command

    recognizer = sr.Recognizer()

    try:
        mic = sr.Microphone()
    except Exception as e:
        print("Wake word microphone error:", repr(e))
        wakeword_running = False
        return

    print('Wake word listener running. Say: "Wake up Riko"')

    while wakeword_running:
        if not command.assistant_running:
            break

        if command.listening_active:
            time.sleep(0.2)
            continue

        # Acquire shared mic lock so wake-word listening doesn't overlap clap/manual listening.
        acquired = False
        while wakeword_running and command.assistant_running and not acquired:
            if command.listening_active:
                time.sleep(0.2)
                break
            acquired = command.audio_input_lock.acquire(blocking=False)
            if not acquired:
                time.sleep(0.05)

        if not wakeword_running or not command.assistant_running:
            break
        if not acquired:
            # lock was busy or listening_active became true
            continue

        try:
            text = _listen_once_for_wakeword(recognizer, mic)
        finally:
            try:
                command.audio_input_lock.release()
            except Exception:
                pass


        if not wakeword_running or not command.assistant_running:
            break

        if not text:
            continue

        # All natural phrases that should activate Riko.
        # Keep these specific enough to avoid false triggers.
        wake_phrases = {
            "wake up riko",
            "hey riko",
            "hi riko",
            "ok riko",
            "okay riko",
            "riko wake up",
            "riko listen",
            "aye riko",
            "riko",               # single word — catches clear solo utterances
        }

        if any(phrase in text for phrase in wake_phrases):
            print(f"Wake word detected: '{text}'")

            try:
                eel.ShowSiriWave()
            except Exception:
                pass

            try:
                eel.DisplayStatus("Wake word detected")
            except Exception:
                pass

            try:
                eel.playStartSound()
            except Exception:
                pass

            # Trigger command listening without re-using the wakeword lock.
            # listen_once_and_process() will re-check listening_active to prevent duplicates.
            command.listen_once_and_process()



        time.sleep(0.1)

    wakeword_running = False
    print("Wake word loop exited")


def start_wakeword_listener():
    global wakeword_running, wakeword_thread

    if wakeword_running and wakeword_thread and wakeword_thread.is_alive():
        print("Wake word listener is already running")
        return

    wakeword_running = True

    wakeword_thread = threading.Thread(target=_wakeword_loop, daemon=True)
    wakeword_thread.start()
    print("Wake word listener started")


