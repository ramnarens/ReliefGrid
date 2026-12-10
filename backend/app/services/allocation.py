from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from sqlalchemy.orm import Session

from app.models.domain import (
    Camp,
    Inventory,
    ReplenishmentOrder,
    ResourceType,
    Supplier,
    Warehouse,
)
from app.services.demand import CampDemand
from app.services.priority import CampPriorityResult
from app.services.routing import find_safe_route


@dataclass
class WarehouseSlice:
    warehouse_id: str
    camp_id: str
    mode: str
    travel_min: float
    items: dict[str, float] = field(default_factory=dict)


@dataclass
class CampAllocationPlan:
    camp_id: str
    priority_score: float
    rank: int
    factors: dict[str, float]
    weights: dict[str, float]
    allocated_by_warehouse: dict[str, dict[str, float]]
    total_allocated: dict[str, float]
    unmet: dict[str, float]
    chosen_warehouse_id: str | None
    rejected_options: list[dict]
    reachable: bool
    explanation: str


@dataclass
class ReplenishmentProposal:
    supplier_id: str
    warehouse_id: str
    resource_id: str
    quantity: float
    eta_min: float


def best_route_between(
    db: Session,
    from_node_id: str,
    to_node_id: str,
    *,
    has_jetty: bool,
    rainfall_mm_hr: float,
) -> tuple[str, float] | None:
    """Return (mode, travel_min) for the fastest safe route (ROAD or WATER if jetty)."""
    candidates: list[tuple[str, float]] = []
    road_res = find_safe_route(
        db,
        from_node_id=from_node_id,
        to_node_id=to_node_id,
        mode="ROAD",
        max_wading_depth_m=0.85,
        rainfall_mm_hr=rainfall_mm_hr,
        include_loading=False,
    )
    if road_res is not None:
        candidates.append(("ROAD", road_res.travel_min))
    if has_jetty:
        water_res = find_safe_route(
            db,
            from_node_id=from_node_id,
            to_node_id=to_node_id,
            mode="WATER",
            max_wading_depth_m=10.0,
            rainfall_mm_hr=rainfall_mm_hr,
            include_loading=False,
        )
        if water_res is not None:
            candidates.append(("WATER", water_res.travel_min))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[1])
    return candidates[0]


def run_two_pass_allocation(
    db: Session,
    *,
    priorities: list[CampPriorityResult],
    demands: dict[str, CampDemand],
    camps: list[Camp],
    warehouses: list[Warehouse],
    resources: list[ResourceType],
    rainfall_mm_hr: float,
    excluded_warehouses: dict[str, set[str]] | None = None,
) -> tuple[list[CampAllocationPlan], dict[str, float]]:
    """
    Deterministic two-pass allocation:
    Pass 1: up to 50% of net_need for life-critical resources in priority order.
    Pass 2: remaining net_need in priority order.
    Returns (camp_plans, total_unmet_by_resource).
    """
    excluded = excluded_warehouses or {}
    camp_map = {c.id: c for c in camps}
    res_map = {r.id: r for r in resources}

    # Virtual available stock per (warehouse_id, resource_id)
    wh_avail: dict[tuple[str, str], float] = {}
    invs = db.query(Inventory).filter(Inventory.owner_type == "WAREHOUSE").all()
    for inv in invs:
        wh_avail[(inv.owner_id, inv.resource_id)] = max(0.0, round(inv.on_hand - inv.reserved, 2))

    # Precompute safe routes from each warehouse to each camp
    wh_camp_routes: dict[tuple[str, str], tuple[str, float] | None] = {}
    for w in warehouses:
        for c in camps:
            if w.id in excluded.get(c.id, set()):
                wh_camp_routes[(w.id, c.id)] = None
            else:
                wh_camp_routes[(w.id, c.id)] = best_route_between(
                    db,
                    w.node_id,
                    c.node_id,
                    has_jetty=w.has_jetty,
                    rainfall_mm_hr=rainfall_mm_hr,
                )

    alloc_map: dict[str, dict[str, dict[str, float]]] = {p.camp_id: {} for p in priorities}
    remaining_need: dict[str, dict[str, float]] = {
        p.camp_id: dict(demands[p.camp_id].net_need) for p in priorities
    }

    def _ranked_warehouses_for_camp(camp_id: str) -> list[tuple[Warehouse, str, float]]:
        opts: list[tuple[Warehouse, str, float]] = []
        for w in warehouses:
            r = wh_camp_routes.get((w.id, camp_id))
            if r is not None:
                opts.append((w, r[0], r[1]))
        opts.sort(key=lambda x: x[2])
        return opts

    # Pass 1: 50% of net_need for life_critical resources
    for p in priorities:
        if not p.reachable:
            continue
        wh_opts = _ranked_warehouses_for_camp(p.camp_id)
        if not wh_opts:
            continue
        for res_id, need_qty in list(remaining_need[p.camp_id].items()):
            rt = res_map.get(res_id)
            if not rt or not rt.life_critical or need_qty <= 0:
                continue
            target = round(need_qty * 0.5, 2)
            if rt.unit in ("kits", "packs", "pkts", "pcs"):
                target = float(int(target)) if target >= 1 else (1.0 if need_qty >= 1 else 0.0)
            if target <= 0:
                continue
            still_to_give = target
            for w, _mode, _tmin in wh_opts:
                if still_to_give <= 0:
                    break
                avail = wh_avail.get((w.id, res_id), 0.0)
                if avail <= 0:
                    continue
                give = min(avail, still_to_give)
                wh_avail[(w.id, res_id)] = round(avail - give, 2)
                alloc_map[p.camp_id].setdefault(w.id, {})
                alloc_map[p.camp_id][w.id][res_id] = round(
                    alloc_map[p.camp_id][w.id].get(res_id, 0.0) + give, 2
                )
                remaining_need[p.camp_id][res_id] = round(
                    max(0.0, remaining_need[p.camp_id][res_id] - give), 2
                )
                still_to_give = round(still_to_give - give, 2)

    # Pass 2: distribute remaining net_need in priority order
    for p in priorities:
        if not p.reachable:
            continue
        wh_opts = _ranked_warehouses_for_camp(p.camp_id)
        if not wh_opts:
            continue
        for res_id, need_qty in list(remaining_need[p.camp_id].items()):
            if need_qty <= 0:
                continue
            still_to_give = need_qty
            for w, _mode, _tmin in wh_opts:
                if still_to_give <= 0:
                    break
                avail = wh_avail.get((w.id, res_id), 0.0)
                if avail <= 0:
                    continue
                give = min(avail, still_to_give)
                wh_avail[(w.id, res_id)] = round(avail - give, 2)
                alloc_map[p.camp_id].setdefault(w.id, {})
                alloc_map[p.camp_id][w.id][res_id] = round(
                    alloc_map[p.camp_id][w.id].get(res_id, 0.0) + give, 2
                )
                remaining_need[p.camp_id][res_id] = round(
                    max(0.0, remaining_need[p.camp_id][res_id] - give), 2
                )
                still_to_give = round(still_to_give - give, 2)

    plans: list[CampAllocationPlan] = []
    total_unmet: dict[str, float] = {}

    for p in priorities:
        camp = camp_map[p.camp_id]
        by_wh = alloc_map[p.camp_id]
        tot_alloc: dict[str, float] = {}
        for _wid, items in by_wh.items():
            for rid, qty in items.items():
                tot_alloc[rid] = round(tot_alloc.get(rid, 0.0) + qty, 2)

        unmet = {k: v for k, v in remaining_need[p.camp_id].items() if v > 0}
        for rid, uqty in unmet.items():
            total_unmet[rid] = round(total_unmet.get(rid, 0.0) + uqty, 2)

        wh_opts = _ranked_warehouses_for_camp(p.camp_id)
        chosen_wh = next(iter(by_wh.keys()), wh_opts[0][0].id if wh_opts else None)
        rejected = []
        for w in warehouses:
            if w.id == chosen_wh:
                continue
            r = wh_camp_routes.get((w.id, p.camp_id))
            if r is None:
                rejected.append({"warehouse_id": w.id, "name": w.name, "reason": "No safe route"})
            else:
                rejected.append({
                    "warehouse_id": w.id,
                    "name": w.name,
                    "reason": f"Longer travel time ({round(r[1], 1)} min via {r[0]})",
                })

        if not p.reachable:
            expl = f"{camp.name} flagged NEEDS_ALTERNATIVE_ACCESS: no safe road or water route available."
        else:
            wh_names = ", ".join(by_wh.keys()) if by_wh else "none"
            expl = (
                f"Rank #{p.rank} (score {p.score:.1f}): allocated from [{wh_names}]; "
                f"S={p.factors['S']:.2f}, M={p.factors['M']:.2f}, U={p.factors['U']:.2f}."
            )
            if unmet:
                expl += f" Unmet shortages: {', '.join(f'{k}={v}' for k, v in unmet.items())}."

        plans.append(
            CampAllocationPlan(
                camp_id=p.camp_id,
                priority_score=p.score,
                rank=p.rank,
                factors=p.factors,
                weights=p.weights,
                allocated_by_warehouse=by_wh,
                total_allocated=tot_alloc,
                unmet=unmet,
                chosen_warehouse_id=chosen_wh,
                rejected_options=rejected,
                reachable=p.reachable,
                explanation=expl,
            )
        )

    return plans, total_unmet


def propose_replenishments(
    db: Session,
    *,
    total_unmet: dict[str, float],
    warehouses: list[Warehouse],
    suppliers: list[Supplier],
    resources: list[ResourceType],
    rainfall_mm_hr: float,
    sim_time_min: float,
) -> list[ReplenishmentOrder]:
    """Create replenishment orders for unmet/low-stock resources without duplicating open orders."""
    res_map = {r.id: r for r in resources}
    wh_invs = db.query(Inventory).filter(Inventory.owner_type == "WAREHOUSE").all()
    sup_invs = db.query(Inventory).filter(Inventory.owner_type == "SUPPLIER").all()

    # Check existing open replenishments to avoid duplicates
    open_reps = (
        db.query(ReplenishmentOrder)
        .filter(ReplenishmentOrder.status.in_(["ORDERED", "IN_TRANSIT"]))
        .all()
    )
    open_by_res_wh: set[tuple[str, str]] = {(r.warehouse_id, r.resource_id) for r in open_reps}
    open_qty_by_res: dict[str, float] = {}
    for r in open_reps:
        open_qty_by_res[r.resource_id] = open_qty_by_res.get(r.resource_id, 0.0) + r.quantity

    sup_stock: dict[tuple[str, str], float] = {
        (i.owner_id, i.resource_id): max(0.0, i.on_hand - i.reserved) for i in sup_invs
    }

    # Also check warehouse capacity usage
    wh_used_m3: dict[str, float] = {w.id: 0.0 for w in warehouses}
    for inv in wh_invs:
        rt = res_map.get(inv.resource_id)
        if rt:
            wh_used_m3[inv.owner_id] = wh_used_m3.get(inv.owner_id, 0.0) + inv.on_hand * rt.m3_per_unit

    created: list[ReplenishmentOrder] = []
    # Prioritize Guwahati Central Depot or first reachable warehouse with capacity
    sorted_whs = sorted(warehouses, key=lambda w: (0 if w.id == "wh-guwahati-central" else 1, w.id))

    for res_id, unmet_qty in total_unmet.items():
        needed = round(unmet_qty - open_qty_by_res.get(res_id, 0.0), 2)
        if needed <= 0:
            continue
        rt = res_map.get(res_id)
        if not rt:
            continue

        # Target warehouse with available capacity
        target_wh = next(
            (w for w in sorted_whs if (w.id, res_id) not in open_by_res_wh and (w.capacity_m3 - wh_used_m3.get(w.id, 0.0)) > rt.m3_per_unit),
            None,
        )
        if not target_wh:
            continue

        max_units_cap = int((target_wh.capacity_m3 - wh_used_m3.get(target_wh.id, 0.0)) / max(rt.m3_per_unit, 0.0001))
        order_qty = min(needed, float(max_units_cap))
        if order_qty <= 0:
            continue

        # Pick best supplier (stock, reliability, lead time, reachability)
        best_sup: tuple[float, Supplier, float] | None = None
        for sup in suppliers:
            avail = sup_stock.get((sup.id, res_id), 0.0)
            if avail <= 0:
                continue
            route = find_safe_route(
                db,
                from_node_id=sup.node_id,
                to_node_id=target_wh.node_id,
                mode="ROAD",
                max_wading_depth_m=0.85,
                rainfall_mm_hr=rainfall_mm_hr,
                include_loading=False,
            )
            if route is None:
                continue
            # Score: higher stock coverage & reliability, lower lead+travel time
            eta = sup.lead_time_min + route.travel_min * 0.3
            rank_score = (min(1.0, avail / order_qty) * 50.0) + (sup.reliability * 30.0) - (eta * 0.5)
            if best_sup is None or rank_score > best_sup[0]:
                best_sup = (rank_score, sup, eta)

        if best_sup is None:
            continue

        _, chosen_sup, eta = best_sup
        avail = sup_stock[(chosen_sup.id, res_id)]
        final_qty = round(min(order_qty, avail), 2)
        if final_qty <= 0:
            continue

        rep = ReplenishmentOrder(
            id=f"rep-{uuid.uuid4().hex[:8]}",
            supplier_id=chosen_sup.id,
            warehouse_id=target_wh.id,
            resource_id=res_id,
            quantity=final_qty,
            status="IN_TRANSIT",
            eta_min=round(sim_time_min + min(eta, 28.0), 1),
            created_sim_min=sim_time_min,
        )
        db.add(rep)
        sup_stock[(chosen_sup.id, res_id)] = round(avail - final_qty, 2)
        wh_used_m3[target_wh.id] += final_qty * rt.m3_per_unit
        open_by_res_wh.add((target_wh.id, res_id))
        created.append(rep)

    db.flush()
    return created
