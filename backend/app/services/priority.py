from __future__ import annotations

import math
from dataclasses import dataclass

from app.models.domain import Camp, ResourceType
from app.services.demand import CampDemand
from app.services.planning_config import PLANNING_HORIZON_HOURS, PRIORITY_WEIGHTS


@dataclass
class CampPriorityResult:
    camp_id: str
    score: float
    rank: int
    factors: dict[str, float]
    weights: dict[str, float]
    reachable: bool
    best_travel_min: float | None


def _clamp01(val: float) -> float:
    return max(0.0, min(1.0, val))


def compute_camp_priorities(
    camps: list[Camp],
    demands: dict[str, CampDemand],
    resources: list[ResourceType],
    best_travel_minutes: dict[str, float | None],
) -> list[CampPriorityResult]:
    if not camps:
        return []

    max_pop = max(c.population for c in camps) or 1
    res_map = {r.id: r for r in resources}
    results: list[CampPriorityResult] = []

    for camp in camps:
        dem = demands[camp.id]
        s_val = _clamp01(camp.severity / 4.0)
        p_val = _clamp01(math.sqrt(camp.population / max_pop))

        # U: urgency = 1 - lowest_hours_of_supply_among(water, food, medicine) / 24
        hours_list: list[float] = []
        for key in ("water_litre", "food_packet", "medicine_pack"):
            gross = dem.gross_demand.get(key, 0.0)
            if gross <= 0:
                continue
            oh = dem.on_hand.get(key, 0.0) + dem.in_transit.get(key, 0.0)
            hours = (oh / gross) * PLANNING_HORIZON_HOURS
            hours_list.append(min(PLANNING_HORIZON_HOURS, hours))
        lowest_hours = min(hours_list) if hours_list else PLANNING_HORIZON_HOURS
        u_val = _clamp01(1.0 - (lowest_hours / PLANNING_HORIZON_HOURS))

        # M: 0.5*min(1, medical_cases/50) + 0.5*min(1, (vulnerable/pop)/0.4)
        vuln_ratio = (camp.vulnerable_count / camp.population) if camp.population > 0 else 0.0
        m_val = _clamp01(
            0.5 * min(1.0, camp.medical_cases / 50.0)
            + 0.5 * min(1.0, vuln_ratio / 0.4)
        )

        # G: weighted share of demand not covered
        total_w = 0.0
        uncovered_w = 0.0
        for r_id, gross_qty in dem.gross_demand.items():
            if gross_qty <= 0:
                continue
            rt = res_map.get(r_id)
            w = 2.0 if (rt and rt.life_critical) else 1.0
            total_w += w
            uncovered_ratio = min(1.0, dem.net_need.get(r_id, 0.0) / gross_qty)
            uncovered_w += w * uncovered_ratio
        g_val = _clamp01(uncovered_w / total_w) if total_w > 0 else 0.0

        # D: accessibility = 1 - min(1, best_safe_travel_minutes / 120)
        travel = best_travel_minutes.get(camp.id)
        reachable = travel is not None
        if travel is None:
            d_val = 0.0
        else:
            d_val = _clamp01(1.0 - min(1.0, travel / 120.0))

        factors = {
            "S": round(s_val, 4),
            "P": round(p_val, 4),
            "U": round(u_val, 4),
            "M": round(m_val, 4),
            "G": round(g_val, 4),
            "D": round(d_val, 4),
        }
        raw_score = 100.0 * sum(PRIORITY_WEIGHTS[k] * factors[k] for k in PRIORITY_WEIGHTS)
        results.append(
            CampPriorityResult(
                camp_id=camp.id,
                score=round(raw_score, 2),
                rank=0,
                factors=factors,
                weights=dict(PRIORITY_WEIGHTS),
                reachable=reachable,
                best_travel_min=round(travel, 2) if travel is not None else None,
            )
        )

    # Tie-break: score desc, M desc, U desc, camp_id asc
    results.sort(key=lambda r: (-r.score, -r.factors["M"], -r.factors["U"], r.camp_id))
    for idx, res in enumerate(results, start=1):
        res.rank = idx
    return results
