import eel
import os
import webbrowser
import urllib.parse

# Windows-only imports — guarded so the module can still be imported on Linux/Mac for testing
try:
    import winreg  # type: ignore
    _WINREG_AVAILABLE = True
except ImportError:
    _WINREG_AVAILABLE = False

from backend.config import CONTACTS

# ---------------------------------------------------------------------------
# Pygame mixer — lazy init so it doesn't conflict with the TTS worker which
# also initialises pygame.mixer. Both use the same mixer; the first init wins
# and subsequent calls to pygame.mixer.init() are no-ops on an open mixer.
# ---------------------------------------------------------------------------
_pygame_ready = False

def _ensure_pygame() -> bool:
    global _pygame_ready
    if _pygame_ready:
        return True
    try:
        import pygame  # type: ignore
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        _pygame_ready = True
        return True
    except Exception as e:
        print("Pygame mixer init failed:", repr(e))
        return False


def _get_audio_dir():
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend", "assets", "audio"))

def _play_audio_file(filename):
    """Play a UI sound effect via pygame. Fails silently so Riko never crashes."""
    if not _ensure_pygame():
        return
    import pygame  # type: ignore
    audio_dir = _get_audio_dir()
    filepath = os.path.join(audio_dir, filename)
    if not os.path.exists(filepath):
        print(f"Audio file not found: {filepath}")
        return
    try:
        pygame.mixer.music.load(filepath)
        pygame.mixer.music.play()
        print(f"Playing audio: {filepath}")
    except Exception as e:
        print(f"Error playing audio {filepath}: {e}")


@eel.expose
def playAssistantSound():
    """Play the assistant startup sound."""
    _play_audio_file("36505577-short-modern-logo-242224 (1).mp3")

@eel.expose
def playStartSound():
    """Play the start-listening click when mic is pressed."""
    _play_audio_file("start_sound.mp3")

# ---------------------------------------------------------------------------
# App / URL aliases
# ---------------------------------------------------------------------------
app_urls = {
    'youtube': 'https://www.youtube.com',
    'yt': 'https://www.youtube.com',
    'facebook': 'https://www.facebook.com',
    'google': 'https://www.google.com',
    'notepad': 'notepad.exe',
    'chrome': 'chrome.exe',
    'vs code': 'code.exe',
    'vscode': 'code.exe',
    'visual studio code': 'code.exe',
    'calculator': 'calc.exe',
    'paint': 'mspaint.exe',
    'whatsapp': 'https://web.whatsapp.com',
    'word': 'winword.exe',
    'excel': 'excel.exe',
    'powerpoint': 'powerpnt.exe',
    'vlc': 'vlc.exe',
    'discord': 'discord.exe',
    'spotify': 'spotify.exe',
    'control panel': 'control.exe',
    'task manager': 'taskmgr.exe',
}

def open_target(target):
    """Open a URL or app. Uses webbrowser for URLs, os.startfile/system for apps."""
    target = (target or "").strip().lower()

    if target in app_urls:
        url_or_app = app_urls[target]
        if url_or_app.startswith('http'):
            webbrowser.open(url_or_app)
        else:
            try:
                os.system(f'start "" "{url_or_app}"')
            except Exception:
                webbrowser.open(f'https://www.google.com/search?q={urllib.parse.quote(target)}')
        print(f"Opened: {target}")
        return target

    # Registry lookup for installed apps (Windows only)
    app_path = find_app_path(target)
    if app_path:
        try:
            os.startfile(app_path)
        except Exception:
            os.system(f'start "" "{app_path}"')
        print(f"Opened app: {target} ({app_path})")
        return target

    # Looks like a domain — try as URL
    if '.' in target and '/' not in target:
        webbrowser.open(f'https://{target}')
        print(f"Opened URL: https://{target}")
        return target

    # Last resort: Windows start (handles .exe names on PATH)
    os.system(f'start "" "{target}"')
    print(f"Tried opening: {target}")
    return target


def find_app_path(app_name: str) -> str | None:
    """Search Windows registry for an installed app's executable path."""
    if not _WINREG_AVAILABLE:
        return None

    app_name_lower = (app_name or "").lower()
    keys = [
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths",
        r"SOFTWARE\Classes\Applications",
    ]

    for key_path in keys:
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path)
            i = 0
            while True:
                try:
                    subkey_name = winreg.EnumKey(key, i)
                    if app_name_lower in subkey_name.lower():
                        subkey = winreg.OpenKey(key, subkey_name)
                        path, _ = winreg.QueryValueEx(subkey, '')
                        winreg.CloseKey(subkey)
                        winreg.CloseKey(key)
                        return path
                    i += 1
                except OSError:
                    break
            winreg.CloseKey(key)
        except Exception:
            pass

    # Common installation directories using the real home path, not a hardcoded username
    home = os.path.expanduser("~")
    guesses = [
        os.path.join(home, "Desktop", f"{app_name}.exe"),
        os.path.join(home, "Desktop", app_name, f"{app_name}.exe"),
        f"C:\\Program Files\\{app_name}\\{app_name}.exe",
        f"C:\\Program Files (x86)\\{app_name}\\{app_name}.exe",
    ]
    for path in guesses:
        if os.path.exists(path):
            return path

    return None


def youtube_play(search_query: str) -> str:
    """Open YouTube search results in the default browser."""
    query_encoded = urllib.parse.quote(search_query)
    webbrowser.open(f"https://www.youtube.com/results?search_query={query_encoded}")
    print(f"Opened YouTube search: {search_query}")
    return "YouTube search opened"


def browser_search(browser_name: str, search_query: str) -> str:
    """Open a browser and perform a Google search."""
    browser_name = (browser_name or "").strip().lower()
    browser_map = {
        'chrome': 'chrome', 'google chrome': 'chrome',
        'edge': 'msedge.exe', 'microsoft edge': 'msedge.exe',
        'firefox': 'firefox.exe', 'brave': 'brave.exe',
        'opera': 'opera.exe', 'browser': 'chrome',
    }
    target = browser_map.get(browser_name, 'chrome')
    open_target(target if target != 'chrome' else 'chrome')
    webbrowser.open(f"https://www.google.com/search?q={urllib.parse.quote(search_query)}")
    print(f"Opened {browser_name} and searched: {search_query}")
    return f"{browser_name} search opened"


@eel.expose
def send_whatsapp(contact_name: str, message: str) -> str:
    """Open WhatsApp Web with the message pre-filled for the named contact.

    Uses the direct wa.me URL — instant, no 25-second delay, no background
    browser tab hijack. The user just presses Enter in WhatsApp Web to send.
    Contacts are stored in backend/contacts_local.py (gitignored).
    """
    contact_name = (contact_name or "").strip().lower()
    contacts_normalized = {k.lower(): v for k, v in CONTACTS.items()}
    phone = contacts_normalized.get(contact_name)

    if not phone:
        return f"Contact '{contact_name}' not found. Add them to backend/contacts_local.py."

    # Strip '+' and spaces for the URL
    phone_digits = str(phone).replace("+", "").replace(" ", "").replace("-", "")
    encoded_msg = urllib.parse.quote(message or "")
    url = f"https://web.whatsapp.com/send?phone={phone_digits}&text={encoded_msg}"
    webbrowser.open(url)
    print(f"WhatsApp URL opened for {contact_name} ({phone})")
    return f"WhatsApp opened for {contact_name}. Press Enter in the tab to send your message."


