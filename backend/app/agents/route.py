from __future__ import annotations

from sqlalchemy.orm import Session

from app.agents.state import RouteAssessmentOutput
from app.agents.weather import raise_dedup_alert
from app.models.domain import Camp, RoadEdge, Warehouse
from app.services.allocation import best_route_between
from app.services.orders import reevaluate_active_deliveries


def run_route_agent(
    db: Session,
    *,
    rainfall_mm_hr: float,
    sim_time_min: float,
    reroute_deliveries: bool = True,
) -> RouteAssessmentOutput:
    camps = db.query(Camp).all()
    warehouses = db.query(Warehouse).all()
    edges = db.query(RoadEdge).all()

    blocked_count = sum(1 for e in edges if e.status == "BLOCKED")
    risky_count = sum(1 for e in edges if e.status == "RISKY")

    rerouted: list[dict] = []
    if reroute_deliveries:
        rerouted = reevaluate_active_deliveries(
            db, rainfall_mm_hr=rainfall_mm_hr, sim_time_min=sim_time_min
        )

    best_travel: dict[str, float | None] = {}
    isolated: list[str] = []

    for c in camps:
        best: float | None = None
        for w in warehouses:
            r = best_route_between(
                db,
                w.node_id,
                c.node_id,
                has_jetty=w.has_jetty,
                rainfall_mm_hr=rainfall_mm_hr,
            )
            if r is not None and (best is None or r[1] < best):
                best = r[1]
        best_travel[c.id] = round(best, 2) if best is not None else None
        if best is None:
            c.needs_alternative_access = True
            isolated.append(c.id)
            raise_dedup_alert(
                db,
                dedup_key=f"isolated-{c.id}",
                severity="CRITICAL",
                region=c.name,
                title=f"Camp Isolated: {c.name}",
                message=f"No safe road or water route to {c.name}. Flagged NEEDS_ALTERNATIVE_ACCESS.",
                source="SIMULATED",
                sim_time_min=sim_time_min,
            )
        else:
            c.needs_alternative_access = False

    db.flush()
    return RouteAssessmentOutput(
        best_travel_minutes=best_travel,
        isolated_camps=isolated,
        rerouted_deliveries=rerouted,
        blocked_edge_count=blocked_count,
        risky_edge_count=risky_count,
    )
