from __future__ import annotations

import math
from dataclasses import dataclass
from sqlalchemy.orm import Session

from app.models.domain import Camp, Delivery, Inventory, OrderItem, ReliefOrder, ResourceType


@dataclass
class CampDemand:
    camp_id: str
    gross_demand: dict[str, float]
    on_hand: dict[str, float]
    in_transit: dict[str, float]
    net_need: dict[str, float]


def compute_gross_demand(camp: Camp, resources: list[ResourceType]) -> dict[str, float]:
    demand: dict[str, float] = {}
    for res in resources:
        if res.planning_basis == "per_person":
            qty = camp.population * res.planning_rate
        elif res.planning_basis == "per_100_people":
            qty = math.ceil((camp.population / 100.0) * res.planning_rate)
        elif res.planning_basis == "per_20_people":
            qty = math.ceil((camp.population / 20.0) * res.planning_rate)
        elif res.planning_basis == "per_severity":
            qty = camp.severity * res.planning_rate
        else:
            qty = camp.population * res.planning_rate
        demand[res.id] = float(round(qty, 2))
    return demand


def compute_in_transit_for_camp(db: Session, camp_id: str) -> dict[str, float]:
    """Sum quantities already reserved or en route in active deliveries/orders for this camp."""
    in_transit: dict[str, float] = {}
    active_statuses = {"PROPOSED", "APPROVED", "RESERVED", "LOADING", "EN_ROUTE", "REROUTING", "ON_HOLD"}

    # Check active deliveries' cargo first
    deliveries = (
        db.query(Delivery)
        .filter(Delivery.camp_id == camp_id, Delivery.status.in_(active_statuses))
        .all()
    )
    import json

    orders_with_deliveries: set[str] = set()
    for d in deliveries:
        orders_with_deliveries.add(d.order_id)
        cargo = json.loads(d.cargo_json or "{}")
        for res_id, qty in cargo.items():
            in_transit[res_id] = in_transit.get(res_id, 0.0) + float(qty)

    # Also include active orders that don't yet have deliveries created
    orders = (
        db.query(ReliefOrder)
        .filter(ReliefOrder.camp_id == camp_id, ReliefOrder.status.in_(active_statuses))
        .all()
    )
    for o in orders:
        if o.id in orders_with_deliveries:
            continue
        items = db.query(OrderItem).filter(OrderItem.order_id == o.id).all()
        for it in items:
            pending = max(0.0, it.allocated_qty - it.delivered_qty)
            if pending > 0:
                in_transit[it.resource_id] = in_transit.get(it.resource_id, 0.0) + pending

    return {k: round(v, 2) for k, v in in_transit.items()}


def compute_camp_demand(db: Session, camp: Camp, resources: list[ResourceType]) -> CampDemand:
    gross = compute_gross_demand(camp, resources)
    invs = (
        db.query(Inventory)
        .filter(Inventory.owner_type == "CAMP", Inventory.owner_id == camp.id)
        .all()
    )
    on_hand = {i.resource_id: round(i.on_hand, 2) for i in invs}
    in_transit = compute_in_transit_for_camp(db, camp.id)

    net_need: dict[str, float] = {}
    for res in resources:
        g = gross.get(res.id, 0.0)
        oh = on_hand.get(res.id, 0.0)
        it = in_transit.get(res.id, 0.0)
        net_need[res.id] = float(max(0.0, round(g - oh - it, 2)))

    return CampDemand(
        camp_id=camp.id,
        gross_demand=gross,
        on_hand=on_hand,
        in_transit=in_transit,
        net_need=net_need,
    )
