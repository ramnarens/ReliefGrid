from __future__ import annotations

from dataclasses import dataclass
from sqlalchemy.orm import Session

from app.models.domain import ResourceType, Vehicle, Warehouse
from app.services.routing import RouteResult, find_safe_route


@dataclass
class VehicleLoadPlan:
    vehicle_id: str
    warehouse_id: str
    camp_id: str
    cargo: dict[str, float]
    route: RouteResult
    weight_kg: float
    volume_m3: float


def _cargo_metrics(cargo: dict[str, float], res_map: dict[str, ResourceType]) -> tuple[float, float]:
    kg = 0.0
    m3 = 0.0
    for rid, qty in cargo.items():
        rt = res_map.get(rid)
        if rt:
            kg += qty * rt.kg_per_unit
            m3 += qty * rt.m3_per_unit
    return round(kg, 2), round(m3, 4)


def assign_vehicles_for_slice(
    db: Session,
    *,
    warehouse: Warehouse,
    camp_id: str,
    camp_node_id: str,
    items: dict[str, float],
    vehicles: list[Vehicle],
    resources: list[ResourceType],
    rainfall_mm_hr: float,
    busy_vehicle_ids: set[str],
) -> tuple[list[VehicleLoadPlan], dict[str, float]]:
    """
    Assign one or more IDLE vehicles to carry `items` from `warehouse` to `camp`.
    Respects weight, volume, mode, wading depth, and single-active-trip invariant.
    Returns (load_plans, unassigned_items).
    """
    res_map = {r.id: r for r in resources}
    remaining = {k: v for k, v in items.items() if v > 0}
    if not remaining:
        return [], {}

    plans: list[VehicleLoadPlan] = []
    # Sort resources: life_critical first
    ordered_res = sorted(
        remaining.keys(),
        key=lambda rid: (0 if (res_map.get(rid) and res_map[rid].life_critical) else 1, rid),
    )

    while any(v > 0 for v in remaining.values()):
        total_kg, total_m3 = _cargo_metrics(remaining, res_map)
        candidates: list[tuple[float, float, Vehicle, RouteResult]] = []

        for veh in vehicles:
            if veh.id in busy_vehicle_ids or veh.status != "IDLE" or veh.current_delivery_id is not None:
                continue
            if veh.mode == "WATER" and not warehouse.has_jetty:
                continue
            route = find_safe_route(
                db,
                from_node_id=warehouse.node_id,
                to_node_id=camp_node_id,
                mode=veh.mode,
                max_wading_depth_m=veh.max_wading_depth_m,
                rainfall_mm_hr=rainfall_mm_hr,
                include_loading=True,
            )
            if route is None:
                continue
            # Prefer earliest safe arrival, then least wasted capacity (or best fit)
            waste = max(0.0, veh.capacity_kg - total_kg) + max(0.0, (veh.capacity_m3 - total_m3) * 100.0)
            # Also prefer vehicles located at this warehouse
            reloc_penalty = 0.0 if veh.current_node_id == warehouse.node_id else 5.0
            candidates.append((route.eta_min + reloc_penalty, waste, veh, route))

        if not candidates:
            break

        candidates.sort(key=lambda x: (x[0], x[1], x[2].id))
        _, _, chosen_veh, chosen_route = candidates[0]

        # Pack as much of `remaining` as fits in chosen_veh
        cargo: dict[str, float] = {}
        used_kg = 0.0
        used_m3 = 0.0

        for rid in ordered_res:
            qty = remaining.get(rid, 0.0)
            if qty <= 0:
                continue
            rt = res_map[rid]
            avail_kg = max(0.0, chosen_veh.capacity_kg - used_kg)
            avail_m3 = max(0.0, chosen_veh.capacity_m3 - used_m3)
            max_by_kg = avail_kg / rt.kg_per_unit if rt.kg_per_unit > 0 else qty
            max_by_m3 = avail_m3 / rt.m3_per_unit if rt.m3_per_unit > 0 else qty
            fit = min(qty, max_by_kg, max_by_m3)
            if rt.unit in ("kits", "packs", "pkts", "pcs"):
                fit = float(int(fit))
            else:
                fit = round(fit, 2)
            if fit > 0:
                cargo[rid] = fit
                used_kg += fit * rt.kg_per_unit
                used_m3 += fit * rt.m3_per_unit
                remaining[rid] = round(max(0.0, qty - fit), 2)

        if not cargo:
            break

        busy_vehicle_ids.add(chosen_veh.id)
        plans.append(
            VehicleLoadPlan(
                vehicle_id=chosen_veh.id,
                warehouse_id=warehouse.id,
                camp_id=camp_id,
                cargo=cargo,
                route=chosen_route,
                weight_kg=round(used_kg, 2),
                volume_m3=round(used_m3, 4),
            )
        )

    unassigned = {k: v for k, v in remaining.items() if v > 0}
    return plans, unassigned
