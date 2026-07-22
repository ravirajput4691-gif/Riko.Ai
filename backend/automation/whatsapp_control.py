from __future__ import annotations

import re
import time
import urllib.parse
import webbrowser


def _normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")

    # If user enters an Indian 10-digit mobile number, prefix with 91
    if len(digits) == 10:
        return "91" + digits

    # If already looks like country code (>=11 digits), keep it
    return digits


def _normalize_name(name: str) -> str:
    return (name or "").strip().lower()


def send_whatsapp_web(phone_or_contact: str, message: str, contacts: dict | None = None) -> str:
    """Open WhatsApp Web with phone + message pre-filled.

    Supports:
      - direct number: send whatsapp to 919876543210 message hello
      - saved contact: send whatsapp to ravi message hello

    After opening, attempts Enter press ~12s later (best-effort) while keeping
    the existing safety confirmation flow in command_router.
    """
    contacts = contacts or {}

    raw_target = (phone_or_contact or "").strip()
    if not raw_target:
        return "Please provide a phone number or contact name."

    # 1) If raw_target is a phone-like input, use it
    digits_only = re.sub(r"\D", "", raw_target)
    phone = None
    if digits_only:
        # normalize Indian 10-digit numbers
        if len(digits_only) in {10, 12, 13}:
            phone = _normalize_phone(raw_target)

    # 2) Otherwise treat as contact name
    if not phone:
        key = _normalize_name(raw_target)
        # contacts might use various cases; build a case-insensitive map
        contacts_ci = {_normalize_name(k): v for k, v in contacts.items()}
        phone = contacts_ci.get(key)

    if not phone:
        return (
            "Contact not found. Save the contact first using: "
            "save whatsapp contact <name> <10-digit-mobile-or-number>."
        )

    phone_digits = _normalize_phone(str(phone))
    text = urllib.parse.quote(message or "")

    url = f"https://web.whatsapp.com/send?phone={phone_digits}&text={text}"
    webbrowser.open(url)

    # Wait for WhatsApp Web to load and user to be able to focus.
    # Then press Enter (best-effort).
    try:
        time.sleep(12)
        try:
            import pyautogui
            pyautogui.press("enter")
        except Exception:
            # If pyautogui fails, user can still manually press Enter.
            pass
    except Exception:
        pass

    return (
        "WhatsApp Web opened with your message filled. "
        "If needed, review and press Enter to send."
    )

