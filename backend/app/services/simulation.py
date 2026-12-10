from __future__ import annotations

import asyncio
import json
import threading
from typing import Any
from sqlalchemy.orm import Session

from app.agents.graph import run_planning_workflow
from app.agents.weather import classify_weather_risk, raise_dedup_alert
from app.db.session import SessionLocal
from app.models.domain import (
    AgentMessage,
    AgentRun,
    Alert,
    AllocationDecision,
    Camp,
    Delivery,
    FloodZone,
    Inventory,
    OrderItem,
    ReliefOrder,
    ReplenishmentOrder,
    ResourceType,
    RoadEdge,
    RoadNode,
    Scenario,
    SimState,
    Vehicle,
    Warehouse,
    WeatherReading,
)
from app.services.demand import compute_camp_demand
from app.services.inventory import credit_stock
from app.services.llm import generate_summary_narrative
from app.services.orders import transition_delivery

SIM_MIN_PER_REAL_SEC = 2.0


def _interpolate_polyline(coords: list[list[float]], progress_pct: float) -> tuple[float, float]:
    if not coords:
        return 26.158, 91.742
    if len(coords) == 1 or progress_pct <= 0:
        return coords[0][0], coords[0][1]
    if progress_pct >= 100:
        return coords[-1][0], coords[-1][1]

    t = (progress_pct / 100.0) * (len(coords) - 1)
    idx = min(len(coords) - 2, int(t))
    frac = t - idx
    lat = coords[idx][0] + (coords[idx + 1][0] - coords[idx][0]) * frac
    lng = coords[idx][1] + (coords[idx + 1][1] - coords[idx][1]) * frac
    return round(lat, 6), round(lng, 6)


def step_simulation(db: Session, delta_sim_min: float = 2.0) -> dict[str, Any]:
    """Advance the simulation by `delta_sim_min` simulated minutes deterministically."""
    sim = db.query(SimState).first()
    if not sim:
        return {"clock_min": 0.0, "events_fired": [], "replanned": False}

    scenario = db.query(Scenario).filter(Scenario.id == sim.scenario_id).first()
    timeline: list[dict] = json.loads(scenario.timeline_json or "[]") if scenario else []
    fired: list[str] = json.loads(sim.fired_events_json or "[]")

    sim.clock_min = round(sim.clock_min + delta_sim_min, 2)
    now_min = sim.clock_min

    events_fired: list[str] = []
    replan_triggers: list[str] = []

    # If starting from 0 and no agent run yet, trigger initial baseline assessment
    if now_min <= delta_sim_min + 0.01 and db.query(AgentRun).count() == 0:
        replan_triggers.append("INITIAL_SITUATION_ASSESSMENT")

    # 1. Process due timeline events
    for evt in timeline:
        eid = evt["id"]
        if eid in fired or now_min < evt["at_min"]:
            continue
        fired.append(eid)
        events_fired.append(evt["title"])
        etype = evt["type"]

        if etype == "WEATHER_UPDATE":
            rain = evt["rainfall_mm_hr"]
            wind = evt["wind_kmh"]
            river = evt["river_level_m"]
            risk = classify_weather_risk(rain, river, wind)
            db.add(
                WeatherReading(
                    sim_time_min=now_min,
                    rainfall_mm_hr=rain,
                    wind_kmh=wind,
                    river_level_m=river,
                    forecast_summary=evt["forecast_summary"],
                    risk_level=risk,
                    source="SIMULATED",
                    confidence=0.95,
                )
            )
            raise_dedup_alert(
                db,
                dedup_key=f"evt-{eid}",
                severity=risk if risk in ("CRITICAL", "HIGH") else "WARNING",
                region="Guwahati Brahmaputra Basin",
                title=evt["title"],
                message=evt["forecast_summary"],
                source="SIMULATED",
                sim_time_min=now_min,
            )
            replan_triggers.append(f"WEATHER_ESCALATION:{eid}")

        elif etype in ("FLOOD_EXPAND", "ROAD_FAILURE"):
            for zid in evt.get("activate_zones", []):
                fz = db.query(FloodZone).filter(FloodZone.id == zid).first()
                if fz:
                    fz.active = True
            for ru in evt.get("road_updates", []):
                edge = db.query(RoadEdge).filter(RoadEdge.id == ru["edge_id"]).first()
                if edge:
                    edge.status = ru["status"]
                    edge.water_depth_m = ru.get("water_depth_m", edge.water_depth_m)
                    edge.reason = ru.get("reason", edge.reason)
            raise_dedup_alert(
                db,
                dedup_key=f"evt-{eid}",
                severity="CRITICAL" if etype == "ROAD_FAILURE" else "HIGH",
                region="Guwahati Road Network",
                title=evt["title"],
                message=f"{len(evt.get('road_updates', []))} road segments updated.",
                source="SIMULATED",
                sim_time_min=now_min,
            )
            if evt.get("trigger_replan", True):
                replan_triggers.append(f"{etype}:{eid}")

        elif etype == "SUPPLIER_ARRIVAL":
            pending_reps = (
                db.query(ReplenishmentOrder)
                .filter(ReplenishmentOrder.status.in_(["ORDERED", "IN_TRANSIT"]))
                .all()
            )
            for rep in pending_reps:
                rep.status = "ARRIVED"
                credit_stock(
                    db,
                    owner_type="WAREHOUSE",
                    owner_id=rep.warehouse_id,
                    resource_id=rep.resource_id,
                    quantity=rep.quantity,
                    reason="SUPPLIER_REPLENISHMENT_ARRIVED",
                    reference_id=rep.id,
                    sim_time_min=now_min,
                )
            if pending_reps:
                raise_dedup_alert(
                    db,
                    dedup_key=f"evt-{eid}",
                    severity="INFO",
                    region="Regional Supply",
                    title=evt["title"],
                    message=f"{len(pending_reps)} replenishment order(s) arrived at depots.",
                    source="SIMULATED",
                    sim_time_min=now_min,
                )
                replan_triggers.append("SUPPLIER_ARRIVAL")

    sim.fired_events_json = json.dumps(fired)

    # 2. Also check any replenishment orders whose eta_min has elapsed
    due_reps = (
        db.query(ReplenishmentOrder)
        .filter(
            ReplenishmentOrder.status.in_(["ORDERED", "IN_TRANSIT"]),
            ReplenishmentOrder.eta_min <= now_min,
        )
        .all()
    )
    for rep in due_reps:
        rep.status = "ARRIVED"
        credit_stock(
            db,
            owner_type="WAREHOUSE",
            owner_id=rep.warehouse_id,
            resource_id=rep.resource_id,
            quantity=rep.quantity,
            reason="SUPPLIER_REPLENISHMENT_ARRIVED",
            reference_id=rep.id,
            sim_time_min=now_min,
        )
        replan_triggers.append(f"REPLENISHMENT_ARRIVED:{rep.id}")

    # 3. Advance LOADING -> EN_ROUTE
    loading_dels = db.query(Delivery).filter(Delivery.status == "LOADING").all()
    for d in loading_dels:
        if now_min >= d.created_sim_min + 2.0:
            transition_delivery(db, d, "EN_ROUTE", now_min, note="Vehicle departed depot")

    # 4. Advance EN_ROUTE deliveries and interpolate vehicle coordinates
    en_route_dels = db.query(Delivery).filter(Delivery.status == "EN_ROUTE").all()
    for d in en_route_dels:
        travel_span = max(8.0, d.eta_min)
        step_pct = (delta_sim_min / travel_span) * 100.0
        d.progress_pct = min(100.0, round(d.progress_pct + step_pct, 2))
        geom = json.loads(d.route_geometry_json or "[]")
        veh = db.query(Vehicle).filter(Vehicle.id == d.vehicle_id).first()
        if veh and geom:
            lat, lng = _interpolate_polyline(geom, d.progress_pct)
            veh.lat = lat
            veh.lng = lng
        if d.progress_pct >= 100.0:
            transition_delivery(db, d, "DELIVERED", now_min, note="Arrived at camp")
            if now_min < 50.0:
                replan_triggers.append("FLEET_AVAILABLE_FOR_NEXT_WAVE")

    # 5. Advance RETURNING vehicles back to home depot
    returning_vehs = db.query(Vehicle).filter(Vehicle.status == "RETURNING").all()
    node_map = {n.id: n for n in db.query(RoadNode).all()}
    for veh in returning_vehs:
        home = node_map.get(veh.home_node_id)
        if home:
            veh.current_node_id = home.id
            veh.lat = home.lat
            veh.lng = home.lng
        if veh.current_delivery_id:
            d = db.query(Delivery).filter(Delivery.id == veh.current_delivery_id).first()
            if d and d.status in ("CANCELLED", "FAILED"):
                cargo = json.loads(d.cargo_json or "{}")
                for rid, qty in cargo.items():
                    credit_stock(
                        db,
                        owner_type="WAREHOUSE",
                        owner_id=d.warehouse_id,
                        resource_id=rid,
                        quantity=qty,
                        reason="RETURNED_CARGO_RESTOCK",
                        reference_id=d.id,
                        sim_time_min=now_min,
                    )
            veh.current_delivery_id = None
        veh.status = "IDLE"

    db.commit()

    # 6. Coalesced replan if any triggers fired
    replanned = False
    if replan_triggers:
        merged_trigger = ", ".join(dict.fromkeys(replan_triggers))
        run_planning_workflow(db, trigger=merged_trigger, sim_time_min=now_min)
        replanned = True

    # 7. Check completion
    active_deliveries = (
        db.query(Delivery)
        .filter(Delivery.status.in_(["PROPOSED", "APPROVED", "RESERVED", "LOADING", "EN_ROUTE", "REROUTING"]))
        .count()
    )
    if now_min >= 56.0 and active_deliveries == 0 and len(fired) >= len(timeline):
        sim = db.query(SimState).first()
        if sim:
            sim.status = "COMPLETED"
            db.commit()

    return {
        "clock_min": now_min,
        "events_fired": events_fired,
        "replanned": replanned,
        "replan_triggers": replan_triggers,
    }


def build_summary_report(db: Session) -> dict[str, Any]:
    camps = db.query(Camp).all()
    resources = db.query(ResourceType).all()
    deliveries = db.query(Delivery).all()
    orders = db.query(ReliefOrder).all()
    order_items = db.query(OrderItem).all()
    alerts = db.query(Alert).all()
    runs = db.query(AgentRun).all()
    sim = db.query(SimState).first()

    delivered = [d for d in deliveries if d.status == "DELIVERED"]
    rerouted_count = sum(
        1 for d in deliveries
        if any(h.get("status") == "REROUTED" for h in json.loads(d.status_history_json or "[]"))
    )

    items_delivered: dict[str, float] = {}
    for d in delivered:
        cargo = json.loads(d.cargo_json or "{}")
        for rid, qty in cargo.items():
            items_delivered[rid] = round(items_delivered.get(rid, 0.0) + float(qty), 2)

    avg_eta = round(sum(d.eta_min for d in delivered) / len(delivered), 1) if delivered else 0.0

    # Compute current camp coverage
    camp_coverages: list[dict] = []
    total_gross = 0.0
    total_on_hand = 0.0
    unmet_by_resource: dict[str, float] = {}

    for c in camps:
        dem = compute_camp_demand(db, c, resources)
        g_sum = sum(dem.gross_demand.values())
        oh_sum = sum(min(dem.gross_demand.get(k, 0.0), dem.on_hand.get(k, 0.0)) for k in dem.gross_demand)
        cov_pct = round((oh_sum / g_sum) * 100.0, 1) if g_sum > 0 else 100.0
        total_gross += g_sum
        total_on_hand += oh_sum
        camp_coverages.append(
            {
                "camp_id": c.id,
                "name": c.name,
                "population": c.population,
                "severity": c.severity,
                "coverage_pct": cov_pct,
                "needs_alternative_access": c.needs_alternative_access,
            }
        )
        for rid, need in dem.net_need.items():
            if need > 0:
                unmet_by_resource[rid] = round(unmet_by_resource.get(rid, 0.0) + need, 2)

    overall_cov = round((total_on_hand / total_gross) * 100.0, 1) if total_gross > 0 else 100.0
    people_reached = sum(c.population for c in camps if any(d.camp_id == c.id for d in delivered))

    next_actions: list[str] = []
    if unmet_by_resource:
        next_actions.append(
            "Dispatch incoming replenishment stock for remaining unmet needs: "
            + ", ".join(f"{k}={v}" for k, v in unmet_by_resource.items())
        )
    isolated = [c.name for c in camps if c.needs_alternative_access]
    if isolated:
        next_actions.append(f"Maintain water/air bridge for isolated camps: {', '.join(isolated)}")
    active_alerts = [a for a in alerts if a.status == "ACTIVE"]
    if active_alerts:
        next_actions.append(f"Review and resolve {len(active_alerts)} active operational alert(s).")
    if not next_actions:
        next_actions.append("Continue monitoring river levels and maintain depot reorder buffers.")

    fallback_exec = (
        f"At T+{sim.clock_min if sim else 0:.0f}m, ReliefGrid completed {len(delivered)}/{len(deliveries)} "
        f"deliveries reaching {people_reached:,} people ({overall_cov}% 24h demand coverage) "
        f"with {rerouted_count} live reroute(s) around flood-blocked corridors."
    )
    narr = generate_summary_narrative(
        {
            "sim_time_min": sim.clock_min if sim else 0.0,
            "deliveries_completed": len(delivered),
            "deliveries_total": len(deliveries),
            "people_reached": people_reached,
            "overall_coverage_pct": overall_cov,
            "reroutes_executed": rerouted_count,
            "unmet_needs": unmet_by_resource,
        },
        fallback_exec,
    )

    return {
        "scenario_status": sim.status if sim else "READY",
        "sim_time_min": sim.clock_min if sim else 0.0,
        "people_total": sum(c.population for c in camps),
        "people_reached": people_reached,
        "overall_coverage_pct": overall_cov,
        "orders_total": len(orders),
        "deliveries_total": len(deliveries),
        "deliveries_completed": len(delivered),
        "reroutes_executed": rerouted_count,
        "avg_delivery_eta_min": avg_eta,
        "items_delivered": items_delivered,
        "unmet_needs": unmet_by_resource,
        "camp_coverages": camp_coverages,
        "agent_runs_count": len(runs),
        "next_actions": next_actions,
        "narrative_source": narr.source,
        "executive_summary": narr.text,
    }


class SimulationManager:
    """Manages background simulation loop, serialized mutations, and SSE subscribers."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: list[asyncio.Queue[str]] = []
        self._task: asyncio.Task | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    def subscribe(self) -> asyncio.Queue[str]:
        q: asyncio.Queue[str] = asyncio.Queue(maxsize=50)
        self._subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[str]) -> None:
        if q in self._subscribers:
            self._subscribers.remove(q)

    def broadcast(self, event_type: str, data: dict[str, Any]) -> None:
        payload = f"event: {event_type}\ndata: {json.dumps(data)}\n\n"
        for q in list(self._subscribers):
            try:
                if q.full():
                    q.get_nowait()
                q.put_nowait(payload)
            except Exception:
                pass

    def run_step_locked(self, delta_sim_min: float = 2.0) -> dict[str, Any]:
        with self._lock:
            db = SessionLocal()
            try:
                res = step_simulation(db, delta_sim_min=delta_sim_min)
                self.broadcast("sim_tick", res)
                return res
            finally:
                db.close()

    def trigger_replan_locked(self, trigger: str) -> dict[str, Any]:
        with self._lock:
            db = SessionLocal()
            try:
                sim = db.query(SimState).first()
                now_min = sim.clock_min if sim else 0.0
                res = run_planning_workflow(db, trigger=trigger, sim_time_min=now_min)
                self.broadcast("agent_run", {"run_id": res["run_id"], "trigger": trigger, "status": res["status"]})
                return res
            finally:
                db.close()

    async def _ticker_loop(self) -> None:
        while True:
            await asyncio.sleep(1.0)
            try:
                db = SessionLocal()
                try:
                    sim = db.query(SimState).first()
                    running = bool(sim and sim.status == "RUNNING")
                    speed = sim.speed if sim else 1.0
                finally:
                    db.close()

                if running:
                    delta = SIM_MIN_PER_REAL_SEC * speed
                    await asyncio.to_thread(self.run_step_locked, delta)
            except asyncio.CancelledError:
                break
            except Exception:
                pass

    def start_background(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._ticker_loop())

    def stop_background(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()


sim_manager = SimulationManager()
