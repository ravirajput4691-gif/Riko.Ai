from __future__ import annotations

import re
import urllib.parse

import requests


_TIMEOUT = 8

# WMO weather codes (as used by Open-Meteo) -> human-readable descriptions.
_WEATHER_CODES = {
    0: "clear sky",
    1: "mostly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "fog",
    48: "freezing fog",
    51: "light drizzle",
    53: "moderate drizzle",
    55: "dense drizzle",
    56: "light freezing drizzle",
    57: "dense freezing drizzle",
    61: "slight rain",
    63: "moderate rain",
    65: "heavy rain",
    66: "light freezing rain",
    67: "heavy freezing rain",
    71: "slight snow",
    73: "moderate snow",
    75: "heavy snow",
    77: "snow grains",
    80: "slight rain showers",
    81: "moderate rain showers",
    82: "violent rain showers",
    85: "slight snow showers",
    86: "heavy snow showers",
    95: "thunderstorm",
    96: "thunderstorm with slight hail",
    99: "thunderstorm with heavy hail",
}


def _describe_weather_code(code: int | float | None) -> str:
    if code is None:
        return "unusual conditions"
    try:
        return _WEATHER_CODES.get(int(code), "unusual conditions")
    except Exception:
        return "unusual conditions"


def _geocode_open_meteo(city: str) -> dict | None:
    """Geocode city name to lat/lon using Open-Meteo geocoding API."""
    city = (city or "").strip()
    if not city:
        return None

    url = "https://geocoding-api.open-meteo.com/v1/search"
    params = {"name": city, "count": 1, "language": "en", "format": "json"}
    try:
        r = requests.get(url, params=params, timeout=_TIMEOUT)
        r.raise_for_status()
        data = r.json() or {}
        results = data.get("results") or []
        if not results:
            return None
        top = results[0]
        lat = top.get("latitude")
        lon = top.get("longitude")
        if lat is None or lon is None:
            return None

        place = top.get("name") or city
        if top.get("admin1"):
            place = f"{place}, {top['admin1']}"
        return {"lat": float(lat), "lon": float(lon), "place": place}
    except Exception:
        return None


def _open_meteo_current(lat: float, lon: float) -> dict | None:
    """Fetch current weather from Open-Meteo forecast API."""
    url = "https://api.open-meteo.com/v1/forecast"
    # Required current variables
    current_vars = (
        "temperature_2m,"
        "relative_humidity_2m,"
        "apparent_temperature,"
        "precipitation,"
        "weather_code,"
        "cloud_cover,"
        "wind_speed_10m"
    )

    params = {
        "latitude": lat,
        "longitude": lon,
        "current": current_vars,
        "timezone": "auto",
        # units
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
    }

    try:
        r = requests.get(url, params=params, timeout=_TIMEOUT)
        r.raise_for_status()
        data = r.json() or {}
        return data.get("current") or {}
    except Exception:
        return None


def get_live_weather(city: str = "Kanpur") -> str:
    """Return a clean natural response for the requested city's live weather.

    Uses Open-Meteo geocoding + forecast APIs (no AI/model-based weather).
    """
    # Normalize whitespace and reject obviously empty inputs
    city = (city or "").strip()
    if not city:
        city = "Kanpur"

    place_info = _geocode_open_meteo(city)
    if not place_info:
        return f"I couldn't find '{city}'. Try another city name."

    cur = _open_meteo_current(place_info["lat"], place_info["lon"])
    if not cur:
        return "I couldn't reach the weather service right now. Check your internet connection and try again."

    temp = cur.get("temperature_2m")
    feels = cur.get("apparent_temperature")
    humidity = cur.get("relative_humidity_2m")
    precip = cur.get("precipitation")
    weather_code = cur.get("weather_code")
    cloud = cur.get("cloud_cover")
    wind = cur.get("wind_speed_10m")

    condition = _describe_weather_code(weather_code)
    place = place_info.get("place") or city

    # Build a concise, natural response.
    parts: list[str] = []
    if temp is not None:
        try:
            parts.append(f"It is {float(temp):.0f}°C and {condition} in {place} right now")
        except Exception:
            parts.append(f"It is around {temp}°C and {condition} in {place} right now")
    else:
        parts.append(f"Weather in {place}: {condition} right now")

    if feels is not None and temp is not None:
        try:
            if abs(float(feels) - float(temp)) >= 1:
                parts.append(f"feels like {float(feels):.0f}°C")
        except Exception:
            pass

    if humidity is not None:
        try:
            parts.append(f"{float(humidity):.0f}% humidity")
        except Exception:
            pass

    if precip is not None:
        try:
            # precip unit is mm in Open-Meteo default; we keep it generic.
            parts.append(f"precipitation {float(precip):.1f} mm")
        except Exception:
            pass

    if cloud is not None:
        try:
            parts.append(f"cloud cover {float(cloud):.0f}%")
        except Exception:
            pass

    if wind is not None:
        try:
            parts.append(f"wind {float(wind):.0f} km/h")
        except Exception:
            pass

    return ", ".join(parts) + "."

