from __future__ import annotations

import json
import uuid
from sqlalchemy.orm import Session

from app.models.domain import (
    Camp,
    Delivery,
    OrderItem,
    ReliefOrder,
    RoadEdge,
    RoadNode,
    Vehicle,
    Warehouse,
)
from app.services.inventory import (
    credit_stock,
    deduct_for_departure,
    release_reservation,
    reserve_stock,
)
from app.services.routing import find_safe_route

LEGAL_DELIVERY_TRANSITIONS: dict[str, set[str]] = {
    "PROPOSED": {"APPROVED", "RESERVED", "ON_HOLD", "CANCELLED"},
    "APPROVED": {"RESERVED", "ON_HOLD", "CANCELLED"},
    "RESERVED": {"LOADING", "ON_HOLD", "CANCELLED"},
    "LOADING": {"EN_ROUTE", "ON_HOLD", "CANCELLED", "FAILED"},
    "EN_ROUTE": {"DELIVERED", "REROUTING", "ON_HOLD", "CANCELLED", "FAILED"},
    "REROUTING": {"EN_ROUTE", "ON_HOLD", "CANCELLED", "FAILED"},
    "ON_HOLD": {"APPROVED", "RESERVED", "LOADING", "EN_ROUTE", "CANCELLED"},
    "DELIVERED": set(),
    "CANCELLED": set(),
    "FAILED": set(),
}


class OrderTransitionError(ValueError):
    """Raised on illegal order/delivery state transition."""


def _append_history(d: Delivery, new_status: str, sim_time_min: float, note: str = "") -> None:
    hist = json.loads(d.status_history_json or "[]")
    hist.append({"status": new_status, "sim_time_min": round(sim_time_min, 2), "note": note})
    d.status_history_json = json.dumps(hist)


def create_order_with_deliveries(
    db: Session,
    *,
    camp_id: str,
    priority_score: float,
    requested_items: dict[str, float],
    unmet_items: dict[str, float],
    load_plans: list,
    autonomy_mode: str,
    sim_time_min: float,
) -> tuple[ReliefOrder, list[Delivery]]:
    order_id = f"ord-{uuid.uuid4().hex[:8]}"
    initial_status = "APPROVED" if autonomy_mode == "AUTONOMOUS" else "PROPOSED"

    order = ReliefOrder(
        id=order_id,
        camp_id=camp_id,
        priority_score=priority_score,
        status=initial_status,
        autonomy_mode=autonomy_mode,
        created_sim_min=sim_time_min,
    )
    db.add(order)
    db.flush()

    allocated_totals: dict[str, float] = {}
    for lp in load_plans:
        for rid, qty in lp.cargo.items():
            allocated_totals[rid] = round(allocated_totals.get(rid, 0.0) + qty, 2)

    all_rids = set(requested_items.keys()) | set(allocated_totals.keys()) | set(unmet_items.keys())
    for rid in sorted(all_rids):
        req_q = requested_items.get(rid, 0.0)
        alloc_q = allocated_totals.get(rid, 0.0)
        unmet_q = unmet_items.get(rid, max(0.0, round(req_q - alloc_q, 2)))
        if req_q <= 0 and alloc_q <= 0 and unmet_q <= 0:
            continue
        db.add(
            OrderItem(
                order_id=order_id,
                resource_id=rid,
                requested_qty=req_q,
                allocated_qty=alloc_q,
                delivered_qty=0.0,
                unmet_qty=unmet_q,
            )
        )

    deliveries: list[Delivery] = []
    for lp in load_plans:
        del_id = f"del-{uuid.uuid4().hex[:8]}"
        veh = db.query(Vehicle).filter(Vehicle.id == lp.vehicle_id).first()
        d = Delivery(
            id=del_id,
            order_id=order_id,
            vehicle_id=lp.vehicle_id,
            warehouse_id=lp.warehouse_id,
            camp_id=lp.camp_id,
            route_nodes_json=json.dumps(lp.route.route_nodes),
            route_edges_json=json.dumps(lp.route.route_edges),
            route_geometry_json=json.dumps(lp.route.geometry),
            alternative_route_json=json.dumps(lp.route.alternative or {}),
            total_distance_km=lp.route.distance_km,
            eta_min=lp.route.eta_min,
            progress_pct=0.0,
            status=initial_status,
            risk_level=lp.route.risk_level,
            avoid_reason=lp.route.avoid_reason,
            status_history_json=json.dumps([{"status": initial_status, "sim_time_min": round(sim_time_min, 2), "note": "Created"}]),
            cargo_json=json.dumps(lp.cargo),
            created_sim_min=sim_time_min,
        )
        db.add(d)
        db.flush()

        if veh:
            veh.current_delivery_id = del_id

        if autonomy_mode == "AUTONOMOUS":
            transition_delivery(db, d, "RESERVED", sim_time_min, note="Autonomous reservation")
            transition_delivery(db, d, "LOADING", sim_time_min, note="Autonomous loading")
            order.status = "LOADING"

        deliveries.append(d)

    db.flush()
    return order, deliveries


def transition_delivery(
    db: Session,
    delivery: Delivery,
    target_status: str,
    sim_time_min: float,
    note: str = "",
) -> Delivery:
    allowed = LEGAL_DELIVERY_TRANSITIONS.get(delivery.status, set())
    if target_status not in allowed:
        raise OrderTransitionError(
            f"Illegal delivery transition {delivery.status} -> {target_status} for {delivery.id}"
        )

    cargo: dict[str, float] = json.loads(delivery.cargo_json or "{}")
    veh = db.query(Vehicle).filter(Vehicle.id == delivery.vehicle_id).first()

    if target_status == "RESERVED":
        for rid, qty in cargo.items():
            reserve_stock(
                db,
                owner_type="WAREHOUSE",
                owner_id=delivery.warehouse_id,
                resource_id=rid,
                quantity=qty,
                reason="DELIVERY_RESERVED",
                reference_id=delivery.id,
                sim_time_min=sim_time_min,
            )
    elif target_status == "LOADING":
        if veh:
            veh.status = "LOADING"
    elif target_status == "EN_ROUTE":
        if delivery.status == "LOADING":
            for rid, qty in cargo.items():
                deduct_for_departure(
                    db,
                    owner_type="WAREHOUSE",
                    owner_id=delivery.warehouse_id,
                    resource_id=rid,
                    quantity=qty,
                    reason="DELIVERY_DEPARTED",
                    reference_id=delivery.id,
                    sim_time_min=sim_time_min,
                )
        if veh:
            veh.status = "EN_ROUTE"
    elif target_status == "DELIVERED":
        for rid, qty in cargo.items():
            credit_stock(
                db,
                owner_type="CAMP",
                owner_id=delivery.camp_id,
                resource_id=rid,
                quantity=qty,
                reason="DELIVERY_DELIVERED",
                reference_id=delivery.id,
                sim_time_min=sim_time_min,
            )
        # Update order items delivered_qty
        items = db.query(OrderItem).filter(OrderItem.order_id == delivery.order_id).all()
        for it in items:
            if it.resource_id in cargo:
                it.delivered_qty = round(it.delivered_qty + cargo[it.resource_id], 2)
        delivery.progress_pct = 100.0
        camp = db.query(Camp).filter(Camp.id == delivery.camp_id).first()
        if veh:
            veh.status = "IDLE"
            veh.current_delivery_id = None
            if camp:
                veh.current_node_id = camp.node_id
                veh.lat = camp.lat
                veh.lng = camp.lng
    elif target_status in ("CANCELLED", "FAILED"):
        # Before departure -> release reservation; after departure -> vehicle returns and restocks on arrival
        was_before_departure = delivery.status in ("PROPOSED", "APPROVED", "RESERVED", "LOADING", "ON_HOLD")
        if delivery.status in ("RESERVED", "LOADING"):
            for rid, qty in cargo.items():
                release_reservation(
                    db,
                    owner_type="WAREHOUSE",
                    owner_id=delivery.warehouse_id,
                    resource_id=rid,
                    quantity=qty,
                    reason=f"DELIVERY_{target_status}",
                    reference_id=delivery.id,
                    sim_time_min=sim_time_min,
                )
        if veh:
            if was_before_departure:
                veh.status = "IDLE"
                veh.current_delivery_id = None
            else:
                veh.status = "RETURNING"
    elif target_status == "ON_HOLD":
        if veh and veh.status == "EN_ROUTE":
            veh.status = "IDLE"

    delivery.status = target_status
    _append_history(delivery, target_status, sim_time_min, note)

    # Sync parent order status
    order = db.query(ReliefOrder).filter(ReliefOrder.id == delivery.order_id).first()
    if order:
        sibling_statuses = {
            d.status for d in db.query(Delivery).filter(Delivery.order_id == order.id).all()
        }
        if sibling_statuses == {"DELIVERED"}:
            order.status = "DELIVERED"
        elif sibling_statuses <= {"CANCELLED", "FAILED"}:
            order.status = target_status
        elif "EN_ROUTE" in sibling_statuses:
            order.status = "EN_ROUTE"
        elif "LOADING" in sibling_statuses:
            order.status = "LOADING"
        elif "RESERVED" in sibling_statuses:
            order.status = "RESERVED"
        elif "ON_HOLD" in sibling_statuses:
            order.status = "ON_HOLD"

    db.flush()
    return delivery


def reevaluate_active_deliveries(
    db: Session,
    *,
    rainfall_mm_hr: float,
    sim_time_min: float,
) -> list[dict]:
    """Re-evaluate all EN_ROUTE/LOADING/RESERVED deliveries against current road graph."""
    events: list[dict] = []
    active = (
        db.query(Delivery)
        .filter(Delivery.status.in_(["RESERVED", "LOADING", "EN_ROUTE"]))
        .all()
    )
    edge_map = {e.id: e for e in db.query(RoadEdge).all()}
    node_map = {n.id: n for n in db.query(RoadNode).all()}

    for d in active:
        route_edges = json.loads(d.route_edges_json or "[]")
        route_nodes = json.loads(d.route_nodes_json or "[]")
        veh = db.query(Vehicle).filter(Vehicle.id == d.vehicle_id).first()
        camp = db.query(Camp).filter(Camp.id == d.camp_id).first()
        wh = db.query(Warehouse).filter(Warehouse.id == d.warehouse_id).first()
        if not veh or not camp or not wh:
            continue

        blocked = any(
            (eid in edge_map and (edge_map[eid].status == "BLOCKED" or (veh.mode == "ROAD" and edge_map[eid].water_depth_m > veh.max_wading_depth_m)))
            for eid in route_edges
        )
        if not blocked:
            continue

        # Determine start node based on vehicle progress
        if d.status == "EN_ROUTE" and route_nodes:
            idx = min(len(route_nodes) - 1, max(0, int((d.progress_pct / 100.0) * (len(route_nodes) - 1))))
            start_node = route_nodes[idx]
        else:
            start_node = wh.node_id

        new_route = find_safe_route(
            db,
            from_node_id=start_node,
            to_node_id=camp.node_id,
            mode=veh.mode,
            max_wading_depth_m=veh.max_wading_depth_m,
            rainfall_mm_hr=rainfall_mm_hr,
            include_loading=(d.status != "EN_ROUTE"),
        )
        if new_route is not None:
            d.route_nodes_json = json.dumps(new_route.route_nodes)
            d.route_edges_json = json.dumps(new_route.route_edges)
            d.route_geometry_json = json.dumps(new_route.geometry)
            d.alternative_route_json = json.dumps(new_route.alternative or {})
            d.total_distance_km = new_route.distance_km
            d.eta_min = new_route.eta_min
            d.risk_level = new_route.risk_level
            d.avoid_reason = new_route.avoid_reason or "Rerouted around blocked road"
            if d.status == "EN_ROUTE":
                d.progress_pct = 10.0  # Reset segment progress on new route from current node
                n = node_map.get(start_node)
                if n:
                    veh.current_node_id = n.id
                    veh.lat = n.lat
                    veh.lng = n.lng
            _append_history(d, "REROUTED", sim_time_min, d.avoid_reason)
            events.append({"delivery_id": d.id, "vehicle_id": veh.id, "action": "REROUTED", "reason": d.avoid_reason})
        else:
            # No safe path exists -> ON_HOLD and escalate
            transition_delivery(db, d, "ON_HOLD", sim_time_min, note="No safe path; escalated")
            events.append({"delivery_id": d.id, "vehicle_id": veh.id, "action": "ON_HOLD", "reason": "No safe path"})

    db.flush()
    return events
