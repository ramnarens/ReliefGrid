# ReliefGrid — Architectural & Engineering Decisions

## 1. Empty Workspace Initialization
- **Context**: Workspace `e:\NIAT\AI PROJECTS\ReliefGrid` was empty on inspection.
- **Decision**: Initialized a clean git repository and scaffolded `/backend`, `/frontend`, and `/docs` per Section 14.

## 2. Database & Persistence
- **Decision**: SQLite (`sqlite:///./reliefgrid.db`) as default via SQLAlchemy 2.0 ORM, with `DATABASE_URL` supporting PostgreSQL/Supabase using the same models.
- **Rationale**: Zero-setup hackathon demo while remaining production-portable.

## 3. Gemini Model Selection
- **Decision**: Default `GEMINI_MODEL=gemini-2.5-flash` via the official `google-genai` Python SDK.
- **Rationale**: Verified in Google AI docs as the current fast, reliable model supporting structured Pydantic output. All Gemini calls are optional, have a strict timeout, and fall back to deterministic rule-based templates.

## 4. Simulation & Determinism
- **Decision**: Server-side simulation clock (default 1 real second = 2 simulated minutes) with seeded RNG (`SIM_SEED=42`). All quantities, scores, allocations, routes, and ETAs are computed in deterministic Python services.
- **Rationale**: Ensures reproducibility (same seed + same operator actions = identical outcome) and guarantees the LLM never invents or alters numbers.

## 5. Live Weather Integration
- **Decision**: Optional Open-Meteo integration (`WEATHER_MODE=live`) cached in memory with automatic fallback to simulated weather. Live weather never silently mutates simulated road statuses.
