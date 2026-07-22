from __future__ import annotations

import os

import requests

_TIMEOUT = 6

_TEMP_UNIT = os.getenv("RIKO_TEMP_UNIT", "celsius")  # or "fahrenheit"
_UNIT_SYMBOL = "°F" if _TEMP_UNIT == "fahrenheit" else "°C"

# WMO weather codes (used by Open-Meteo) -> plain-English description.
_WEATHER_CODES = {
    0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "overcast",
    45: "foggy", 48: "foggy with frost",
    51: "light drizzle", 53: "moderate drizzle", 55: "dense drizzle",
    56: "light freezing drizzle", 57: "dense freezing drizzle",
    61: "light rain", 63: "moderate rain", 65: "heavy rain",
    66: "light freezing rain", 67: "heavy freezing rain",
    71: "light snow", 73: "moderate snow", 75: "heavy snow", 77: "snow grains",
    80: "light rain showers", 81: "moderate rain showers", 82: "violent rain showers",
    85: "light snow showers", 86: "heavy snow showers",
    95: "a thunderstorm", 96: "a thunderstorm with light hail", 97: "a thunderstorm",
    99: "a thunderstorm with heavy hail",
}


def _describe_code(code: int) -> str:
    return _WEATHER_CODES.get(code, "unusual conditions")


def _detect_location_from_ip() -> dict | None:
    """Best-effort IP geolocation — no API key, no GPS. Tries two free
    providers in case one is down or rate-limited."""
    try:
        r = requests.get("http://ip-api.com/json/", timeout=_TIMEOUT)
        if r.ok:
            data = r.json()
            if data.get("status") == "success":
                place = ", ".join(p for p in [data.get("city"), data.get("regionName")] if p)
                return {"lat": data["lat"], "lon": data["lon"], "place": place or "your location"}
    except Exception:
        pass

    try:
        r = requests.get("https://ipapi.co/json/", timeout=_TIMEOUT)
        if r.ok:
            data = r.json()
            if data.get("latitude") and data.get("longitude"):
                place = ", ".join(p for p in [data.get("city"), data.get("region")] if p)
                return {"lat": data["latitude"], "lon": data["longitude"], "place": place or "your location"}
    except Exception:
        pass

    return None


def _geocode_city(city: str) -> dict | None:
    """Turn a typed city name into lat/lon using Open-Meteo's free geocoder."""
    try:
        r = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1},
            timeout=_TIMEOUT,
        )
        if r.ok:
            results = (r.json() or {}).get("results") or []
            if results:
                top = results[0]
                place = top.get("name", city)
                if top.get("admin1"):
                    place = f"{place}, {top['admin1']}"
                return {"lat": top["latitude"], "lon": top["longitude"], "place": place}
    except Exception:
        pass
    return None


def get_weather(location: str = "") -> str:
    """Return a natural-language current-weather summary.

    location="" (default) -> auto-detects the user's location from their
    device's IP address, so "what's the weather" needs no city spoken.
    location="<city>" -> geocodes that city instead (e.g. "weather in Kanpur").
    """
    location = (location or "").strip()

    if location:
        place_info = _geocode_city(location)
        if not place_info:
            return f"I couldn't find a place called '{location}'."
    else:
        place_info = _detect_location_from_ip()
        if not place_info:
            return (
                "I couldn't figure out your location automatically — "
                "check your internet connection, or try 'weather in <your city>' instead."
            )

    try:
        resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": place_info["lat"],
                "longitude": place_info["lon"],
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
                "temperature_unit": _TEMP_UNIT,
                "wind_speed_unit": "kmh",
                "timezone": "auto",
            },
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        cur = resp.json().get("current") or {}
    except Exception:
        return "I couldn't reach the weather service right now — check your internet connection."

    temp = cur.get("temperature_2m")
    if temp is None:
        return "The weather service didn't return usable data — try again in a moment."

    feels = cur.get("apparent_temperature")
    humidity = cur.get("relative_humidity_2m")
    wind = cur.get("wind_speed_10m")
    code = cur.get("weather_code")

    condition = _describe_code(int(code)) if code is not None else "unclear conditions"
    place = place_info.get("place") or "your location"

    out = f"It's {condition} in {place} right now, at {temp:.0f}{_UNIT_SYMBOL}"
    if feels is not None and abs(feels - temp) >= 1:
        out += f" (feels like {feels:.0f}{_UNIT_SYMBOL})"
    if humidity is not None:
        out += f", {humidity:.0f}% humidity"
    if wind is not None:
        out += f", wind {wind:.0f} km/h"
    return out + "."
