from __future__ import annotations

from app.services.llm import generate_summary_narrative
from app.services.weather_provider import fetch_live_weather


def test_llm_fallback_without_key() -> None:
    res = generate_summary_narrative({"deliveries": 5}, "Rule-based fallback summary.")
    assert res.source == "Rule-based"
    assert res.text == "Rule-based fallback summary."


def test_weather_provider_simulated_returns_none() -> None:
    # Default WEATHER_MODE=simulated returns None without making network calls
    assert fetch_live_weather() is None
