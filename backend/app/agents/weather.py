from __future__ import annotations

import uuid
from sqlalchemy.orm import Session

from app.agents.state import WeatherOutput
from app.models.domain import Alert, FloodZone, RoadEdge, WeatherReading
from app.services.planning_config import WEATHER_THRESHOLDS


def classify_weather_risk(rainfall: float, river_level: float, wind: float) -> str:
    if rainfall >= WEATHER_THRESHOLDS["rainfall_critical_mm_hr"] or river_level >= WEATHER_THRESHOLDS["river_critical_m"]:
        return "CRITICAL"
    if rainfall >= WEATHER_THRESHOLDS["rainfall_high_mm_hr"] or river_level >= WEATHER_THRESHOLDS["river_warning_m"] or wind >= WEATHER_THRESHOLDS["wind_high_kmh"]:
        return "HIGH"
    if rainfall >= 20.0:
        return "MODERATE"
    return "LOW"


def raise_dedup_alert(
    db: Session,
    *,
    dedup_key: str,
    severity: str,
    region: str,
    title: str,
    message: str,
    source: str,
    sim_time_min: float,
) -> Alert | None:
    existing = (
        db.query(Alert)
        .filter(Alert.dedup_key == dedup_key, Alert.status.in_(["ACTIVE", "ACKNOWLEDGED"]))
        .first()
    )
    if existing:
        return None
    alert = Alert(
        id=f"alt-{uuid.uuid4().hex[:8]}",
        dedup_key=dedup_key,
        severity=severity,
        region=region,
        title=title,
        message=message,
        status="ACTIVE",
        source=source,
        confidence=0.94,
        sim_time_min=sim_time_min,
    )
    db.add(alert)
    db.flush()
    return alert


def run_weather_agent(db: Session, sim_time_min: float) -> WeatherOutput:
    latest = db.query(WeatherReading).order_by(WeatherReading.id.desc()).first()
    rainfall = latest.rainfall_mm_hr if latest else 20.0
    wind = latest.wind_kmh if latest else 20.0
    river = latest.river_level_m if latest else 48.0
    source = latest.source if latest else "SIMULATED"

    risk = classify_weather_risk(rainfall, river, wind)
    active_zones = db.query(FloodZone).filter(FloodZone.active.is_(True)).all()
    affected_roads = db.query(RoadEdge).filter(RoadEdge.status.in_(["RISKY", "BLOCKED"])).count()

    alerts_raised: list[str] = []
    if risk in ("HIGH", "CRITICAL"):
        a = raise_dedup_alert(
            db,
            dedup_key=f"weather-{risk.lower()}",
            severity=risk,
            region="Guwahati Brahmaputra Basin",
            title=f"{risk} Flood & Monsoon Alert",
            message=f"Rainfall {rainfall:.1f} mm/hr, wind {wind:.0f} km/h, river level {river:.2f} m.",
            source=source,
            sim_time_min=sim_time_min,
        )
        if a:
            alerts_raised.append(a.id)

    return WeatherOutput(
        risk_level=risk,
        rainfall_mm_hr=rainfall,
        wind_kmh=wind,
        river_level_m=river,
        active_flood_zones=[z.id for z in active_zones],
        affected_road_count=affected_roads,
        alerts_raised=alerts_raised,
        source=source,
    )
