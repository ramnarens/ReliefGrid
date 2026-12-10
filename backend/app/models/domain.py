from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Scenario(Base):
    __tablename__ = "scenarios"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    region: Mapped[str] = mapped_column(String(128))
    description: Mapped[str] = mapped_column(Text)
    center_lat: Mapped[float] = mapped_column(Float)
    center_lng: Mapped[float] = mapped_column(Float)
    timeline_json: Mapped[str] = mapped_column(Text, default="[]")


class SimState(Base):
    __tablename__ = "sim_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    scenario_id: Mapped[str] = mapped_column(String(64), ForeignKey("scenarios.id"))
    clock_min: Mapped[float] = mapped_column(Float, default=0.0)
    speed: Mapped[float] = mapped_column(Float, default=1.0)
    status: Mapped[str] = mapped_column(String(32), default="READY")  # READY, RUNNING, PAUSED, COMPLETED
    seed: Mapped[int] = mapped_column(Integer, default=42)
    autonomy_mode: Mapped[str] = mapped_column(String(32), default="AUTONOMOUS")  # AUTONOMOUS, APPROVAL
    weather_mode: Mapped[str] = mapped_column(String(32), default="simulated")
    fired_events_json: Mapped[str] = mapped_column(Text, default="[]")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class WeatherReading(Base):
    __tablename__ = "weather_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sim_time_min: Mapped[float] = mapped_column(Float, default=0.0)
    rainfall_mm_hr: Mapped[float] = mapped_column(Float)
    wind_kmh: Mapped[float] = mapped_column(Float)
    river_level_m: Mapped[float] = mapped_column(Float)
    forecast_summary: Mapped[str] = mapped_column(String(256))
    risk_level: Mapped[str] = mapped_column(String(32))  # LOW, MODERATE, HIGH, CRITICAL
    source: Mapped[str] = mapped_column(String(32), default="SIMULATED")
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    confidence: Mapped[float] = mapped_column(Float, default=0.95)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dedup_key: Mapped[str] = mapped_column(String(128), index=True)
    severity: Mapped[str] = mapped_column(String(32))  # CRITICAL, HIGH, WARNING, INFO
    region: Mapped[str] = mapped_column(String(128))
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")  # ACTIVE, ACKNOWLEDGED, RESOLVED
    source: Mapped[str] = mapped_column(String(32), default="SIMULATED")
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    confidence: Mapped[float] = mapped_column(Float, default=0.95)
    sim_time_min: Mapped[float] = mapped_column(Float, default=0.0)


class FloodZone(Base):
    __tablename__ = "flood_zones"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    severity: Mapped[int] = mapped_column(Integer)  # 1-4
    stage: Mapped[int] = mapped_column(Integer, default=1)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    polygon_geojson: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(32), default="SIMULATED")
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    confidence: Mapped[float] = mapped_column(Float, default=0.9)


class RoadNode(Base):
    __tablename__ = "road_nodes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    node_type: Mapped[str] = mapped_column(String(32), default="INTERSECTION")
    elevation_m: Mapped[float] = mapped_column(Float, default=55.0)


class RoadEdge(Base):
    __tablename__ = "road_edges"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    from_node_id: Mapped[str] = mapped_column(String(64), ForeignKey("road_nodes.id"))
    to_node_id: Mapped[str] = mapped_column(String(64), ForeignKey("road_nodes.id"))
    geometry_json: Mapped[str] = mapped_column(Text)
    distance_km: Mapped[float] = mapped_column(Float)
    speed_kmh: Mapped[float] = mapped_column(Float)
    mode: Mapped[str] = mapped_column(String(16), default="ROAD")  # ROAD, WATER
    water_depth_m: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(16), default="OPEN")  # OPEN, RISKY, BLOCKED
    source: Mapped[str] = mapped_column(String(32), default="SIMULATED")
    reason: Mapped[str] = mapped_column(String(256), default="")
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    confidence: Mapped[float] = mapped_column(Float, default=0.95)


class Camp(Base):
    __tablename__ = "camps"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    node_id: Mapped[str] = mapped_column(String(64), ForeignKey("road_nodes.id"))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    population: Mapped[int] = mapped_column(Integer)
    medical_cases: Mapped[int] = mapped_column(Integer)
    vulnerable_count: Mapped[int] = mapped_column(Integer)
    severity: Mapped[int] = mapped_column(Integer)  # 1-4
    needs_alternative_access: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")


class Warehouse(Base):
    __tablename__ = "warehouses"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    node_id: Mapped[str] = mapped_column(String(64), ForeignKey("road_nodes.id"))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    capacity_m3: Mapped[float] = mapped_column(Float)
    has_jetty: Mapped[bool] = mapped_column(Boolean, default=False)


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    node_id: Mapped[str] = mapped_column(String(64), ForeignKey("road_nodes.id"))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    lead_time_min: Mapped[float] = mapped_column(Float)
    reliability: Mapped[float] = mapped_column(Float)


class ResourceType(Base):
    __tablename__ = "resource_types"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    unit: Mapped[str] = mapped_column(String(32))
    kg_per_unit: Mapped[float] = mapped_column(Float)
    m3_per_unit: Mapped[float] = mapped_column(Float)
    life_critical: Mapped[bool] = mapped_column(Boolean, default=True)
    planning_rate: Mapped[float] = mapped_column(Float)
    planning_basis: Mapped[str] = mapped_column(String(64))  # per_person, per_100_people, per_20_people, per_severity


class Inventory(Base):
    __tablename__ = "inventory"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_type: Mapped[str] = mapped_column(String(32), index=True)  # CAMP, WAREHOUSE, SUPPLIER
    owner_id: Mapped[str] = mapped_column(String(64), index=True)
    resource_id: Mapped[str] = mapped_column(String(64), ForeignKey("resource_types.id"), index=True)
    on_hand: Mapped[float] = mapped_column(Float, default=0.0)
    reserved: Mapped[float] = mapped_column(Float, default=0.0)
    reorder_level: Mapped[float] = mapped_column(Float, default=0.0)


class InventoryTransaction(Base):
    __tablename__ = "inventory_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_type: Mapped[str] = mapped_column(String(32))
    owner_id: Mapped[str] = mapped_column(String(64))
    resource_id: Mapped[str] = mapped_column(String(64), ForeignKey("resource_types.id"))
    delta_on_hand: Mapped[float] = mapped_column(Float, default=0.0)
    delta_reserved: Mapped[float] = mapped_column(Float, default=0.0)
    reason: Mapped[str] = mapped_column(String(128))
    reference_id: Mapped[str] = mapped_column(String(64), default="")
    sim_time_min: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    vehicle_type: Mapped[str] = mapped_column(String(64))
    capacity_kg: Mapped[float] = mapped_column(Float)
    capacity_m3: Mapped[float] = mapped_column(Float)
    max_wading_depth_m: Mapped[float] = mapped_column(Float)
    mode: Mapped[str] = mapped_column(String(16))  # ROAD, WATER
    home_node_id: Mapped[str] = mapped_column(String(64), ForeignKey("road_nodes.id"))
    current_node_id: Mapped[str] = mapped_column(String(64), ForeignKey("road_nodes.id"))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(32), default="IDLE")  # IDLE, LOADING, EN_ROUTE, RETURNING, BROKEN_DOWN
    current_delivery_id: Mapped[str | None] = mapped_column(String(64), nullable=True)


class ReliefOrder(Base):
    __tablename__ = "relief_orders"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    camp_id: Mapped[str] = mapped_column(String(64), ForeignKey("camps.id"))
    priority_score: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(32), default="PROPOSED")
    autonomy_mode: Mapped[str] = mapped_column(String(32), default="AUTONOMOUS")
    created_sim_min: Mapped[float] = mapped_column(Float, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(String(64), ForeignKey("relief_orders.id"), index=True)
    resource_id: Mapped[str] = mapped_column(String(64), ForeignKey("resource_types.id"))
    requested_qty: Mapped[float] = mapped_column(Float, default=0.0)
    allocated_qty: Mapped[float] = mapped_column(Float, default=0.0)
    delivered_qty: Mapped[float] = mapped_column(Float, default=0.0)
    unmet_qty: Mapped[float] = mapped_column(Float, default=0.0)


class Delivery(Base):
    __tablename__ = "deliveries"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_id: Mapped[str] = mapped_column(String(64), ForeignKey("relief_orders.id"), index=True)
    vehicle_id: Mapped[str] = mapped_column(String(64), ForeignKey("vehicles.id"))
    warehouse_id: Mapped[str] = mapped_column(String(64), ForeignKey("warehouses.id"))
    camp_id: Mapped[str] = mapped_column(String(64), ForeignKey("camps.id"))
    route_nodes_json: Mapped[str] = mapped_column(Text, default="[]")
    route_edges_json: Mapped[str] = mapped_column(Text, default="[]")
    route_geometry_json: Mapped[str] = mapped_column(Text, default="[]")
    alternative_route_json: Mapped[str] = mapped_column(Text, default="{}")
    total_distance_km: Mapped[float] = mapped_column(Float, default=0.0)
    eta_min: Mapped[float] = mapped_column(Float, default=0.0)
    progress_pct: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(32), default="PROPOSED")
    risk_level: Mapped[str] = mapped_column(String(32), default="LOW")
    avoid_reason: Mapped[str] = mapped_column(String(256), default="")
    status_history_json: Mapped[str] = mapped_column(Text, default="[]")
    cargo_json: Mapped[str] = mapped_column(Text, default="{}")
    created_sim_min: Mapped[float] = mapped_column(Float, default=0.0)


class ReplenishmentOrder(Base):
    __tablename__ = "replenishment_orders"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    supplier_id: Mapped[str] = mapped_column(String(64), ForeignKey("suppliers.id"))
    warehouse_id: Mapped[str] = mapped_column(String(64), ForeignKey("warehouses.id"))
    resource_id: Mapped[str] = mapped_column(String(64), ForeignKey("resource_types.id"))
    quantity: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(32), default="ORDERED")  # ORDERED, IN_TRANSIT, ARRIVED, CANCELLED
    eta_min: Mapped[float] = mapped_column(Float)
    created_sim_min: Mapped[float] = mapped_column(Float, default=0.0)


class AllocationDecision(Base):
    __tablename__ = "allocation_decisions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    camp_id: Mapped[str] = mapped_column(String(64), ForeignKey("camps.id"))
    factors_json: Mapped[str] = mapped_column(Text)
    weights_json: Mapped[str] = mapped_column(Text)
    score: Mapped[float] = mapped_column(Float)
    rank: Mapped[int] = mapped_column(Integer)
    chosen_warehouse_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    rejected_options_json: Mapped[str] = mapped_column(Text, default="[]")
    allocated_json: Mapped[str] = mapped_column(Text, default="{}")
    unmet_json: Mapped[str] = mapped_column(Text, default="{}")
    explanation: Mapped[str] = mapped_column(Text, default="")
    narrative_source: Mapped[str] = mapped_column(String(32), default="Rule-based")


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trigger: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), default="RUNNING")  # RUNNING, COMPLETED, FAILED
    iteration_count: Mapped[int] = mapped_column(Integer, default=1)
    started_sim_min: Mapped[float] = mapped_column(Float, default=0.0)
    finished_sim_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    summary: Mapped[str] = mapped_column(Text, default="")


class AgentMessage(Base):
    __tablename__ = "agent_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), ForeignKey("agent_runs.id"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    from_agent: Mapped[str] = mapped_column(String(64))
    to_agent: Mapped[str] = mapped_column(String(64))
    msg_type: Mapped[str] = mapped_column(String(32))  # OBSERVATION, PROPOSAL, CONSTRAINT, DECISION, ESCALATION, ERROR
    summary: Mapped[str] = mapped_column(Text)
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    data_source: Mapped[str] = mapped_column(String(32), default="SIMULATED")
    narrative_source: Mapped[str] = mapped_column(String(32), default="Rule-based")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    sim_time_min: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
