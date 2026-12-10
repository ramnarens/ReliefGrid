from __future__ import annotations

import asyncio
import json
import uuid
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.agents.graph import run_planning_workflow
from app.db.session import get_db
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
    Supplier,
    Vehicle,
    Warehouse,
    WeatherReading,
)
from app.schemas.api import (
    AgentRunRequest,
    AutonomyRequest,
    InventoryAdjustRequest,
    OrderCreateRequest,
    ReplenishmentCreateRequest,
    RoadActionRequest,
    SpeedRequest,
)
from app.services.inventory import InventoryError, adjust_stock
from app.services.orders import OrderTransitionError, reevaluate_active_deliveries, transition_delivery
from app.services.planning_config import PLANNING_ASSUMPTIONS_NOTE, PRIORITY_WEIGHTS
from app.services.seed import seed_database
from app.services.simulation import build_summary_report, sim_manager

router = APIRouter(prefix="/api")


def _parse_json(raw: str | None, default: object) -> object:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _err(status: int, code: str, message: str, details: object = None) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message, "details": details})


def _serialize_camp(camp: Camp, inv_rows: list[Inventory]) -> dict:
    stock = {r.resource_id: round(r.on_hand, 2) for r in inv_rows}
    return {
        "id": camp.id,
        "name": camp.name,
        "node_id": camp.node_id,
        "lat": camp.lat,
        "lng": camp.lng,
        "population": camp.population,
        "medical_cases": camp.medical_cases,
        "vulnerable_count": camp.vulnerable_count,
        "severity": camp.severity,
        "needs_alternative_access": camp.needs_alternative_access,
        "status": camp.status,
        "on_hand": stock,
    }


def _serialize_warehouse(wh: Warehouse, inv_rows: list[Inventory], res_map: dict[str, ResourceType]) -> dict:
    items = []
    used_m3 = 0.0
    for r in inv_rows:
        rt = res_map.get(r.resource_id)
        if rt:
            used_m3 += r.on_hand * rt.m3_per_unit
        items.append(
            {
                "resource_id": r.resource_id,
                "on_hand": round(r.on_hand, 2),
                "reserved": round(r.reserved, 2),
                "available": round(max(0.0, r.on_hand - r.reserved), 2),
                "reorder_level": round(r.reorder_level, 2),
            }
        )
    return {
        "id": wh.id,
        "name": wh.name,
        "node_id": wh.node_id,
        "lat": wh.lat,
        "lng": wh.lng,
        "capacity_m3": wh.capacity_m3,
        "used_m3": round(used_m3, 2),
        "has_jetty": wh.has_jetty,
        "inventory": items,
    }


def _serialize_edge(e: RoadEdge) -> dict:
    return {
        "id": e.id,
        "name": e.name,
        "from_node_id": e.from_node_id,
        "to_node_id": e.to_node_id,
        "geometry": _parse_json(e.geometry_json, []),
        "distance_km": e.distance_km,
        "speed_kmh": e.speed_kmh,
        "mode": e.mode,
        "water_depth_m": e.water_depth_m,
        "status": e.status,
        "source": e.source,
        "reason": e.reason,
        "observed_at": e.observed_at.isoformat() if e.observed_at else None,
        "confidence": e.confidence,
    }


def _serialize_delivery(d: Delivery) -> dict:
    return {
        "id": d.id,
        "order_id": d.order_id,
        "vehicle_id": d.vehicle_id,
        "warehouse_id": d.warehouse_id,
        "camp_id": d.camp_id,
        "route_nodes": _parse_json(d.route_nodes_json, []),
        "route_edges": _parse_json(d.route_edges_json, []),
        "route_geometry": _parse_json(d.route_geometry_json, []),
        "alternative_route": _parse_json(d.alternative_route_json, {}),
        "total_distance_km": d.total_distance_km,
        "eta_min": round(d.eta_min, 1),
        "progress_pct": round(d.progress_pct, 1),
        "status": d.status,
        "risk_level": d.risk_level,
        "avoid_reason": d.avoid_reason,
        "status_history": _parse_json(d.status_history_json, []),
        "cargo": _parse_json(d.cargo_json, {}),
        "created_sim_min": d.created_sim_min,
    }


def build_snapshot(db: Session) -> dict:
    sim = db.query(SimState).first()
    if not sim:
        sim = seed_database(db)
    scenario = db.query(Scenario).filter(Scenario.id == sim.scenario_id).first()
    weather = db.query(WeatherReading).order_by(WeatherReading.id.desc()).first()
    weather_history = db.query(WeatherReading).order_by(WeatherReading.id.asc()).all()
    resources = db.query(ResourceType).all()
    res_map = {r.id: r for r in resources}
    invs = db.query(Inventory).all()

    camp_inv: dict[str, list[Inventory]] = {}
    wh_inv: dict[str, list[Inventory]] = {}
    sup_inv: dict[str, list[Inventory]] = {}
    for inv in invs:
        if inv.owner_type == "CAMP":
            camp_inv.setdefault(inv.owner_id, []).append(inv)
        elif inv.owner_type == "WAREHOUSE":
            wh_inv.setdefault(inv.owner_id, []).append(inv)
        elif inv.owner_type == "SUPPLIER":
            sup_inv.setdefault(inv.owner_id, []).append(inv)

    camps = db.query(Camp).all()
    warehouses = db.query(Warehouse).all()
    suppliers = db.query(Supplier).all()
    vehicles = db.query(Vehicle).all()
    nodes = db.query(RoadNode).all()
    edges = db.query(RoadEdge).all()
    flood_zones = db.query(FloodZone).all()
    alerts = db.query(Alert).order_by(Alert.sim_time_min.desc()).all()
    orders = db.query(ReliefOrder).order_by(ReliefOrder.created_sim_min.desc()).all()
    order_items = db.query(OrderItem).all()
    items_by_order: dict[str, list[OrderItem]] = {}
    for oi in order_items:
        items_by_order.setdefault(oi.order_id, []).append(oi)
    deliveries = db.query(Delivery).order_by(Delivery.created_sim_min.desc()).all()
    replenishments = db.query(ReplenishmentOrder).order_by(ReplenishmentOrder.created_sim_min.desc()).all()
    allocations = db.query(AllocationDecision).order_by(AllocationDecision.rank.asc()).all()
    runs = db.query(AgentRun).order_by(AgentRun.started_sim_min.desc()).all()
    messages = db.query(AgentMessage).order_by(AgentMessage.id.desc()).limit(150).all()

    return {
        "scenario": {
            "id": scenario.id if scenario else "",
            "name": scenario.name if scenario else "",
            "region": scenario.region if scenario else "",
            "description": scenario.description if scenario else "",
            "center_lat": scenario.center_lat if scenario else 26.158,
            "center_lng": scenario.center_lng if scenario else 91.742,
        },
        "config": {
            "priority_weights": PRIORITY_WEIGHTS,
            "planning_assumptions_note": PLANNING_ASSUMPTIONS_NOTE,
            "verified_road_feed_connected": False,
        },
        "sim_state": {
            "clock_min": round(sim.clock_min, 2),
            "speed": sim.speed,
            "status": sim.status,
            "seed": sim.seed,
            "autonomy_mode": sim.autonomy_mode,
            "weather_mode": sim.weather_mode,
        },
        "weather": {
            "rainfall_mm_hr": weather.rainfall_mm_hr if weather else 0.0,
            "wind_kmh": weather.wind_kmh if weather else 0.0,
            "river_level_m": weather.river_level_m if weather else 0.0,
            "forecast_summary": weather.forecast_summary if weather else "",
            "risk_level": weather.risk_level if weather else "LOW",
            "source": weather.source if weather else "SIMULATED",
            "observed_at": weather.observed_at.isoformat() if weather and weather.observed_at else None,
            "confidence": weather.confidence if weather else 0.9,
        },
        "weather_history": [
            {
                "sim_time_min": w.sim_time_min,
                "rainfall_mm_hr": w.rainfall_mm_hr,
                "wind_kmh": w.wind_kmh,
                "river_level_m": w.river_level_m,
                "risk_level": w.risk_level,
                "source": w.source,
            }
            for w in weather_history
        ],
        "resources": [
            {
                "id": r.id,
                "name": r.name,
                "unit": r.unit,
                "kg_per_unit": r.kg_per_unit,
                "m3_per_unit": r.m3_per_unit,
                "life_critical": r.life_critical,
                "planning_rate": r.planning_rate,
                "planning_basis": r.planning_basis,
            }
            for r in resources
        ],
        "camps": [_serialize_camp(c, camp_inv.get(c.id, [])) for c in camps],
        "warehouses": [_serialize_warehouse(w, wh_inv.get(w.id, []), res_map) for w in warehouses],
        "suppliers": [
            {
                "id": s.id,
                "name": s.name,
                "node_id": s.node_id,
                "lat": s.lat,
                "lng": s.lng,
                "lead_time_min": s.lead_time_min,
                "reliability": s.reliability,
                "stock": {r.resource_id: round(r.on_hand, 2) for r in sup_inv.get(s.id, [])},
            }
            for s in suppliers
        ],
        "vehicles": [
            {
                "id": v.id,
                "name": v.name,
                "vehicle_type": v.vehicle_type,
                "capacity_kg": v.capacity_kg,
                "capacity_m3": v.capacity_m3,
                "max_wading_depth_m": v.max_wading_depth_m,
                "mode": v.mode,
                "home_node_id": v.home_node_id,
                "current_node_id": v.current_node_id,
                "lat": v.lat,
                "lng": v.lng,
                "status": v.status,
                "current_delivery_id": v.current_delivery_id,
            }
            for v in vehicles
        ],
        "road_nodes": [
            {
                "id": n.id,
                "name": n.name,
                "lat": n.lat,
                "lng": n.lng,
                "node_type": n.node_type,
                "elevation_m": n.elevation_m,
            }
            for n in nodes
        ],
        "road_edges": [_serialize_edge(e) for e in edges],
        "flood_zones": [
            {
                "id": f.id,
                "name": f.name,
                "severity": f.severity,
                "stage": f.stage,
                "active": f.active,
                "geojson": _parse_json(f.polygon_geojson, {}),
                "source": f.source,
                "observed_at": f.observed_at.isoformat() if f.observed_at else None,
                "confidence": f.confidence,
            }
            for f in flood_zones
        ],
        "alerts": [
            {
                "id": a.id,
                "severity": a.severity,
                "region": a.region,
                "title": a.title,
                "message": a.message,
                "status": a.status,
                "source": a.source,
                "observed_at": a.observed_at.isoformat() if a.observed_at else None,
                "confidence": a.confidence,
                "sim_time_min": a.sim_time_min,
            }
            for a in alerts
        ],
        "orders": [
            {
                "id": o.id,
                "camp_id": o.camp_id,
                "priority_score": round(o.priority_score, 1),
                "status": o.status,
                "autonomy_mode": o.autonomy_mode,
                "created_sim_min": o.created_sim_min,
                "items": [
                    {
                        "resource_id": oi.resource_id,
                        "requested_qty": oi.requested_qty,
                        "allocated_qty": oi.allocated_qty,
                        "delivered_qty": oi.delivered_qty,
                        "unmet_qty": oi.unmet_qty,
                    }
                    for oi in items_by_order.get(o.id, [])
                ],
            }
            for o in orders
        ],
        "deliveries": [_serialize_delivery(d) for d in deliveries],
        "replenishments": [
            {
                "id": ro.id,
                "supplier_id": ro.supplier_id,
                "warehouse_id": ro.warehouse_id,
                "resource_id": ro.resource_id,
                "quantity": ro.quantity,
                "status": ro.status,
                "eta_min": ro.eta_min,
                "created_sim_min": ro.created_sim_min,
            }
            for ro in replenishments
        ],
        "allocations": [
            {
                "id": ad.id,
                "run_id": ad.run_id,
                "camp_id": ad.camp_id,
                "factors": _parse_json(ad.factors_json, {}),
                "weights": _parse_json(ad.weights_json, {}),
                "score": round(ad.score, 2),
                "rank": ad.rank,
                "chosen_warehouse_id": ad.chosen_warehouse_id,
                "rejected_options": _parse_json(ad.rejected_options_json, []),
                "allocated": _parse_json(ad.allocated_json, {}),
                "unmet": _parse_json(ad.unmet_json, {}),
                "explanation": ad.explanation,
                "narrative_source": ad.narrative_source,
            }
            for ad in allocations
        ],
        "agent_runs": [
            {
                "id": r.id,
                "trigger": r.trigger,
                "status": r.status,
                "iteration_count": r.iteration_count,
                "started_sim_min": r.started_sim_min,
                "finished_sim_min": r.finished_sim_min,
                "summary": r.summary,
            }
            for r in runs
        ],
        "agent_messages": [
            {
                "id": m.id,
                "run_id": m.run_id,
                "sequence": m.sequence,
                "from_agent": m.from_agent,
                "to_agent": m.to_agent,
                "type": m.msg_type,
                "summary": m.summary,
                "payload": _parse_json(m.payload_json, {}),
                "data_source": m.data_source,
                "narrative_source": m.narrative_source,
                "duration_ms": m.duration_ms,
                "sim_time_min": m.sim_time_min,
                "timestamp": m.created_at.isoformat() if m.created_at else None,
            }
            for m in reversed(messages)
        ],
    }


@router.get("/state/snapshot")
def get_snapshot(db: Session = Depends(get_db)) -> dict:
    return build_snapshot(db)


@router.get("/dashboard/metrics")
def get_dashboard_metrics(db: Session = Depends(get_db)) -> dict:
    camps = db.query(Camp).all()
    affected_people = sum(c.population for c in camps)
    active_zones = db.query(FloodZone).filter(FloodZone.active.is_(True)).count()
    active_vehicles = db.query(Vehicle).filter(Vehicle.status.in_(["LOADING", "EN_ROUTE", "RETURNING"])).count()
    pending_orders = db.query(ReliefOrder).filter(ReliefOrder.status.in_(["PROPOSED", "APPROVED", "RESERVED", "LOADING", "EN_ROUTE"])).count()
    completed_deliveries = db.query(Delivery).filter(Delivery.status == "DELIVERED").count()
    active_alerts = db.query(Alert).filter(Alert.status == "ACTIVE").count()

    wh_invs = db.query(Inventory).filter(Inventory.owner_type == "WAREHOUSE").all()
    available_by_resource: dict[str, float] = {}
    for inv in wh_invs:
        avail = max(0.0, inv.on_hand - inv.reserved)
        available_by_resource[inv.resource_id] = round(available_by_resource.get(inv.resource_id, 0.0) + avail, 2)

    critical_shortages = db.query(OrderItem).filter(OrderItem.unmet_qty > 0).count()

    return {
        "affected_people": affected_people,
        "active_emergency_zones": active_zones,
        "available_supplies": available_by_resource,
        "active_vehicles": active_vehicles,
        "pending_orders": pending_orders,
        "completed_deliveries": completed_deliveries,
        "critical_shortages": critical_shortages,
        "active_alerts": active_alerts,
    }


@router.get("/camps")
def list_camps(db: Session = Depends(get_db)) -> list[dict]:
    return build_snapshot(db)["camps"]


@router.get("/warehouses")
def list_warehouses(db: Session = Depends(get_db)) -> list[dict]:
    return build_snapshot(db)["warehouses"]


@router.get("/suppliers")
def list_suppliers(db: Session = Depends(get_db)) -> list[dict]:
    return build_snapshot(db)["suppliers"]


@router.get("/vehicles")
def list_vehicles(db: Session = Depends(get_db)) -> list[dict]:
    return build_snapshot(db)["vehicles"]


@router.get("/inventory")
def list_inventory(db: Session = Depends(get_db)) -> list[dict]:
    invs = db.query(Inventory).all()
    return [
        {
            "id": i.id,
            "owner_type": i.owner_type,
            "owner_id": i.owner_id,
            "resource_id": i.resource_id,
            "on_hand": round(i.on_hand, 2),
            "reserved": round(i.reserved, 2),
            "available": round(max(0.0, i.on_hand - i.reserved), 2),
            "reorder_level": round(i.reorder_level, 2),
        }
        for i in invs
    ]


@router.post("/inventory/adjust")
def adjust_inventory(req: InventoryAdjustRequest, db: Session = Depends(get_db)) -> dict:
    sim = db.query(SimState).first()
    try:
        inv = adjust_stock(
            db,
            owner_type=req.owner_type,
            owner_id=req.owner_id,
            resource_id=req.resource_id,
            delta=req.delta,
            reason=req.reason,
            reference_id="operator",
            sim_time_min=sim.clock_min if sim else 0.0,
        )
        db.commit()
    except InventoryError as exc:
        raise _err(400, "INVENTORY_ERROR", str(exc)) from exc
    sim_manager.broadcast("inventory_updated", {"owner_id": req.owner_id, "resource_id": req.resource_id})
    return {"owner_id": inv.owner_id, "resource_id": inv.resource_id, "on_hand": inv.on_hand, "reserved": inv.reserved}


@router.post("/replenishments")
def create_replenishment(req: ReplenishmentCreateRequest, db: Session = Depends(get_db)) -> dict:
    sup = db.query(Supplier).filter(Supplier.id == req.supplier_id).first()
    wh = db.query(Warehouse).filter(Warehouse.id == req.warehouse_id).first()
    if not sup or not wh:
        raise _err(404, "NOT_FOUND", "Supplier or warehouse not found")
    sim = db.query(SimState).first()
    now_min = sim.clock_min if sim else 0.0
    rep = ReplenishmentOrder(
        id=f"rep-{uuid.uuid4().hex[:8]}",
        supplier_id=sup.id,
        warehouse_id=wh.id,
        resource_id=req.resource_id,
        quantity=req.quantity,
        status="IN_TRANSIT",
        eta_min=round(now_min + min(sup.lead_time_min, 25.0), 1),
        created_sim_min=now_min,
    )
    db.add(rep)
    db.commit()
    sim_manager.broadcast("replenishment_created", {"id": rep.id})
    return {"id": rep.id, "status": rep.status, "eta_min": rep.eta_min}


@router.get("/roads")
def list_roads(db: Session = Depends(get_db)) -> dict:
    snap = build_snapshot(db)
    return {"nodes": snap["road_nodes"], "edges": snap["road_edges"]}


@router.post("/roads/{edge_id}/block")
def block_road(edge_id: str, req: RoadActionRequest, db: Session = Depends(get_db)) -> dict:
    edge = db.query(RoadEdge).filter(RoadEdge.id == edge_id).first()
    if not edge:
        raise _err(404, "NOT_FOUND", f"Road edge {edge_id} not found")
    edge.status = "BLOCKED"
    edge.water_depth_m = req.water_depth_m
    edge.source = "OPERATOR_REPORTED"
    edge.reason = req.reason
    sim = db.query(SimState).first()
    weather = db.query(WeatherReading).order_by(WeatherReading.id.desc()).first()
    reroutes = reevaluate_active_deliveries(
        db,
        rainfall_mm_hr=weather.rainfall_mm_hr if weather else 24.0,
        sim_time_min=sim.clock_min if sim else 0.0,
    )
    db.commit()
    sim_manager.broadcast("road_updated", {"edge_id": edge_id, "status": "BLOCKED", "reroutes": reroutes})
    return {"id": edge.id, "status": edge.status, "source": edge.source, "reroutes": reroutes}


@router.post("/roads/{edge_id}/reopen")
def reopen_road(edge_id: str, db: Session = Depends(get_db)) -> dict:
    edge = db.query(RoadEdge).filter(RoadEdge.id == edge_id).first()
    if not edge:
        raise _err(404, "NOT_FOUND", f"Road edge {edge_id} not found")
    edge.status = "OPEN"
    edge.water_depth_m = 0.0
    edge.source = "OPERATOR_REPORTED"
    edge.reason = "Reopened by operator"
    db.commit()
    sim_manager.broadcast("road_updated", {"edge_id": edge_id, "status": "OPEN"})
    return {"id": edge.id, "status": edge.status, "source": edge.source}


@router.post("/vehicles/{vehicle_id}/breakdown")
def vehicle_breakdown(vehicle_id: str, db: Session = Depends(get_db)) -> dict:
    veh = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not veh:
        raise _err(404, "NOT_FOUND", f"Vehicle {vehicle_id} not found")
    sim = db.query(SimState).first()
    now_min = sim.clock_min if sim else 0.0
    if veh.current_delivery_id:
        d = db.query(Delivery).filter(Delivery.id == veh.current_delivery_id).first()
        if d and d.status not in ("DELIVERED", "CANCELLED", "FAILED"):
            transition_delivery(db, d, "FAILED", now_min, note="Vehicle breakdown")
    veh.status = "BROKEN_DOWN"
    veh.current_delivery_id = None
    db.commit()
    sim_manager.broadcast("vehicle_updated", {"vehicle_id": vehicle_id, "status": "BROKEN_DOWN"})
    return {"id": veh.id, "status": veh.status}


@router.post("/vehicles/{vehicle_id}/restore")
def vehicle_restore(vehicle_id: str, db: Session = Depends(get_db)) -> dict:
    veh = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not veh:
        raise _err(404, "NOT_FOUND", f"Vehicle {vehicle_id} not found")
    veh.status = "IDLE"
    db.commit()
    sim_manager.broadcast("vehicle_updated", {"vehicle_id": vehicle_id, "status": "IDLE"})
    return {"id": veh.id, "status": veh.status}


@router.get("/flood-zones")
def list_flood_zones(db: Session = Depends(get_db)) -> list[dict]:
    return build_snapshot(db)["flood_zones"]


@router.get("/alerts")
def list_alerts(db: Session = Depends(get_db)) -> list[dict]:
    return build_snapshot(db)["alerts"]


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: str, db: Session = Depends(get_db)) -> dict:
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise _err(404, "NOT_FOUND", f"Alert {alert_id} not found")
    alert.status = "ACKNOWLEDGED"
    db.commit()
    sim_manager.broadcast("alert_updated", {"id": alert.id, "status": alert.status})
    return {"id": alert.id, "status": alert.status}


@router.post("/alerts/{alert_id}/resolve")
def resolve_alert(alert_id: str, db: Session = Depends(get_db)) -> dict:
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise _err(404, "NOT_FOUND", f"Alert {alert_id} not found")
    alert.status = "RESOLVED"
    db.commit()
    sim_manager.broadcast("alert_updated", {"id": alert.id, "status": alert.status})
    return {"id": alert.id, "status": alert.status}


@router.get("/orders")
def list_orders(db: Session = Depends(get_db)) -> list[dict]:
    return build_snapshot(db)["orders"]


@router.get("/orders/{order_id}")
def get_order(order_id: str, db: Session = Depends(get_db)) -> dict:
    orders = build_snapshot(db)["orders"]
    found = next((o for o in orders if o["id"] == order_id), None)
    if not found:
        raise _err(404, "NOT_FOUND", f"Order {order_id} not found")
    return found


@router.post("/orders")
def create_manual_order(req: OrderCreateRequest, db: Session = Depends(get_db)) -> dict:
    camp = db.query(Camp).filter(Camp.id == req.camp_id).first()
    if not camp:
        raise _err(404, "NOT_FOUND", f"Camp {req.camp_id} not found")
    sim = db.query(SimState).first()
    now_min = sim.clock_min if sim else 0.0
    order = ReliefOrder(
        id=f"ord-{uuid.uuid4().hex[:8]}",
        camp_id=camp.id,
        priority_score=50.0,
        status="PROPOSED",
        autonomy_mode="APPROVAL",
        created_sim_min=now_min,
    )
    db.add(order)
    for it in req.items:
        db.add(
            OrderItem(
                order_id=order.id,
                resource_id=it.resource_id,
                requested_qty=it.quantity,
                allocated_qty=0.0,
                delivered_qty=0.0,
                unmet_qty=it.quantity,
            )
        )
    db.commit()
    return {"id": order.id, "status": order.status}


def _apply_order_action(db: Session, order_id: str, target_status: str, note: str) -> dict:
    order = db.query(ReliefOrder).filter(ReliefOrder.id == order_id).first()
    if not order:
        raise _err(404, "NOT_FOUND", f"Order {order_id} not found")
    sim = db.query(SimState).first()
    now_min = sim.clock_min if sim else 0.0
    deliveries = db.query(Delivery).filter(Delivery.order_id == order_id).all()
    try:
        for d in deliveries:
            if target_status == "APPROVED" and d.status == "PROPOSED":
                transition_delivery(db, d, "APPROVED", now_min, note=note)
                transition_delivery(db, d, "RESERVED", now_min, note=note)
                transition_delivery(db, d, "LOADING", now_min, note=note)
            elif target_status == "ON_HOLD" and d.status not in ("DELIVERED", "CANCELLED", "FAILED", "ON_HOLD"):
                transition_delivery(db, d, "ON_HOLD", now_min, note=note)
            elif target_status == "RESUME" and d.status == "ON_HOLD":
                transition_delivery(db, d, "EN_ROUTE", now_min, note=note)
            elif target_status == "CANCELLED" and d.status not in ("DELIVERED", "CANCELLED", "FAILED"):
                transition_delivery(db, d, "CANCELLED", now_min, note=note)
        if not deliveries:
            order.status = "APPROVED" if target_status == "RESUME" else target_status
        db.commit()
    except (OrderTransitionError, InventoryError) as exc:
        db.rollback()
        raise _err(400, "INVALID_TRANSITION", str(exc)) from exc
    sim_manager.broadcast("order_updated", {"order_id": order.id, "status": order.status})
    return {"id": order.id, "status": order.status}


@router.post("/orders/{order_id}/approve")
def approve_order(order_id: str, db: Session = Depends(get_db)) -> dict:
    return _apply_order_action(db, order_id, "APPROVED", "Approved by operator")


@router.post("/orders/{order_id}/hold")
def hold_order(order_id: str, db: Session = Depends(get_db)) -> dict:
    return _apply_order_action(db, order_id, "ON_HOLD", "Held by operator")


@router.post("/orders/{order_id}/resume")
def resume_order(order_id: str, db: Session = Depends(get_db)) -> dict:
    return _apply_order_action(db, order_id, "RESUME", "Resumed by operator")


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str, db: Session = Depends(get_db)) -> dict:
    return _apply_order_action(db, order_id, "CANCELLED", "Cancelled by operator")


@router.post("/simulation/start")
def start_simulation(db: Session = Depends(get_db)) -> dict:
    sim = db.query(SimState).first()
    if not sim:
        sim = seed_database(db)
    if sim.status == "RUNNING":
        return {"status": sim.status, "clock_min": sim.clock_min, "already_running": True}
    sim.status = "RUNNING"
    db.commit()
    sim_manager.broadcast("sim_status", {"status": "RUNNING", "clock_min": sim.clock_min})
    return {"status": sim.status, "clock_min": sim.clock_min}


@router.post("/simulation/pause")
def pause_simulation(db: Session = Depends(get_db)) -> dict:
    sim = db.query(SimState).first()
    if sim and sim.status == "RUNNING":
        sim.status = "PAUSED"
        db.commit()
    sim_manager.broadcast("sim_status", {"status": "PAUSED"})
    return {"status": sim.status if sim else "PAUSED"}


@router.post("/simulation/resume")
def resume_simulation(db: Session = Depends(get_db)) -> dict:
    sim = db.query(SimState).first()
    if sim and sim.status in ("PAUSED", "READY"):
        sim.status = "RUNNING"
        db.commit()
    sim_manager.broadcast("sim_status", {"status": "RUNNING"})
    return {"status": sim.status if sim else "RUNNING"}


@router.post("/simulation/step")
def step_sim_endpoint() -> dict:
    return sim_manager.run_step_locked(delta_sim_min=2.0)


@router.post("/simulation/speed")
def set_speed(req: SpeedRequest, db: Session = Depends(get_db)) -> dict:
    sim = db.query(SimState).first()
    if not sim:
        raise _err(404, "NOT_FOUND", "Simulation state missing")
    sim.speed = req.speed
    db.commit()
    return {"speed": sim.speed}


@router.post("/simulation/autonomy")
def set_autonomy(req: AutonomyRequest, db: Session = Depends(get_db)) -> dict:
    if req.autonomy_mode not in ("AUTONOMOUS", "APPROVAL"):
        raise _err(400, "INVALID_MODE", "autonomy_mode must be AUTONOMOUS or APPROVAL")
    sim = db.query(SimState).first()
    if not sim:
        raise _err(404, "NOT_FOUND", "Simulation state missing")
    sim.autonomy_mode = req.autonomy_mode
    db.commit()
    return {"autonomy_mode": sim.autonomy_mode}


@router.post("/simulation/reset")
def reset_simulation(db: Session = Depends(get_db)) -> dict:
    sim = seed_database(db, force_reset=True)
    sim_manager.broadcast("sim_reset", {"clock_min": sim.clock_min})
    return {"status": "reset", "clock_min": sim.clock_min, "seed": sim.seed}


@router.post("/agents/run")
def trigger_agent_run(req: AgentRunRequest) -> dict:
    return sim_manager.trigger_replan_locked(req.trigger)


@router.get("/agents/runs")
def list_agent_runs(db: Session = Depends(get_db)) -> list[dict]:
    return build_snapshot(db)["agent_runs"]


@router.get("/agents/messages")
def list_agent_messages(db: Session = Depends(get_db)) -> list[dict]:
    return build_snapshot(db)["agent_messages"]


@router.get("/allocations/{alloc_id}/explanation")
def get_allocation_explanation(alloc_id: str, db: Session = Depends(get_db)) -> dict:
    allocs = build_snapshot(db)["allocations"]
    found = next((a for a in allocs if a["id"] == alloc_id or a["camp_id"] == alloc_id), None)
    if not found:
        raise _err(404, "NOT_FOUND", f"Allocation {alloc_id} not found")
    return found


@router.get("/summary")
def get_summary(db: Session = Depends(get_db)) -> dict:
    return build_summary_report(db)


@router.get("/events")
async def sse_events(request: Request) -> StreamingResponse:
    queue = sim_manager.subscribe()

    async def event_stream():
        try:
            yield "event: connected\ndata: {\"ok\": true}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield msg
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            sim_manager.unsubscribe(queue)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
