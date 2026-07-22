from __future__ import annotations

import threading
import time
from typing import Optional

import eel

from backend import command

# Required by the feature spec
# (play existing start sound when a single clap is detected)
try:
    from backend.feature import playStartSound
except Exception:  # pragma: no cover
    playStartSound = None


# If speech_recognition is missing, this module should fail gracefully.
try:
    import speech_recognition as sr
except Exception as e:  # pragma: no cover
    sr = None
    _import_error = e
else:
    _import_error = None


clap_listener_running = False
clap_listener_thread: Optional[threading.Thread] = None

# Cooldowns / timing heuristics
_DOUBLE_CLAP_WINDOW_SECONDS = 0.55

# Chunk duration: keep short for responsiveness
_CHUNK_SECONDS = 0.12

# Avoid tiny noise false positives
_MIN_ABSOLUTE_RMS = 250.0

# Double RMS spike threshold relative to ambient RMS
_RMS_MULTIPLIER = 3.0

# Internal state
_last_clap_time = 0.0


def is_clap_listener_running() -> bool:
    return bool(clap_listener_running and clap_listener_thread and clap_listener_thread.is_alive())


def stop_clap_listener():
    global clap_listener_running
    clap_listener_running = False
    print("Clap listener stopped")


def _rms_16bit(raw_bytes: bytes) -> float:
    """Calculate RMS for 16-bit signed PCM samples.

    - Handles empty bytes safely
    - Ignores odd trailing byte if length is not even
    """

    if not raw_bytes:
        return 0.0

    usable_len = len(raw_bytes) - (len(raw_bytes) % 2)
    if usable_len <= 0:
        return 0.0

    sq_sum = 0.0
    count = usable_len // 2

    # Little-endian signed 16-bit
    for i in range(0, usable_len, 2):
        sample = int.from_bytes(raw_bytes[i : i + 2], byteorder="little", signed=True)
        sq_sum += float(sample * sample)

    return (sq_sum / count) ** 0.5 if count else 0.0


def _get_ambient_rms(recognizer: "sr.Recognizer", source, seconds: float = 1.0) -> float: # type: ignore
    """Estimate ambient RMS by sampling several short chunks.

    NOTE: This function must NOT open the microphone itself (no `with mic as source`).
    It must operate on an already-open `source`.
    """

    samples: list[float] = []
    chunk_count = max(1, int(seconds / _CHUNK_SECONDS))

    try:
        recognizer.adjust_for_ambient_noise(source, duration=0.2)
    except Exception:
        pass

    for _ in range(chunk_count):
        if not clap_listener_running:
            break

        try:
            audio_chunk = recognizer.record(source, duration=_CHUNK_SECONDS)
        except Exception:
            continue

        raw = getattr(audio_chunk, "get_raw_data", None)
        if raw is None:
            continue

        try:
            sample_rate = int(getattr(source, "sample_rate", 16000))
        except Exception:
            sample_rate = 16000

        raw_bytes = audio_chunk.get_raw_data(convert_rate=sample_rate, convert_width=2)
        rms = _rms_16bit(raw_bytes)
        if rms > 0:
            samples.append(rms)

    if not samples:
        return 1.0

    # Use a robust estimate: median
    samples.sort()
    mid = len(samples) // 2
    if len(samples) % 2 == 1:
        return float(samples[mid])
    return float((samples[mid - 1] + samples[mid]) / 2.0)


def _trigger_single_clap():
    global _last_clap_time

    print("Clap detected")

    try:
        eel.ShowSiriWave()
    except Exception:
        pass

    # Play existing start sound
    try:
        eel.playStartSound()
    except Exception:
        if playStartSound is not None:
            try:
                playStartSound()
            except Exception:
                pass

    # Single clap should call listen_once_and_process (no second mic loop)
    if not command.listening_active:
        command.listen_once_and_process()

    _last_clap_time = 0.0


def _trigger_double_clap():
    print("Double clap detected")

    try:
        eel.ShowHood()
    except Exception:
        pass

    try:
        eel.DisplayStatus("Clap stop detected")
    except Exception:
        pass

    # Stop current listening if safe
    if command.listening_active:
        command.listening_active = False


def _clap_loop():
    global _last_clap_time, clap_listener_running

    if sr is None:  # pragma: no cover
        print("Clap detection disabled (speech_recognition import failed):", repr(_import_error))
        clap_listener_running = False
        return

    recognizer = sr.Recognizer()

    try:
        mic = sr.Microphone()
    except Exception as e:  # pragma: no cover
        print("Clap detection microphone error:", repr(e))
        clap_listener_running = False
        return

    print("Clap listener running (audio spike detection). Try clapping once or twice.")

    refresh_every = 2.5
    last_refresh = time.time()

    ambient_rms = 1.0

    while clap_listener_running:
        # Avoid conflicts with wake word / manual mic
        if not command.assistant_running:
            break

        if command.listening_active:
            time.sleep(0.15)
            continue

        # Acquire lock BEFORE opening microphone source
        if not command.audio_input_lock.acquire(blocking=False):
            time.sleep(0.05)
            continue

        single_trigger = False
        double_trigger = False

        try:
            # Open microphone source only for short locked sections
            with mic as source:
                # Update ambient RMS periodically while we still hold the lock
                if (time.time() - last_refresh) > refresh_every:
                    ambient_rms = _get_ambient_rms(recognizer, source, seconds=1.0)
                    last_refresh = time.time()

                # Detection loop: first short chunk, then (if needed) check within the double window
                now = time.time()

                # Ensure fresh ambient calibration briefly
                try:
                    recognizer.adjust_for_ambient_noise(source, duration=0.05)
                except Exception:
                    pass

                try:
                    audio_chunk = recognizer.record(source, duration=_CHUNK_SECONDS)
                except Exception:
                    continue

                raw_bytes = audio_chunk.get_raw_data(
                    convert_rate=int(getattr(source, "sample_rate", 16000)), convert_width=2
                )
                rms = _rms_16bit(raw_bytes)

                spike_threshold = ambient_rms * _RMS_MULTIPLIER
                is_spike = rms >= max(spike_threshold, _MIN_ABSOLUTE_RMS)
                if not is_spike:
                    continue

                # De-bounce: require minimum time since last spike
                if _last_clap_time and (now - _last_clap_time) < 0.08:
                    continue

                # Classify as double if the previous spike was recent enough
                if _last_clap_time and (now - _last_clap_time) <= _DOUBLE_CLAP_WINDOW_SECONDS:
                    _last_clap_time = 0.0
                    double_trigger = True
                else:
                    # Treat as first candidate; check for a second spike within the window
                    _last_clap_time = now
                    t_end = now + _DOUBLE_CLAP_WINDOW_SECONDS

                    saw_second_spike = False

                    while clap_listener_running and time.time() < t_end:
                        if not command.assistant_running:
                            break
                        if command.listening_active:
                            # If listening starts, abort clap handling.
                            saw_second_spike = False
                            break

                        try:
                            audio_chunk2 = recognizer.record(source, duration=_CHUNK_SECONDS)
                        except Exception:
                            continue

                        raw_bytes2 = audio_chunk2.get_raw_data(
                            convert_rate=int(getattr(source, "sample_rate", 16000)), convert_width=2
                        )
                        rms2 = _rms_16bit(raw_bytes2)

                        spike_threshold2 = ambient_rms * _RMS_MULTIPLIER
                        if rms2 >= max(spike_threshold2, _MIN_ABSOLUTE_RMS):
                            saw_second_spike = True
                            break

                    _last_clap_time = 0.0

                    if saw_second_spike and command.assistant_running and not command.listening_active:
                        double_trigger = True
                    elif not command.listening_active:
                        single_trigger = True

                # Prevent rapid retriggers from one clap
                time.sleep(0.10)

        finally:
            # IMPORTANT: release lock ONLY after microphone is closed (with-block ends before finally)
            try:
                command.audio_input_lock.release()
            except Exception:
                pass

        # Microphone source is guaranteed closed here; triggers are safe now.
        if not clap_listener_running:
            break

        if double_trigger:
            _trigger_double_clap()
        elif single_trigger:
            _trigger_single_clap()

    clap_listener_running = False
    print("Clap listener loop exited")



def start_clap_listener():
    global clap_listener_running, clap_listener_thread

    if is_clap_listener_running():
        print("Clap listener is already running")
        return

    clap_listener_running = True
    clap_listener_thread = threading.Thread(target=_clap_loop, daemon=True)
    clap_listener_thread.start()
    print("Clap listener started")

