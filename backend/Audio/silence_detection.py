from __future__ import annotations

import math
import time

import speech_recognition as sr


def _rms_16bit(raw_bytes: bytes) -> float:
    """Compute RMS for 16-bit signed PCM samples.

    Pure standard-library implementation (no audioop), Python 3.13+ safe.

    - Handles empty bytes safely.
    - Handles odd byte length by ignoring the last byte.
    """

    if not raw_bytes:
        return 0.0

    # Ensure we have whole 16-bit samples.
    usable_len = len(raw_bytes) - (len(raw_bytes) % 2)
    if usable_len <= 0:
        return 0.0

    sq_sum = 0.0
    count = usable_len // 2

    # Little-endian signed 16-bit samples.
    for i in range(0, usable_len, 2):
        sample = int.from_bytes(raw_bytes[i : i + 2], byteorder="little", signed=True)
        sq_sum += float(sample * sample)

    return math.sqrt(sq_sum / count) if count else 0.0


def wait_until_silence(timeout: float = 10, silence_duration: float = 1.2) -> bool:
    """Wait until the user becomes silent.

    Returns:
        True  -> silence detected for at least `silence_duration`
        False -> timeout, microphone error, or detection error

    Safety constraints:
        - Uses microphone input only
        - Does NOT call Ollama
        - Does NOT speak
        - Does NOT call eel.DisplayMessage()

    Errors:
        On any failure, prints: "Silence detection error: <error>" and returns False.
    """

    recognizer = sr.Recognizer()
    chunk_seconds = 0.2

    try:
        mic = sr.Microphone()
    except Exception as e:
        print(f"Silence detection error: {e}")
        return False

    try:
        with mic as source:
            # Calibrate energy threshold for ambient noise.
            try:
                recognizer.adjust_for_ambient_noise(source, duration=0.3)
            except Exception:
                pass

            energy_threshold = float(getattr(recognizer, "energy_threshold", 300))

            # Heuristic RMS threshold relative to calibrated energy.
            rms_threshold = max(50.0, energy_threshold / 6.0)

            # How many consecutive chunks need to be below threshold.
            required_silent_chunks = max(1, int(silence_duration / chunk_seconds))
            silent_chunks = 0

            start = time.time()

            while True:
                if (time.time() - start) > timeout:
                    return False

                try:
                    audio_chunk = recognizer.record(source, duration=chunk_seconds)
                except Exception as e:
                    # Includes timeouts and microphone/recognizer errors.
                    print(f"Silence detection error: {e}")
                    return False

                raw = getattr(audio_chunk, "get_raw_data", None)
                if not raw:
                    return False

                # Ensure 16-bit PCM for RMS.
                sample_rate = int(getattr(source, "sample_rate", 16000))
                raw_bytes = audio_chunk.get_raw_data(convert_rate=sample_rate, convert_width=2)

                rms = _rms_16bit(raw_bytes)

                if rms < rms_threshold:
                    silent_chunks += 1
                else:
                    silent_chunks = 0

                if silent_chunks >= required_silent_chunks:
                    return True

    except Exception as e:
        print(f"Silence detection error: {e}")
        return False

    return False


if __name__ == "__main__":
    print("Testing silence detection...")
    print(wait_until_silence())

