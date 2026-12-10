from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.domain import Camp, ResourceType, Vehicle, Warehouse
from app.services.fleet import assign_vehicles_for_slice


def run_vehicle_agent(
    db: Session,
    *,
    allocation_plans: list[dict],
    rainfall_mm_hr: float,
) -> dict:
    camps = {c.id: c for c in db.query(Camp).all()}
    warehouses = {w.id: w for w in db.query(Warehouse).all()}
    vehicles = db.query(Vehicle).all()
    resources = db.query(ResourceType).all()

    busy_ids: set[str] = set()
    assigned_by_camp: dict[str, list[dict]] = {}
    unassigned_slices: list[dict] = []

    for plan in allocation_plans:
        camp_id = plan["camp_id"]
        camp = camps.get(camp_id)
        if not camp:
            continue
        by_wh: dict[str, dict[str, float]] = plan.get("allocated_by_warehouse", {})
        if not by_wh:
            continue

        camp_loads: list[dict] = []
        for wh_id, items in by_wh.items():
            wh = warehouses.get(wh_id)
            if not wh or not items:
                continue
            lps, unassigned = assign_vehicles_for_slice(
                db,
                warehouse=wh,
                camp_id=camp_id,
                camp_node_id=camp.node_id,
                items=items,
                vehicles=vehicles,
                resources=resources,
                rainfall_mm_hr=rainfall_mm_hr,
                busy_vehicle_ids=busy_ids,
            )
            for lp in lps:
                camp_loads.append(
                    {
                        "vehicle_id": lp.vehicle_id,
                        "warehouse_id": lp.warehouse_id,
                        "camp_id": lp.camp_id,
                        "cargo": lp.cargo,
                        "weight_kg": lp.weight_kg,
                        "volume_m3": lp.volume_m3,
                        "route": {
                            "route_nodes": lp.route.route_nodes,
                            "route_edges": lp.route.route_edges,
                            "geometry": lp.route.geometry,
                            "distance_km": lp.route.distance_km,
                            "travel_min": lp.route.travel_min,
                            "eta_min": lp.route.eta_min,
                            "risk_level": lp.route.risk_level,
                            "avoid_reason": lp.route.avoid_reason,
                            "alternative": lp.route.alternative,
                        },
                    }
                )
            if unassigned:
                unassigned_slices.append(
                    {
                        "camp_id": camp_id,
                        "warehouse_id": wh_id,
                        "unassigned_items": unassigned,
                        "reason": "No idle vehicle with safe route and capacity available",
                    }
                )
        if camp_loads:
            assigned_by_camp[camp_id] = camp_loads

    idle_remaining = sum(1 for v in vehicles if v.status == "IDLE" and v.id not in busy_ids)
    return {
        "assigned_by_camp": assigned_by_camp,
        "unassigned_slices": unassigned_slices,
        "vehicles_dispatched": len(busy_ids),
        "idle_remaining": idle_remaining,
    }
