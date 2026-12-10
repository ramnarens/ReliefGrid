from __future__ import annotations

from typing import Any, TypedDict
from pydantic import BaseModel, Field


class AgentMessageRecord(BaseModel):
    run_id: str
    sequence: int
    from_agent: str
    to_agent: str
    msg_type: str  # OBSERVATION, PROPOSAL, CONSTRAINT, DECISION, ESCALATION, ERROR
    summary: str
    payload: dict[str, Any] = Field(default_factory=dict)
    data_source: str = "SIMULATED"
    narrative_source: str = "Rule-based"
    duration_ms: int = 0
    sim_time_min: float = 0.0


class WeatherOutput(BaseModel):
    risk_level: str
    rainfall_mm_hr: float
    wind_kmh: float
    river_level_m: float
    active_flood_zones: list[str]
    affected_road_count: int
    alerts_raised: list[str]
    source: str = "SIMULATED"


class SupplyOutput(BaseModel):
    low_stock_items: list[dict[str, Any]]
    total_available: dict[str, float]
    supplier_capacity: dict[str, float]


class RouteAssessmentOutput(BaseModel):
    best_travel_minutes: dict[str, float | None]
    isolated_camps: list[str]
    rerouted_deliveries: list[dict[str, Any]]
    blocked_edge_count: int
    risky_edge_count: int


class BlackboardState(TypedDict, total=False):
    run_id: str
    trigger: str
    sim_time_min: float
    iteration: int
    max_iterations: int
    sequence: int
    excluded_warehouses: dict[str, list[str]]
    weather_findings: dict[str, Any]
    supply_findings: dict[str, Any]
    route_assessment: dict[str, Any]
    allocation_plan: dict[str, Any]
    vehicle_plan: dict[str, Any]
    coordination_result: dict[str, Any]
    conflicts: list[dict[str, Any]]
    messages: list[dict[str, Any]]
    error: str | None
