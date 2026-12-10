from __future__ import annotations

import json
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.session import Base
from app.models.domain import (
    AllocationDecision,
    Delivery,
    Inventory,
    ReliefOrder,
    ReplenishmentOrder,
    RoadEdge,
    SimState,
    Vehicle,
)
from app.services.seed import seed_database
from app.services.simulation import build_summary_report, step_simulation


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


def _check_invariants(db) -> None:
    # 1. Stock never negative and reserved <= on_hand
    for inv in db.query(Inventory).all():
        assert inv.on_hand >= -1e-6, f"Negative on_hand on {inv.owner_id} {inv.resource_id}: {inv.on_hand}"
        assert inv.reserved >= -1e-6, f"Negative reserved on {inv.owner_id} {inv.resource_id}: {inv.reserved}"
        assert inv.reserved <= inv.on_hand + 1e-6, (
            f"Reserved {inv.reserved} > on_hand {inv.on_hand} on {inv.owner_id} {inv.resource_id}"
        )

    # 2. No active delivery route uses a BLOCKED edge
    edge_map = {e.id: e for e in db.query(RoadEdge).all()}
    for d in db.query(Delivery).filter(Delivery.status.in_(["RESERVED", "LOADING", "EN_ROUTE"])).all():
        for eid in json.loads(d.route_edges_json or "[]"):
            assert edge_map[eid].status != "BLOCKED", f"Active delivery {d.id} routes over BLOCKED edge {eid}"

    # 3. No vehicle holds two active trips
    active_vehs = [
        d.vehicle_id
        for d in db.query(Delivery).filter(Delivery.status.in_(["PROPOSED", "APPROVED", "RESERVED", "LOADING", "EN_ROUTE"])).all()
    ]
    assert len(active_vehs) == len(set(active_vehs)), "Vehicle assigned to multiple active deliveries"


def test_full_headless_scenario_and_invariants(db_session) -> None:
    sim = db_session.query(SimState).first()
    assert sim is not None
    sim.status = "RUNNING"
    db_session.commit()

    # Run 32 steps of 2.0 sim minutes = 64 simulated minutes
    for _ in range(32):
        step_simulation(db_session, delta_sim_min=2.0)
        _check_invariants(db_session)

    # (a) medical_kit shortage triggered a supplier ReplenishmentOrder
    reps = db_session.query(ReplenishmentOrder).all()
    assert any(r.resource_id == "medical_kit" for r in reps), "Expected medical_kit replenishment order"

    # (b) Highest-priority camp is not the largest camp (camp-jalukbari)
    top_alloc = db_session.query(AllocationDecision).order_by(AllocationDecision.rank.asc()).first()
    assert top_alloc is not None
    assert top_alloc.camp_id != "camp-jalukbari"

    # (c) At least one delivery has an avoid_reason (detour around blocked road)
    all_dels = db_session.query(Delivery).all()
    assert any(d.avoid_reason for d in all_dels), "Expected at least one delivery with avoid_reason detour"

    # (d) North Bank Char Camp (camp-majuli) is served by boat
    majuli_dels = [d for d in all_dels if d.camp_id == "camp-majuli"]
    assert len(majuli_dels) >= 1
    veh_map = {v.id: v for v in db_session.query(Vehicle).all()}
    assert any(veh_map[d.vehicle_id].mode == "WATER" for d in majuli_dels), "Expected boat delivery to camp-majuli"

    # (e) At least one delivery was rerouted mid-route (or ON_HOLD if no path)
    rerouted = [
        d for d in all_dels
        if any(h.get("status") == "REROUTED" for h in json.loads(d.status_history_json or "[]"))
    ]
    assert len(rerouted) >= 1, "Expected at least one live mid-route reroute"

    # (f) At least one order split across multiple deliveries/vehicles
    orders = db_session.query(ReliefOrder).all()
    assert any(
        len([d for d in all_dels if d.order_id == o.id]) > 1
        for o in orders
    ), "Expected at least one order split across multiple vehicles/warehouses"

    # Final summary generated
    summary = build_summary_report(db_session)
    assert summary["deliveries_completed"] > 0
    assert summary["people_reached"] > 0
    assert summary["reroutes_executed"] >= 1
