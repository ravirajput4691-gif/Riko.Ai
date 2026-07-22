from __future__ import annotations


def _pg():
    import pyautogui
    pyautogui.FAILSAFE = True
    return pyautogui


def click(x: int | None = None, y: int | None = None) -> str:
    pg = _pg()
    if x is not None and y is not None:
        pg.click(x, y)
        return f"Clicked at {x}, {y}."
    pg.click()
    return "Clicked."


def type_text(text: str) -> str:
    pg = _pg()
    pg.write(text or "", interval=0.01)
    return "Typed the text."


def press_key(key: str) -> str:
    pg = _pg()
    pg.press(key)
    return f"Pressed {key}."


def hotkey(*keys: str) -> str:
    pg = _pg()
    pg.hotkey(*keys)
    return "Pressed shortcut " + "+".join(keys) + "."


def scroll(amount: int) -> str:
    pg = _pg()
    pg.scroll(amount)
    return "Scrolled."


def screenshot(path: str | None = None) -> str:
    from pathlib import Path
    pg = _pg()
    if not path:
        path = str(Path.home() / "Desktop" / "riko_screenshot.png")
    img = pg.screenshot()
    img.save(path)
    return f"Screenshot saved: {path}"
