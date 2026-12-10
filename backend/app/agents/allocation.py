from __future__ import annotations

from dataclasses import asdict
from sqlalchemy.orm import Session

from app.models.domain import Camp, ResourceType, Warehouse
from app.services.allocation import run_two_pass_allocation
from app.services.demand import compute_camp_demand
from app.services.priority import compute_camp_priorities


def run_allocation_agent(
    db: Session,
    *,
    best_travel_minutes: dict[str, float | None],
    rainfall_mm_hr: float,
    excluded_warehouses: dict[str, list[str]] | None = None,
) -> dict:
    camps = db.query(Camp).all()
    warehouses = db.query(Warehouse).all()
    resources = db.query(ResourceType).all()

    demands = {c.id: compute_camp_demand(db, c, resources) for c in camps}
    priorities = compute_camp_priorities(camps, demands, resources, best_travel_minutes)

    excl_sets = {k: set(v) for k, v in (excluded_warehouses or {}).items()}
    plans, total_unmet = run_two_pass_allocation(
        db,
        priorities=priorities,
        demands=demands,
        camps=camps,
        warehouses=warehouses,
        resources=resources,
        rainfall_mm_hr=rainfall_mm_hr,
        excluded_warehouses=excl_sets,
    )

    return {
        "plans": [asdict(p) for p in plans],
        "total_unmet": total_unmet,
        "demands": {cid: asdict(d) for cid, d in demands.items()},
    }
