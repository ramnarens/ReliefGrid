from __future__ import annotations

import json
from pathlib import Path
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.domain import (
    AgentMessage,
    AgentRun,
    Alert,
    AllocationDecision,
    Camp,
    Delivery,
    FloodZone,
    Inventory,
    InventoryTransaction,
    OrderItem,
    ReliefOrder,
    ReplenishmentOrder,
    ResourceType,
    RoadEdge,
    RoadNode,
    Scenario,
    SimState,
    Supplier,
    Vehicle,
    Warehouse,
    WeatherReading,
)

SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "brahmaputra_flood.json"


def load_seed_json(path: Path = SEED_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def clear_all_tables(db: Session) -> None:
    # Delete in reverse dependency order
    for model in [
        AgentMessage,
        AgentRun,
        AllocationDecision,
        ReplenishmentOrder,
        Delivery,
        OrderItem,
        ReliefOrder,
        InventoryTransaction,
        Inventory,
        Vehicle,
        Supplier,
        Warehouse,
        Camp,
        ResourceType,
        RoadEdge,
        RoadNode,
        FloodZone,
        Alert,
        WeatherReading,
        SimState,
        Scenario,
    ]:
        db.query(model).delete()
    db.flush()


def seed_database(db: Session, *, force_reset: bool = False) -> SimState:
    existing = db.query(SimState).first()
    if existing and not force_reset:
        return existing

    if force_reset:
        clear_all_tables(db)

    data = load_seed_json()
    settings = get_settings()
    sc = data["scenario"]

    scenario = Scenario(
        id=sc["id"],
        name=sc["name"],
        region=sc["region"],
        description=sc["description"],
        center_lat=sc["center_lat"],
        center_lng=sc["center_lng"],
        timeline_json=json.dumps(sc["timeline"]),
    )
    db.add(scenario)

    sim_state = SimState(
        id=1,
        scenario_id=sc["id"],
        clock_min=0.0,
        speed=1.0,
        status="READY",
        seed=settings.sim_seed,
        autonomy_mode="AUTONOMOUS",
        weather_mode=settings.weather_mode,
        fired_events_json="[]",
    )
    db.add(sim_state)

    iw = data["initial_weather"]
    db.add(
        WeatherReading(
            sim_time_min=0.0,
            rainfall_mm_hr=iw["rainfall_mm_hr"],
            wind_kmh=iw["wind_kmh"],
            river_level_m=iw["river_level_m"],
            forecast_summary=iw["forecast_summary"],
            risk_level=iw["risk_level"],
            source="SIMULATED",
            confidence=0.95,
        )
    )

    for n in data["nodes"]:
        db.add(RoadNode(**n))

    for e in data["edges"]:
        db.add(
            RoadEdge(
                id=e["id"],
                name=e["name"],
                from_node_id=e["from_node_id"],
                to_node_id=e["to_node_id"],
                geometry_json=json.dumps(e["geometry"]),
                distance_km=e["distance_km"],
                speed_kmh=e["speed_kmh"],
                mode=e["mode"],
                water_depth_m=e["water_depth_m"],
                status=e["status"],
                source=e["source"],
                reason=e["reason"],
                confidence=e["confidence"],
            )
        )

    for fz in data["flood_zones"]:
        db.add(
            FloodZone(
                id=fz["id"],
                name=fz["name"],
                severity=fz["severity"],
                stage=fz["stage"],
                active=fz["active"],
                polygon_geojson=json.dumps({"type": "Polygon", "coordinates": fz["coordinates"]}),
                source="SIMULATED",
                confidence=0.92,
            )
        )

    for r in data["resources"]:
        db.add(ResourceType(**r))

    for c in data["camps"]:
        db.add(
            Camp(
                id=c["id"],
                name=c["name"],
                node_id=c["node_id"],
                lat=c["lat"],
                lng=c["lng"],
                population=c["population"],
                medical_cases=c["medical_cases"],
                vulnerable_count=c["vulnerable_count"],
                severity=c["severity"],
                needs_alternative_access=False,
                status="ACTIVE",
            )
        )
        for res_id, qty in c["on_hand"].items():
            db.add(
                Inventory(
                    owner_type="CAMP",
                    owner_id=c["id"],
                    resource_id=res_id,
                    on_hand=float(qty),
                    reserved=0.0,
                    reorder_level=0.0,
                )
            )
            db.add(
                InventoryTransaction(
                    owner_type="CAMP",
                    owner_id=c["id"],
                    resource_id=res_id,
                    delta_on_hand=float(qty),
                    delta_reserved=0.0,
                    reason="INITIAL_SEED",
                    reference_id="seed",
                    sim_time_min=0.0,
                )
            )

    for w in data["warehouses"]:
        db.add(
            Warehouse(
                id=w["id"],
                name=w["name"],
                node_id=w["node_id"],
                lat=w["lat"],
                lng=w["lng"],
                capacity_m3=w["capacity_m3"],
                has_jetty=w["has_jetty"],
            )
        )
        for res_id, inv_cfg in w["inventory"].items():
            qty = float(inv_cfg["on_hand"])
            db.add(
                Inventory(
                    owner_type="WAREHOUSE",
                    owner_id=w["id"],
                    resource_id=res_id,
                    on_hand=qty,
                    reserved=0.0,
                    reorder_level=float(inv_cfg["reorder_level"]),
                )
            )
            db.add(
                InventoryTransaction(
                    owner_type="WAREHOUSE",
                    owner_id=w["id"],
                    resource_id=res_id,
                    delta_on_hand=qty,
                    delta_reserved=0.0,
                    reason="INITIAL_SEED",
                    reference_id="seed",
                    sim_time_min=0.0,
                )
            )

    for s in data["suppliers"]:
        db.add(
            Supplier(
                id=s["id"],
                name=s["name"],
                node_id=s["node_id"],
                lat=s["lat"],
                lng=s["lng"],
                lead_time_min=s["lead_time_min"],
                reliability=s["reliability"],
            )
        )
        for res_id, qty in s["stock"].items():
            db.add(
                Inventory(
                    owner_type="SUPPLIER",
                    owner_id=s["id"],
                    resource_id=res_id,
                    on_hand=float(qty),
                    reserved=0.0,
                    reorder_level=0.0,
                )
            )

    for v in data["vehicles"]:
        db.add(
            Vehicle(
                id=v["id"],
                name=v["name"],
                vehicle_type=v["vehicle_type"],
                capacity_kg=v["capacity_kg"],
                capacity_m3=v["capacity_m3"],
                max_wading_depth_m=v["max_wading_depth_m"],
                mode=v["mode"],
                home_node_id=v["home_node_id"],
                current_node_id=v["home_node_id"],
                lat=v["lat"],
                lng=v["lng"],
                status="IDLE",
                current_delivery_id=None,
            )
        )

    db.commit()
    return sim_state
