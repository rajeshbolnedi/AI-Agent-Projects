"""Weather tool. Uses Open-Meteo, which needs no API key."""

from __future__ import annotations

from typing import Any

import httpx
from pydantic import BaseModel, Field, field_validator


class WeatherArgs(BaseModel):
    """Pydantic checks weather arguments before the tool is allowed to run."""

    city: str = Field(..., min_length=1, max_length=80, description="City name, for example Paris")

    @field_validator("city")
    @classmethod
    def strip_city(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("city cannot be empty")
        return cleaned

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

WEATHER_CODES = {
    0: "clear sky",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "fog",
    61: "slight rain",
    63: "moderate rain",
    65: "heavy rain",
    71: "slight snow",
    80: "rain showers",
    95: "thunderstorm",
}


def run_weather(arguments: dict[str, Any]) -> str:
    city = str(arguments.get("city", "")).strip()
    if not city:
        raise ValueError("city is required")

    with httpx.Client(timeout=10) as client:
        geo = client.get(
            GEOCODE_URL,
            params={"name": city, "count": 1, "language": "en", "format": "json"},
        )
        geo.raise_for_status()
        results = geo.json().get("results") or []
        if not results:
            raise ValueError(f"no location found for city '{city}'")

        place = results[0]
        forecast = client.get(
            FORECAST_URL,
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,weather_code,wind_speed_10m",
                "timezone": "auto",
            },
        )
        forecast.raise_for_status()
        now = forecast.json().get("current") or {}

    label = ", ".join(
        part for part in [place.get("name"), place.get("admin1"), place.get("country")] if part
    )
    code = int(now.get("weather_code", -1))
    summary = WEATHER_CODES.get(code, f"weather code {code}")
    return (
        f"{label} now: {summary}, {now.get('temperature_2m')} C, "
        f"wind {now.get('wind_speed_10m')} km/h."
    )


WEATHER_TOOL: dict[str, Any] = {
    "name": "get_weather",
    "description": (
        "Get current weather for a city. Use this when the user asks about "
        "temperature, rain, or conditions."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "city": {
                "type": "string",
                "description": "City name, for example Paris",
            }
        },
        "required": ["city"],
    },
    "args_model": WeatherArgs,
    "handler": run_weather,
}
