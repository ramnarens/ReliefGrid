from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.session import Base
from app.models.domain import Camp, Inventory, RoadEdge, RoadNode, Vehicle, Warehouse
from app.services.inventory import (
    InventoryError,
    adjust_stock,
    credit_stock,
    deduct_for_departure,
    release_reservation,
    reserve_stock,
)
from app.services.seed import seed_database


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = Session()
    try:
        yield session
    finally:
        session.close()


def test_seed_and_reset(db_session) -> None:
    sim = seed_database(db_session)
    assert sim.status == "READY"
    assert db_session.query(Camp).count() == 6
    assert db_session.query(Warehouse).count() == 3
    assert db_session.query(Vehicle).count() == 10
    assert db_session.query(RoadNode).count() == 40
    assert db_session.query(RoadEdge).count() == 69

    # Mutate and reset
    inv = db_session.query(Inventory).filter(
        Inventory.owner_type == "WAREHOUSE",
        Inventory.owner_id == "wh-guwahati-central",
        Inventory.resource_id == "water_litre",
    ).first()
    assert inv is not None
    orig = inv.on_hand
    inv.on_hand = 0.0
    db_session.commit()

    seed_database(db_session, force_reset=True)
    inv_after = db_session.query(Inventory).filter(
        Inventory.owner_type == "WAREHOUSE",
        Inventory.owner_id == "wh-guwahati-central",
        Inventory.resource_id == "water_litre",
    ).first()
    assert inv_after is not None
    assert inv_after.on_hand == orig


def test_inventory_ledger_invariants(db_session) -> None:
    seed_database(db_session)
    # Reserve, release, deduct, credit
    inv = reserve_stock(
        db_session,
        owner_type="WAREHOUSE",
        owner_id="wh-guwahati-central",
        resource_id="medical_kit",
        quantity=5.0,
        reason="TEST_RESERVE",
        reference_id="ord-1",
        sim_time_min=1.0,
    )
    assert inv.reserved == 5.0
    assert inv.on_hand == 12.0

    # Cannot over-reserve
    with pytest.raises(InventoryError):
        reserve_stock(
            db_session,
            owner_type="WAREHOUSE",
            owner_id="wh-guwahati-central",
            resource_id="medical_kit",
            quantity=10.0,
            reason="OVER_RESERVE",
            reference_id="ord-2",
            sim_time_min=1.0,
        )

    release_reservation(
        db_session,
        owner_type="WAREHOUSE",
        owner_id="wh-guwahati-central",
        resource_id="medical_kit",
        quantity=2.0,
        reason="TEST_RELEASE",
        reference_id="ord-1",
        sim_time_min=2.0,
    )
    assert inv.reserved == 3.0

    deduct_for_departure(
        db_session,
        owner_type="WAREHOUSE",
        owner_id="wh-guwahati-central",
        resource_id="medical_kit",
        quantity=3.0,
        reason="TEST_DEPART",
        reference_id="del-1",
        sim_time_min=3.0,
    )
    assert inv.on_hand == 9.0
    assert inv.reserved == 0.0

    credit_stock(
        db_session,
        owner_type="CAMP",
        owner_id="camp-panbazar",
        resource_id="medical_kit",
        quantity=3.0,
        reason="TEST_DELIVER",
        reference_id="del-1",
        sim_time_min=10.0,
    )
    camp_inv = db_session.query(Inventory).filter(
        Inventory.owner_type == "CAMP",
        Inventory.owner_id == "camp-panbazar",
        Inventory.resource_id == "medical_kit",
    ).first()
    assert camp_inv is not None
    assert camp_inv.on_hand == 5.0

    with pytest.raises(InventoryError):
        adjust_stock(
            db_session,
            owner_type="WAREHOUSE",
            owner_id="wh-guwahati-central",
            resource_id="medical_kit",
            delta=-100.0,
            reason="INVALID",
            reference_id="op-1",
            sim_time_min=11.0,
        )
