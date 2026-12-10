from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from sqlalchemy.orm import Session

from app.agents.weather import raise_dedup_alert
from app.models.domain import (
    AllocationDecision,
    Inventory,
    ResourceType,
    SimState,
    Supplier,
    Warehouse,
)
from app.services.allocation import propose_replenishments
from app.services.orders import create_order_with_deliveries
from app.services.routing import RouteResult


@dataclass
class _LoadPlanAdapter:
    vehicle_id: str
    warehouse_id: str
    camp_id: str
    cargo: dict[str, float]
    route: RouteResult


def validate_and_commit_plan(
    db: Session,
    *,
    run_id: str,
    allocation_plan: dict,
    vehicle_plan: dict,
    route_assessment: dict,
    iteration: int,
    max_iterations: int,
    rainfall_mm_hr: float,
    sim_time_min: float,
) -> dict:
    plans = allocation_plan.get("plans", [])
    total_unmet = allocation_plan.get("total_unmet", {})
    demands = allocation_plan.get("demands", {})
    assigned_by_camp: dict[str, list[dict]] = vehicle_plan.get("assigned_by_camp", {})
    unassigned_slices: list[dict] = vehicle_plan.get("unassigned_slices", [])

    # Check if there are conflicts that can be resolved by constraining warehouses and re-running
    conflicts: list[dict] = []
    if unassigned_slices and iteration < max_iterations:
        for sl in unassigned_slices:
            conflicts.append(
                {
                    "type": "VEHICLE_UNAVAILABLE",
                    "camp_id": sl["camp_id"],
                    "warehouse_id": sl["warehouse_id"],
                    "detail": sl["reason"],
                }
            )
        return {
            "committed": False,
            "conflicts": conflicts,
            "orders_created": 0,
            "deliveries_created": 0,
            "replenishments_created": 0,
        }

    sim = db.query(SimState).first()
    autonomy_mode = sim.autonomy_mode if sim else "AUTONOMOUS"

    # Verify stock availability before committing
    wh_avail = {
        (i.owner_id, i.resource_id): max(0.0, i.on_hand - i.reserved)
        for i in db.query(Inventory).filter(Inventory.owner_type == "WAREHOUSE").all()
    }

    # Clear old AllocationDecision rows for this run_id if any, and record latest decisions
    db.query(AllocationDecision).delete()

    orders_created = 0
    deliveries_created = 0

    for plan in plans:
        camp_id = plan["camp_id"]
        camp_loads_raw = assigned_by_camp.get(camp_id, [])

        # Filter loads to ensure stock is still available
        valid_loads: list[_LoadPlanAdapter] = []
        for ld in camp_loads_raw:
            wid = ld["warehouse_id"]
            adjusted_cargo: dict[str, float] = {}
            for rid, qty in ld["cargo"].items():
                avail = wh_avail.get((wid, rid), 0.0)
                give = min(avail, qty)
                if give > 0:
                    adjusted_cargo[rid] = round(give, 2)
                    wh_avail[(wid, rid)] = round(avail - give, 2)
            if adjusted_cargo:
                r = ld["route"]
                valid_loads.append(
                    _LoadPlanAdapter(
                        vehicle_id=ld["vehicle_id"],
                        warehouse_id=wid,
                        camp_id=camp_id,
                        cargo=adjusted_cargo,
                        route=RouteResult(
                            route_nodes=r["route_nodes"],
                            route_edges=r["route_edges"],
                            geometry=r["geometry"],
                            distance_km=r["distance_km"],
                            travel_min=r["travel_min"],
                            eta_min=r["eta_min"],
                            risk_level=r["risk_level"],
                            avoid_reason=r["avoid_reason"],
                            alternative=r.get("alternative"),
                        ),
                    )
                )

        if valid_loads:
            req_items = demands.get(camp_id, {}).get("net_need", {})
            _order, dels = create_order_with_deliveries(
                db,
                camp_id=camp_id,
                priority_score=plan["priority_score"],
                requested_items=req_items,
                unmet_items=plan.get("unmet", {}),
                load_plans=valid_loads,
                autonomy_mode=autonomy_mode,
                sim_time_min=sim_time_min,
            )
            orders_created += 1
            deliveries_created += len(dels)

        db.add(
            AllocationDecision(
                id=f"alloc-{uuid.uuid4().hex[:8]}",
                run_id=run_id,
                camp_id=camp_id,
                factors_json=json.dumps(plan["factors"]),
                weights_json=json.dumps(plan["weights"]),
                score=plan["priority_score"],
                rank=plan["rank"],
                chosen_warehouse_id=plan.get("chosen_warehouse_id"),
                rejected_options_json=json.dumps(plan.get("rejected_options", [])),
                allocated_json=json.dumps(plan.get("total_allocated", {})),
                unmet_json=json.dumps(plan.get("unmet", {})),
                explanation=plan.get("explanation", ""),
                narrative_source="Rule-based",
            )
        )

    # Trigger supplier replenishments for unmet needs
    warehouses = db.query(Warehouse).all()
    suppliers = db.query(Supplier).all()
    resources = db.query(ResourceType).all()
    reps = propose_replenishments(
        db,
        total_unmet=total_unmet,
        warehouses=warehouses,
        suppliers=suppliers,
        resources=resources,
        rainfall_mm_hr=rainfall_mm_hr,
        sim_time_min=sim_time_min,
    )

    # Escalate any remaining unassigned slices or isolated camps
    for sl in unassigned_slices:
        raise_dedup_alert(
            db,
            dedup_key=f"unassigned-{sl['camp_id']}-{sl['warehouse_id']}",
            severity="HIGH",
            region=sl["camp_id"],
            title=f"Vehicle Capacity Shortage for {sl['camp_id']}",
            message=f"Could not assign vehicle from {sl['warehouse_id']}: {sl['reason']}",
            source="SIMULATED",
            sim_time_min=sim_time_min,
        )

    db.flush()
    return {
        "committed": True,
        "conflicts": [],
        "orders_created": orders_created,
        "deliveries_created": deliveries_created,
        "replenishments_created": len(reps),
        "replenishment_ids": [r.id for r in reps],
        "isolated_camps": route_assessment.get("isolated_camps", []),
    }
