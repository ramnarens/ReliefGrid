from __future__ import annotations

import time
from dataclasses import dataclass
import httpx

from app.config import get_settings

_CACHE: dict[str, tuple[float, dict]] = {}
_CACHE_TTL_SEC = 180.0


@dataclass
class LiveWeatherReading:
    rainfall_mm_hr: float
    wind_kmh: float
    source: str
    forecast_summary: str


def fetch_live_weather(lat: float = 26.1445, lng: float = 91.7362) -> LiveWeatherReading | None:
    """
    Optional Open-Meteo live weather fetch (no API key required).
    Enabled only when WEATHER_MODE=live. Cached for 180s; returns None on failure
    so callers fall back cleanly to simulated weather.
    """
    settings = get_settings()
    if settings.weather_mode.lower() != "live":
        return None

    cache_key = f"{lat:.2f},{lng:.2f}"
    now = time.time()
    cached = _CACHE.get(cache_key)
    if cached and (now - cached[0]) < _CACHE_TTL_SEC:
        d = cached[1]
        return LiveWeatherReading(**d)

    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lng}&current=rain,wind_speed_10m"
    )
    try:
        with httpx.Client(timeout=3.0) as client:
            resp = client.get(url)
            resp.raise_for_status()
            data = resp.json()
        cur = data.get("current", {})
        rain = float(cur.get("rain", 0.0))
        wind = float(cur.get("wind_speed_10m", 0.0))
        payload = {
            "rainfall_mm_hr": round(rain, 1),
            "wind_kmh": round(wind, 1),
            "source": "LIVE_API",
            "forecast_summary": f"Open-Meteo live reading for Guwahati: {rain:.1f} mm/h rain, {wind:.1f} km/h wind.",
        }
        _CACHE[cache_key] = (now, payload)
        return LiveWeatherReading(**payload)
    except Exception:
        return None
