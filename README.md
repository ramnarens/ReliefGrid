# ReliefGrid

**AI Emergency Response and Supply Chain Coordination Platform**

> **SIMULATION: not for real emergency use.** All flood zones, road closures, camps, stock, suppliers, and vehicles are fictional demo data centered on Guwahati, India.

## Overview

During floods and supply disruptions, ReliefGrid monitors weather and fleet status, computes 24-hour camp demand and multi-factor priority scores, allocates scarce supplies in two passes, routes trucks and rescue boats around submerged corridors, reroutes live when roads fail mid-delivery, and coordinates through a 6-agent LangGraph workflow.

## Architecture

- **Backend**: Python 3.11+, FastAPI, SQLAlchemy 2 (SQLite default, PostgreSQL via `DATABASE_URL`), LangGraph, NetworkX, Pydantic v2, Server-Sent Events (SSE).
- **Frontend**: Next.js (App Router), TypeScript strict mode, Tailwind CSS, Leaflet (`react-leaflet` + OpenStreetMap), Recharts, TanStack Query, `lucide-react`.
- **Optional AI & Weather**:
  - `GEMINI_API_KEY` (backend only, `GEMINI_MODEL=gemini-2.5-flash` via `google-genai`): optional plain-language summary narration with strict timeout and deterministic rule-based fallback.
  - `WEATHER_MODE=live`: optional Open-Meteo live weather reading (`LIVE_API`), cached and isolated from simulated road closures.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DECISIONS.md](docs/DECISIONS.md), and [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

## Quick Start

### Windows (PowerShell)

**1. Backend**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**2. Frontend** (in a second terminal)
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` (API docs at `http://127.0.0.1:8000/docs`).

### macOS / Linux

**1. Backend**
```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**2. Frontend**
```bash
cd frontend
npm install
npm run dev
```

## Environment Variables

Copy `.env.example` to `.env` if you want to customize settings (none are required for the demo):

- `DATABASE_URL` (default `sqlite:///./reliefgrid.db`)
- `GEMINI_API_KEY` (optional, backend only)
- `GEMINI_MODEL` (default `gemini-2.5-flash`)
- `WEATHER_MODE` (`simulated` | `live`, default `simulated`)
- `SIM_SEED` (default `42`)
- `CORS_ORIGINS` (default `http://localhost:3000`)
- `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`)

## Running Tests

**Backend (pytest)**
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

**Frontend (typecheck, Vitest, production build)**
```powershell
cd frontend
npm run typecheck
npm test
npm run build
```

## Assumptions & Limitations

- Planning rates (3 L water/person/day, 2 food packets/person/day, 1 medical kit/100 people, 1 medicine pack/20 people, 1 blanket/person, 2x severity rescue kits) are **demo assumptions**, not official Sphere/humanitarian standards.
- The road network is a **schematic simulated road network** (~40 nodes, ~69 edges) over real Guwahati geography.
- No verified external road feed is connected (`VERIFIED` source is reserved).
