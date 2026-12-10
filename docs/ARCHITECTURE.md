# ReliefGrid Architecture

## System Overview

ReliefGrid separates deterministic operations research (demand, priority scoring, two-pass allocation, NetworkX routing, atomic inventory ledger, and delivery state machine) from AI orchestration (LangGraph blackboard) and optional LLM narration (Gemini).

```mermaid
flowchart LR
    UI["Next.js EOC Frontend (React, Leaflet, Recharts)"] -->|REST Commands| API["FastAPI Backend (/api/*)"]
    API -->|SSE /api/events| UI
    API --> SIM["Simulation Engine (Clock, Timeline, Replanner)"]
    SIM --> LG["LangGraph Multi-Agent Workflow"]
    LG --> SVC["Deterministic Python Services"]
    SVC --> DB[("SQLite / PostgreSQL (SQLAlchemy 2)")]
    API -.->|Optional WEATHER_MODE=live| OM["Open-Meteo API"]
    SVC -.->|Optional GEMINI_API_KEY| GEM["Gemini 2.5 Flash (google-genai)"]
```

## LangGraph Multi-Agent Workflow

```mermaid
flowchart TD
    W["Weather Monitoring Agent"] --> R["Route Optimisation Agent (Assess Graph & Reroute)"]
    R --> S["Supply Chain Agent (Inventory & Shortages)"]
    S --> A["Resource Allocation Agent (2-Pass Priority)"]
    A --> V["Vehicle Tracking Agent (Capacity & Mode Match)"]
    V --> C["Coordination Agent (Validate & Commit)"]
    C -->|"Conflict & iteration <= 2"| A
    C -->|"Validated / Escalated"| END(["Persisted Plan + SSE Broadcast"])
```

## Key Engineering Guarantees
- **Single Source of Truth**: Backend owns all state; frontend renders `/api/state/snapshot` and sends commands.
- **Deterministic Numbers**: All quantities, scores, routes, and ETAs come from tested Python services; Gemini only formats verified JSON facts.
- **Atomic Inventory**: Reservations, departure deductions, and delivery credits use append-only `inventory_transactions` with `reserved <= on_hand` and `on_hand >= 0`.
