from __future__ import annotations

import json
from dataclasses import dataclass
import networkx as nx
from sqlalchemy.orm import Session

from app.models.domain import RoadEdge, RoadNode
from app.services.planning_config import (
    LOADING_UNLOADING_MIN,
    RAIN_SLOWDOWN_HEAVY_MM_HR,
    RAIN_SLOWDOWN_MODERATE_MM_HR,
    RISK_PENALTY,
)


@dataclass
class RouteResult:
    route_nodes: list[str]
    route_edges: list[str]
    geometry: list[list[float]]
    distance_km: float
    travel_min: float
    eta_min: float
    risk_level: str
    avoid_reason: str
    alternative: dict | None = None


def _rain_factor(rainfall_mm_hr: float) -> float:
    if rainfall_mm_hr >= RAIN_SLOWDOWN_HEAVY_MM_HR:
        return 0.65
    if rainfall_mm_hr >= RAIN_SLOWDOWN_MODERATE_MM_HR:
        return 0.80
    return 1.0


def build_graph(
    edges: list[RoadEdge],
    *,
    mode: str,
    max_wading_depth_m: float,
    rainfall_mm_hr: float,
    ignore_blocks: bool = False,
    penalize_edge_id: str | None = None,
) -> nx.Graph:
    g = nx.Graph()
    rain_mult = _rain_factor(rainfall_mm_hr)

    for e in edges:
        if e.mode != mode:
            continue
        if not ignore_blocks:
            if e.status == "BLOCKED":
                continue
            if mode == "ROAD" and e.water_depth_m > max_wading_depth_m:
                continue

        eff_speed = max(5.0, e.speed_kmh * rain_mult)
        base_min = (e.distance_km / eff_speed) * 60.0
        penalty = RISK_PENALTY.get(e.status, 1.0)
        if ignore_blocks and e.status == "BLOCKED":
            penalty = 1.0
        cost = base_min * penalty
        if penalize_edge_id and e.id == penalize_edge_id:
            cost *= 5.0

        g.add_edge(
            e.from_node_id,
            e.to_node_id,
            edge_id=e.id,
            edge=e,
            weight=cost,
            travel_min=base_min,
            distance_km=e.distance_km,
        )
    return g


def _extract_path_details(
    g: nx.Graph, path_nodes: list[str], node_map: dict[str, RoadNode]
) -> tuple[list[str], list[list[float]], float, float, str]:
    route_edges: list[str] = []
    geometry: list[list[float]] = []
    total_dist = 0.0
    total_travel = 0.0
    max_risk = "LOW"

    for i in range(len(path_nodes) - 1):
        u, v = path_nodes[i], path_nodes[i + 1]
        data = g[u][v]
        edge: RoadEdge = data["edge"]
        route_edges.append(edge.id)
        total_dist += edge.distance_km
        total_travel += data["travel_min"]
        if edge.status == "RISKY":
            max_risk = "MODERATE"

        pts = json.loads(edge.geometry_json)
        # Ensure geometry direction matches u -> v
        u_node = node_map.get(u)
        if u_node and pts:
            d_first = abs(pts[0][0] - u_node.lat) + abs(pts[0][1] - u_node.lng)
            d_last = abs(pts[-1][0] - u_node.lat) + abs(pts[-1][1] - u_node.lng)
            if d_last < d_first:
                pts = list(reversed(pts))
        if geometry and pts:
            geometry.extend(pts[1:])
        else:
            geometry.extend(pts)

    return route_edges, geometry, round(total_dist, 2), round(total_travel, 2), max_risk


def find_safe_route(
    db: Session,
    *,
    from_node_id: str,
    to_node_id: str,
    mode: str = "ROAD",
    max_wading_depth_m: float = 0.6,
    rainfall_mm_hr: float = 20.0,
    include_loading: bool = True,
) -> RouteResult | None:
    if from_node_id == to_node_id:
        return RouteResult(
            route_nodes=[from_node_id],
            route_edges=[],
            geometry=[],
            distance_km=0.0,
            travel_min=0.0,
            eta_min=LOADING_UNLOADING_MIN if include_loading else 0.0,
            risk_level="LOW",
            avoid_reason="",
            alternative=None,
        )

    nodes = db.query(RoadNode).all()
    node_map = {n.id: n for n in nodes}
    edges = db.query(RoadEdge).all()

    g = build_graph(
        edges,
        mode=mode,
        max_wading_depth_m=max_wading_depth_m,
        rainfall_mm_hr=rainfall_mm_hr,
        ignore_blocks=False,
    )
    if from_node_id not in g or to_node_id not in g:
        return None

    try:
        path = nx.shortest_path(g, from_node_id, to_node_id, weight="weight")
    except nx.NetworkXNoPath:
        return None

    route_edges, geometry, dist_km, travel_min, risk = _extract_path_details(g, path, node_map)

    # Check if a direct route (ignoring blocks) would have been shorter -> explain avoid_reason
    avoid_reason = ""
    g_unblocked = build_graph(
        edges,
        mode=mode,
        max_wading_depth_m=10.0,
        rainfall_mm_hr=rainfall_mm_hr,
        ignore_blocks=True,
    )
    if from_node_id in g_unblocked and to_node_id in g_unblocked:
        try:
            direct_path = nx.shortest_path(g_unblocked, from_node_id, to_node_id, weight="weight")
            direct_edges, _, direct_dist, _, _ = _extract_path_details(g_unblocked, direct_path, node_map)
            blocked_used = [
                eid for eid in direct_edges
                if eid not in route_edges
            ]
            if blocked_used and direct_edges != route_edges:
                edge_lookup = {e.id: e for e in edges}
                reasons = [
                    f"{edge_lookup[eid].name} ({edge_lookup[eid].status})"
                    for eid in blocked_used
                    if eid in edge_lookup and (edge_lookup[eid].status == "BLOCKED" or edge_lookup[eid].water_depth_m > max_wading_depth_m)
                ]
                if reasons:
                    avoid_reason = f"Detoured around {', '.join(reasons[:2])} (+{round(max(0.0, dist_km - direct_dist), 1)} km)"
        except nx.NetworkXNoPath:
            pass

    # Compute up to one distinct alternative route
    alt_dict: dict | None = None
    if route_edges:
        mid_edge_id = route_edges[len(route_edges) // 2]
        g_alt = build_graph(
            edges,
            mode=mode,
            max_wading_depth_m=max_wading_depth_m,
            rainfall_mm_hr=rainfall_mm_hr,
            ignore_blocks=False,
            penalize_edge_id=mid_edge_id,
        )
        try:
            alt_path = nx.shortest_path(g_alt, from_node_id, to_node_id, weight="weight")
            alt_edges, alt_geom, alt_dist, alt_travel, alt_risk = _extract_path_details(g_alt, alt_path, node_map)
            if alt_edges != route_edges:
                alt_dict = {
                    "route_nodes": alt_path,
                    "route_edges": alt_edges,
                    "geometry": alt_geom,
                    "distance_km": alt_dist,
                    "travel_min": alt_travel,
                    "eta_min": round(alt_travel + (LOADING_UNLOADING_MIN if include_loading else 0.0), 1),
                    "risk_level": alt_risk,
                }
        except nx.NetworkXNoPath:
            pass

    eta_min = round(travel_min + (LOADING_UNLOADING_MIN if include_loading else 0.0), 1)
    return RouteResult(
        route_nodes=path,
        route_edges=route_edges,
        geometry=geometry,
        distance_km=dist_km,
        travel_min=travel_min,
        eta_min=eta_min,
        risk_level=risk,
        avoid_reason=avoid_reason,
        alternative=alt_dict,
    )
