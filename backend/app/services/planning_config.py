from __future__ import annotations

PRIORITY_WEIGHTS: dict[str, float] = {
    "S": 0.25,  # Severity level / 4
    "P": 0.20,  # Population sqrt(pop / max_pop)
    "U": 0.20,  # Urgency 1 - (lowest_hours / 24)
    "M": 0.20,  # Medical & vulnerable
    "G": 0.10,  # Inventory gap
    "D": 0.05,  # Accessibility 1 - min(1, travel_min / 120)
}

PLANNING_HORIZON_HOURS = 24.0
LOADING_UNLOADING_MIN = 8.0
RAIN_SLOWDOWN_MODERATE_MM_HR = 35.0
RAIN_SLOWDOWN_HEAVY_MM_HR = 55.0

RISK_PENALTY: dict[str, float] = {
    "OPEN": 1.0,
    "RISKY": 1.8,
}

WEATHER_THRESHOLDS = {
    "rainfall_high_mm_hr": 40.0,
    "rainfall_critical_mm_hr": 65.0,
    "river_warning_m": 49.68,
    "river_critical_m": 51.0,
    "wind_high_kmh": 45.0,
}

PLANNING_ASSUMPTIONS_NOTE = (
    "Demo 24-hour planning assumptions (not official Sphere/humanitarian standards): "
    "3 L water/person, 2 food packets/person, 1 medical kit/100 people, "
    "1 medicine pack/20 people, 1 blanket/person, 2x severity rescue kits."
)
