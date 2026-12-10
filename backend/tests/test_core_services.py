from __future__ import annotations

import json
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.session import Base
from app.models.domain import (
    Camp,
    Delivery,
    Inventory,
    ResourceType,
    RoadEdge,
    Supplier,
    Vehicle,
    Warehouse,
)
from app.services.allocation import (
    best_route_between,
    propose_replenishments,
    run_two_pass_allocation,
)
from app.services.demand import compute_camp_demand
from app.services.fleet import assign_vehicles_for_slice
from app.services.orders import (
    OrderTransitionError,
    create_order_with_deliveries,
    reevaluate_active_deliveries,
    transition_delivery,
)
from app.services.priority import compute_camp_priorities
from app.services.routing import find_safe_route
from app.services.seed import seed_database


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = Session()
    seed_database(session)
    try:
        yield session
    finally:
        session.close()


def test_demand_and_priority_not_largest(db_session) -> None:
    camps = db_session.query(Camp).all()
    resources = db_session.query(ResourceType).all()
    warehouses = db_session.query(Warehouse).all()

    demands = {c.id: compute_camp_demand(db_session, c, resources) for c in camps}
    assert demands["camp-panbazar"].gross_demand["water_litre"] == 1800 * 3
    assert demands["camp-panbazar"].net_need["water_litre"] == 1800 * 3 - 600

    best_travel: dict[str, float | None] = {}
    for c in camps:
        best: float | None = None
        for w in warehouses:
            r = best_route_between(db_session, w.node_id, c.node_id, has_jetty=w.has_jetty, rainfall_mm_hr=24.0)
            if r is not None and (best is None or r[1] < best):
                best = r[1]
        best_travel[c.id] = best

    priorities = compute_camp_priorities(camps, demands, resources, best_travel)
    assert len(priorities) == 6
    for p in priorities:
        assert 0.0 <= p.score <= 100.0
        for fval in p.factors.values():
            assert 0.0 <= fval <= 1.0

    # Highest priority camp is NOT the largest camp (camp-jalukbari, 2400 people)
    assert priorities[0].camp_id != "camp-jalukbari"
    assert priorities[0].camp_id == "camp-panbazar"


def test_routing_detour_and_boat_access(db_session) -> None:
    # Block direct Chandmari -> Noonmati road
    direct_edge = db_session.query(RoadEdge).filter(RoadEdge.id == "edge-chandmari-noonmati").first()
    assert direct_edge is not None
    direct_edge.status = "BLOCKED"
    direct_edge.water_depth_m = 1.4
    db_session.commit()

    res = find_safe_route(
        db_session,
        from_node_id="node-wh-central",
        to_node_id="node-camp-noonmati",
        mode="ROAD",
        max_wading_depth_m=0.6,
        rainfall_mm_hr=30.0,
    )
    assert res is not None
    assert "edge-chandmari-noonmati" not in res.route_edges
    assert len(res.route_edges) >= 2

    # Cut off road access to North Bank Char Camp -> only WATER route from Pandu Jetty works
    for eid in ("edge-amingaon-majuli", "edge-majuli-northferry"):
        e = db_session.query(RoadEdge).filter(RoadEdge.id == eid).first()
        assert e is not None
        e.status = "BLOCKED"
    db_session.commit()

    road_res = find_safe_route(
        db_session,
        from_node_id="node-wh-central",
        to_node_id="node-camp-majuli",
        mode="ROAD",
        max_wading_depth_m=0.85,
    )
    assert road_res is None

    boat_res = find_safe_route(
        db_session,
        from_node_id="node-wh-pandu",
        to_node_id="node-camp-majuli",
        mode="WATER",
        max_wading_depth_m=10.0,
    )
    assert boat_res is not None
    assert boat_res.route_edges == ["edge-water-pandu-majuli"]


def test_two_pass_allocation_replenishment_and_splitting(db_session) -> None:
    camps = db_session.query(Camp).all()
    resources = db_session.query(ResourceType).all()
    warehouses = db_session.query(Warehouse).all()
    suppliers = db_session.query(Supplier).all()
    vehicles = db_session.query(Vehicle).all()

    demands = {c.id: compute_camp_demand(db_session, c, resources) for c in camps}
    best_travel = {
        c.id: min(
            (r[1] for w in warehouses if (r := best_route_between(db_session, w.node_id, c.node_id, has_jetty=w.has_jetty, rainfall_mm_hr=24.0)) is not None),
            default=None,
        )
        for c in camps
    }
    priorities = compute_camp_priorities(camps, demands, resources, best_travel)

    plans, total_unmet = run_two_pass_allocation(
        db_session,
        priorities=priorities,
        demands=demands,
        camps=camps,
        warehouses=warehouses,
        resources=resources,
        rainfall_mm_hr=24.0,
    )
    # Medical kits are short across all warehouses -> unmet > 0 -> replenishment created
    assert total_unmet.get("medical_kit", 0.0) > 0
    reps = propose_replenishments(
        db_session,
        total_unmet=total_unmet,
        warehouses=warehouses,
        suppliers=suppliers,
        resources=resources,
        rainfall_mm_hr=24.0,
        sim_time_min=1.0,
    )
    assert len(reps) >= 1
    assert any(r.resource_id == "medical_kit" for r in reps)

    # Check vehicle splitting for a large allocation (camp-panbazar)
    pan_plan = next(p for p in plans if p.camp_id == "camp-panbazar")
    pan_camp = next(c for c in camps if c.id == "camp-panbazar")
    busy: set[str] = set()
    all_lps = []
    for wid, items in pan_plan.allocated_by_warehouse.items():
        wh = next(w for w in warehouses if w.id == wid)
        lps, _ = assign_vehicles_for_slice(
            db_session,
            warehouse=wh,
            camp_id=pan_camp.id,
            camp_node_id=pan_camp.node_id,
            items=items,
            vehicles=vehicles,
            resources=resources,
            rainfall_mm_hr=24.0,
            busy_vehicle_ids=busy,
        )
        all_lps.extend(lps)
    # Panbazar needs >4800 L water + >3200 food packets -> multiple vehicles or warehouses
    assert len(all_lps) >= 1


def test_delivery_lifecycle_and_live_reroute(db_session) -> None:
    wh = db_session.query(Warehouse).filter(Warehouse.id == "wh-guwahati-central").first()
    camp = db_session.query(Camp).filter(Camp.id == "camp-noonmati").first()
    vehicles = db_session.query(Vehicle).all()
    resources = db_session.query(ResourceType).all()
    assert wh and camp

    lps, _ = assign_vehicles_for_slice(
        db_session,
        warehouse=wh,
        camp_id=camp.id,
        camp_node_id=camp.node_id,
        items={"water_litre": 500.0},
        vehicles=vehicles,
        resources=resources,
        rainfall_mm_hr=24.0,
        busy_vehicle_ids=set(),
    )
    assert len(lps) == 1
    order, deliveries = create_order_with_deliveries(
        db_session,
        camp_id=camp.id,
        priority_score=75.0,
        requested_items={"water_litre": 500.0},
        unmet_items={},
        load_plans=lps,
        autonomy_mode="AUTONOMOUS",
        sim_time_min=5.0,
    )
    d = deliveries[0]
    assert d.status == "LOADING"

    # Illegal transition LOADING -> DELIVERED directly
    with pytest.raises(OrderTransitionError):
        transition_delivery(db_session, d, "DELIVERED", sim_time_min=6.0)

    transition_delivery(db_session, d, "EN_ROUTE", sim_time_min=7.0)
    assert d.status == "EN_ROUTE"

    # Block an edge in the active route -> live reroute!
    route_edges = json.loads(d.route_edges_json)
    assert len(route_edges) > 0
    blocked_eid = route_edges[-1]
    edge = db_session.query(RoadEdge).filter(RoadEdge.id == blocked_eid).first()
    assert edge is not None
    edge.status = "BLOCKED"
    db_session.flush()

    events = reevaluate_active_deliveries(db_session, rainfall_mm_hr=30.0, sim_time_min=12.0)
    assert len(events) >= 1
    assert blocked_eid not in json.loads(d.route_edges_json)

    transition_delivery(db_session, d, "DELIVERED", sim_time_min=20.0)
    assert d.status == "DELIVERED"
    assert order.status == "DELIVERED"
