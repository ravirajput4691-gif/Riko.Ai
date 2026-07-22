from __future__ import annotations
from pathlib import Path


def take_screenshot(path: str | None = None) -> str:
    import pyautogui
    if not path:
        path = str(Path.home() / "Desktop" / "riko_screen.png")
    img = pyautogui.screenshot()
    img.save(path)
    return f"Screenshot saved: {path}"


def read_screen_text() -> str:
    try:
        import pyautogui
        import pytesseract
        img = pyautogui.screenshot()
        text = pytesseract.image_to_string(img)
        return text.strip() or "I could not read clear text from the screen."
    except Exception as e:
        return f"Screen OCR is not ready: {e}. Install Tesseract OCR and pytesseract."
