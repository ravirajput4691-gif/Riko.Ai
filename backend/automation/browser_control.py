from __future__ import annotations
import urllib.parse
import webbrowser


def google_search(query: str) -> str:
    q = urllib.parse.quote(query or "")
    webbrowser.open(f"https://www.google.com/search?q={q}")
    return f"Searching Google for {query}."


def youtube_search(query: str) -> str:
    q = urllib.parse.quote(query or "")
    webbrowser.open(f"https://www.youtube.com/results?search_query={q}")
    return f"Searching YouTube for {query}."


def open_url(url: str) -> str:
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    webbrowser.open(url)
    return f"Opening {url}."
