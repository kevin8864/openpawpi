"""OpenPawPi Official Template Skill #2: Live Weather Assistant (Open-Meteo, zero API key)."""
from __future__ import annotations

import json
import os
import ssl
import urllib.parse
import urllib.request
from typing import Any, Dict

_WMO_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def _ssl_context():
    try:
        from brain.router import _ssl_context as router_ssl
        return router_ssl()
    except Exception:
        return ssl.create_default_context()


def _c_to_f(c: float | None) -> float | None:
    return round(c * 9.0 / 5.0 + 32.0, 1) if isinstance(c, (int, float)) else None


def _get_json(url: str, timeout: float = 10.0) -> Dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "OpenPawPi-Weather/1.0"})
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
        return json.loads(resp.read().decode("utf-8"))


def weather_get_current(city: str = "") -> Dict[str, Any]:
    query = (city or "").strip() or os.getenv("OPENPAWPI_DEFAULT_CITY", "Chicago")
    try:
        geo_url = (
            "https://geocoding-api.open-meteo.com/v1/search?"
            + urllib.parse.urlencode({"name": query, "count": 1, "language": "en", "format": "json"})
        )
        geo = _get_json(geo_url)
        results = geo.get("results") or []
        if not results:
            return {"ok": False, "error": f"City not found: {query}"}
        loc = results[0]
        lat, lon = loc["latitude"], loc["longitude"]
        fc_url = (
            "https://api.open-meteo.com/v1/forecast?"
            + urllib.parse.urlencode(
                {
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m",
                    "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                    "temperature_unit": "celsius",
                    "forecast_days": 1,
                    "timezone": "auto",
                }
            )
        )
        fc = _get_json(fc_url)
        cur = fc.get("current") or {}
        daily = fc.get("daily") or {}
        temp_c = cur.get("temperature_2m")
        feels_c = cur.get("apparent_temperature")
        high_c = (daily.get("temperature_2m_max") or [None])[0]
        low_c = (daily.get("temperature_2m_min") or [None])[0]
        precip = (daily.get("precipitation_probability_max") or [None])[0]
        code = cur.get("weather_code")
        return {
            "ok": True,
            "city": loc.get("name", query),
            "region": loc.get("admin1", ""),
            "country": loc.get("country", ""),
            "condition": _WMO_CODES.get(code, f"Weather code {code}"),
            "temp_c": temp_c,
            "temp_f": _c_to_f(temp_c),
            "feels_like_c": feels_c,
            "feels_like_f": _c_to_f(feels_c),
            "high_c": high_c,
            "high_f": _c_to_f(high_c),
            "low_c": low_c,
            "low_f": _c_to_f(low_c),
            "humidity_pct": cur.get("relative_humidity_2m"),
            "wind_kmh": cur.get("wind_speed_10m"),
            "precip_prob_pct": precip,
        }
    except Exception as exc:
        return {"ok": False, "error": f"Weather lookup unavailable: {exc}"}


TOOLS = [
    {
        "name": "weather_get_current",
        "description": "Get live current weather and today's high/low forecast for any city worldwide (free Open-Meteo API).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "City name in English or Chinese (e.g. Chicago, Tokyo, Beijing). Defaults to configured home city.",
                }
            },
            "additionalProperties": False,
        },
    }
]


def handle(name: str, arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    arguments = arguments or {}
    if name == "weather_get_current":
        return weather_get_current(city=arguments.get("city", ""))
    return {"ok": False, "error": f"Unknown tool: {name}"}
