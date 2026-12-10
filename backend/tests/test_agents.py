from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.agents.graph import run_planning_workflow
from app.agents.weather import raise_dedup_alert, run_weather_agent
from app.db.session import Base
from app.models.domain import AgentMessage, AgentRun, Alert, AllocationDecision, Delivery, ReliefOrder, ReplenishmentOrder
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


def test_alert_deduplication(db_session) -> None:
    a1 = raise_dedup_alert(
        db_session,
        dedup_key="test-key",
        severity="HIGH",
        region="Guwahati",
        title="Test Alert",
        message="Msg 1",
        source="SIMULATED",
        sim_time_min=1.0,
    )
    a2 = raise_dedup_alert(
        db_session,
        dedup_key="test-key",
        severity="HIGH",
        region="Guwahati",
        title="Test Alert",
        message="Msg 2",
        source="SIMULATED",
        sim_time_min=2.0,
    )
    assert a1 is not None
    assert a2 is None
    assert db_session.query(Alert).filter(Alert.dedup_key == "test-key").count() == 1


def test_weather_agent_standalone(db_session) -> None:
    out = run_weather_agent(db_session, sim_time_min=0.0)
    assert out.risk_level in ("LOW", "MODERATE", "HIGH", "CRITICAL")
    assert out.rainfall_mm_hr > 0


def test_langgraph_planning_workflow(db_session) -> None:
    res = run_planning_workflow(db_session, trigger="UNIT_TEST", sim_time_min=5.0)
    assert res["status"] == "COMPLETED"
    assert res["coordination_result"]["orders_created"] >= 1
    assert res["coordination_result"]["deliveries_created"] >= 1
    assert res["coordination_result"]["replenishments_created"] >= 1

    assert db_session.query(AgentRun).count() == 1
    assert db_session.query(AgentMessage).count() >= 6
    assert db_session.query(ReliefOrder).count() >= 1
    assert db_session.query(Delivery).count() >= 1
    assert db_session.query(ReplenishmentOrder).count() >= 1
    assert db_session.query(AllocationDecision).count() == 6
