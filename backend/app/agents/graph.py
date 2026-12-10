from __future__ import annotations

import json
import time
import uuid
from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.agents.allocation import run_allocation_agent
from app.agents.coordination import validate_and_commit_plan
from app.agents.route import run_route_agent
from app.agents.state import BlackboardState
from app.agents.supply import run_supply_agent
from app.agents.vehicle import run_vehicle_agent
from app.agents.weather import run_weather_agent
from app.models.domain import AgentMessage, AgentRun


def _persist_message(
    db: Session,
    *,
    run_id: str,
    sequence: int,
    from_agent: str,
    to_agent: str,
    msg_type: str,
    summary: str,
    payload: dict,
    data_source: str,
    narrative_source: str,
    duration_ms: int,
    sim_time_min: float,
) -> dict:
    row = AgentMessage(
        run_id=run_id,
        sequence=sequence,
        from_agent=from_agent,
        to_agent=to_agent,
        msg_type=msg_type,
        summary=summary,
        payload_json=json.dumps(payload),
        data_source=data_source,
        narrative_source=narrative_source,
        duration_ms=duration_ms,
        sim_time_min=sim_time_min,
    )
    db.add(row)
    db.flush()
    return {
        "run_id": run_id,
        "sequence": sequence,
        "from_agent": from_agent,
        "to_agent": to_agent,
        "type": msg_type,
        "summary": summary,
        "payload": payload,
        "data_source": data_source,
        "narrative_source": narrative_source,
        "duration_ms": duration_ms,
        "sim_time_min": sim_time_min,
    }


def run_planning_workflow(
    db: Session,
    *,
    trigger: str,
    sim_time_min: float,
    on_message: callable | None = None,
) -> dict:
    """Execute the LangGraph multi-agent planning workflow synchronously and persist all messages."""
    run_id = f"run-{uuid.uuid4().hex[:8]}"
    agent_run = AgentRun(
        id=run_id,
        trigger=trigger,
        status="RUNNING",
        iteration_count=1,
        started_sim_min=sim_time_min,
    )
    db.add(agent_run)
    db.flush()

    def emit(
        state: BlackboardState,
        *,
        from_agent: str,
        to_agent: str,
        msg_type: str,
        summary: str,
        payload: dict,
        duration_ms: int,
        data_source: str = "SIMULATED",
        narrative_source: str = "Rule-based",
    ) -> list[dict]:
        seq = state.get("sequence", 0) + 1
        state["sequence"] = seq
        msg = _persist_message(
            db,
            run_id=run_id,
            sequence=seq,
            from_agent=from_agent,
            to_agent=to_agent,
            msg_type=msg_type,
            summary=summary,
            payload=payload,
            data_source=data_source,
            narrative_source=narrative_source,
            duration_ms=duration_ms,
            sim_time_min=sim_time_min,
        )
        msgs = list(state.get("messages", []))
        msgs.append(msg)
        if on_message:
            on_message(msg)
        return msgs

    def weather_node(state: BlackboardState) -> BlackboardState:
        t0 = time.perf_counter()
        out = run_weather_agent(db, sim_time_min)
        ms = int((time.perf_counter() - t0) * 1000)
        summary = (
            f"Weather risk {out.risk_level}: rain {out.rainfall_mm_hr:.1f} mm/hr, "
            f"river {out.river_level_m:.2f} m, {len(out.active_flood_zones)} active flood zones."
        )
        msgs = emit(
            state,
            from_agent="Weather Monitoring",
            to_agent="Route Optimisation",
            msg_type="OBSERVATION",
            summary=summary,
            payload=out.model_dump(),
            duration_ms=ms,
            data_source=out.source,
        )
        return {"weather_findings": out.model_dump(), "messages": msgs, "sequence": state["sequence"]}

    def route_assess_node(state: BlackboardState) -> BlackboardState:
        t0 = time.perf_counter()
        rain = state["weather_findings"]["rainfall_mm_hr"]
        out = run_route_agent(db, rainfall_mm_hr=rain, sim_time_min=sim_time_min, reroute_deliveries=True)
        ms = int((time.perf_counter() - t0) * 1000)
        summary = (
            f"Assessed road & water graph: {out.blocked_edge_count} blocked, {out.risky_edge_count} risky, "
            f"{len(out.rerouted_deliveries)} deliveries rerouted, {len(out.isolated_camps)} isolated camps."
        )
        msgs = emit(
            state,
            from_agent="Route Optimisation",
            to_agent="Supply Chain",
            msg_type="OBSERVATION",
            summary=summary,
            payload=out.model_dump(),
            duration_ms=ms,
        )
        return {"route_assessment": out.model_dump(), "messages": msgs, "sequence": state["sequence"]}

    def supply_node(state: BlackboardState) -> BlackboardState:
        t0 = time.perf_counter()
        out = run_supply_agent(db)
        ms = int((time.perf_counter() - t0) * 1000)
        summary = (
            f"Checked warehouse & supplier stock: {len(out.low_stock_items)} low-stock alerts; "
            f"available water={out.total_available.get('water_litre', 0):.0f} L, "
            f"medical_kits={out.total_available.get('medical_kit', 0):.0f}."
        )
        msgs = emit(
            state,
            from_agent="Supply Chain",
            to_agent="Resource Allocation",
            msg_type="OBSERVATION",
            summary=summary,
            payload=out.model_dump(),
            duration_ms=ms,
        )
        return {"supply_findings": out.model_dump(), "messages": msgs, "sequence": state["sequence"]}

    def allocation_node(state: BlackboardState) -> BlackboardState:
        t0 = time.perf_counter()
        rain = state["weather_findings"]["rainfall_mm_hr"]
        best_travel = state["route_assessment"]["best_travel_minutes"]
        excl = state.get("excluded_warehouses", {})
        out = run_allocation_agent(
            db,
            best_travel_minutes=best_travel,
            rainfall_mm_hr=rain,
            excluded_warehouses=excl,
        )
        ms = int((time.perf_counter() - t0) * 1000)
        top = out["plans"][0] if out["plans"] else None
        unmet = out.get("total_unmet", {})
        summary = (
            f"Iteration {state.get('iteration', 1)}: ranked {len(out['plans'])} camps "
            f"(top: {top['camp_id']} score {top['priority_score']:.1f}). "
            f"Unmet: {unmet if unmet else 'none'}."
        )
        msgs = emit(
            state,
            from_agent="Resource Allocation",
            to_agent="Vehicle Tracking",
            msg_type="PROPOSAL",
            summary=summary,
            payload={"top_camp": top["camp_id"] if top else None, "total_unmet": unmet, "camp_count": len(out["plans"])},
            duration_ms=ms,
        )
        return {"allocation_plan": out, "messages": msgs, "sequence": state["sequence"]}

    def vehicle_node(state: BlackboardState) -> BlackboardState:
        t0 = time.perf_counter()
        rain = state["weather_findings"]["rainfall_mm_hr"]
        plans = state["allocation_plan"]["plans"]
        out = run_vehicle_agent(db, allocation_plans=plans, rainfall_mm_hr=rain)
        ms = int((time.perf_counter() - t0) * 1000)
        summary = (
            f"Assigned {out['vehicles_dispatched']} vehicles across {len(out['assigned_by_camp'])} camps; "
            f"{len(out['unassigned_slices'])} unassigned slices, {out['idle_remaining']} idle."
        )
        msgs = emit(
            state,
            from_agent="Vehicle Tracking",
            to_agent="Coordination",
            msg_type="PROPOSAL",
            summary=summary,
            payload={
                "vehicles_dispatched": out["vehicles_dispatched"],
                "unassigned_slices": out["unassigned_slices"],
                "idle_remaining": out["idle_remaining"],
            },
            duration_ms=ms,
        )
        return {"vehicle_plan": out, "messages": msgs, "sequence": state["sequence"]}

    def coordination_node(state: BlackboardState) -> BlackboardState:
        t0 = time.perf_counter()
        rain = state["weather_findings"]["rainfall_mm_hr"]
        iteration = state.get("iteration", 1)
        max_iter = state.get("max_iterations", 2)
        res = validate_and_commit_plan(
            db,
            run_id=run_id,
            allocation_plan=state["allocation_plan"],
            vehicle_plan=state["vehicle_plan"],
            route_assessment=state["route_assessment"],
            iteration=iteration,
            max_iterations=max_iter,
            rainfall_mm_hr=rain,
            sim_time_min=sim_time_min,
        )
        ms = int((time.perf_counter() - t0) * 1000)

        if not res["committed"] and res["conflicts"]:
            excl = dict(state.get("excluded_warehouses", {}))
            for c in res["conflicts"]:
                cid = c["camp_id"]
                wid = c["warehouse_id"]
                excl.setdefault(cid, [])
                if wid not in excl[cid]:
                    excl[cid].append(wid)
            summary = (
                f"Conflict detected ({len(res['conflicts'])} unassigned slices); "
                f"constraining warehouses and requesting Allocation replan (iteration {iteration + 1})."
            )
            msgs = emit(
                state,
                from_agent="Coordination",
                to_agent="Resource Allocation",
                msg_type="CONSTRAINT",
                summary=summary,
                payload={"conflicts": res["conflicts"], "excluded_warehouses": excl},
                duration_ms=ms,
            )
            return {
                "coordination_result": res,
                "conflicts": res["conflicts"],
                "excluded_warehouses": excl,
                "iteration": iteration + 1,
                "messages": msgs,
                "sequence": state["sequence"],
            }

        summary = (
            f"Plan validated & committed: {res['orders_created']} orders, "
            f"{res['deliveries_created']} deliveries, {res['replenishments_created']} supplier replenishments."
        )
        msgs = emit(
            state,
            from_agent="Coordination",
            to_agent="Operator",
            msg_type="DECISION",
            summary=summary,
            payload=res,
            duration_ms=ms,
        )
        return {
            "coordination_result": res,
            "conflicts": [],
            "messages": msgs,
            "sequence": state["sequence"],
        }

    def route_after_coordination(state: BlackboardState) -> str:
        res = state.get("coordination_result", {})
        if not res.get("committed", True) and state.get("iteration", 1) <= state.get("max_iterations", 2):
            return "allocation"
        return END

    graph = StateGraph(BlackboardState)
    graph.add_node("weather", weather_node)
    graph.add_node("route_assess", route_assess_node)
    graph.add_node("supply", supply_node)
    graph.add_node("allocation", allocation_node)
    graph.add_node("vehicle", vehicle_node)
    graph.add_node("coordination", coordination_node)

    graph.set_entry_point("weather")
    graph.add_edge("weather", "route_assess")
    graph.add_edge("route_assess", "supply")
    graph.add_edge("supply", "allocation")
    graph.add_edge("allocation", "vehicle")
    graph.add_edge("vehicle", "coordination")
    graph.add_conditional_edges("coordination", route_after_coordination, {"allocation": "allocation", END: END})

    compiled = graph.compile()
    initial_state: BlackboardState = {
        "run_id": run_id,
        "trigger": trigger,
        "sim_time_min": sim_time_min,
        "iteration": 1,
        "max_iterations": 2,
        "sequence": 0,
        "excluded_warehouses": {},
        "messages": [],
    }

    try:
        final_state = compiled.invoke(initial_state)
        agent_run.status = "COMPLETED"
        agent_run.iteration_count = final_state.get("iteration", 1)
        agent_run.finished_sim_min = sim_time_min
        coord = final_state.get("coordination_result", {})
        agent_run.summary = (
            f"Orders: {coord.get('orders_created', 0)}, Deliveries: {coord.get('deliveries_created', 0)}, "
            f"Replenishments: {coord.get('replenishments_created', 0)}"
        )
        db.commit()
        return {
            "run_id": run_id,
            "status": "COMPLETED",
            "iteration_count": agent_run.iteration_count,
            "coordination_result": coord,
            "messages": final_state.get("messages", []),
        }
    except Exception as exc:
        db.rollback()
        # Persist error run
        err_run = AgentRun(
            id=run_id,
            trigger=trigger,
            status="FAILED",
            iteration_count=1,
            started_sim_min=sim_time_min,
            finished_sim_min=sim_time_min,
            summary=str(exc),
        )
        db.add(err_run)
        _persist_message(
            db,
            run_id=run_id,
            sequence=1,
            from_agent="Coordination",
            to_agent="Operator",
            msg_type="ERROR",
            summary=f"Planning run failed safely; previous plan preserved. Error: {exc}",
            payload={"error": str(exc)},
            data_source="SIMULATED",
            narrative_source="Rule-based",
            duration_ms=0,
            sim_time_min=sim_time_min,
        )
        db.commit()
        return {"run_id": run_id, "status": "FAILED", "error": str(exc), "messages": []}
