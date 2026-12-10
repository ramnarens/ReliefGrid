from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router as api_router
from app.config import get_settings
from app.db.session import SessionLocal, init_db
from app.services.seed import seed_database
from app.services.simulation import sim_manager

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_database(db, force_reset=False)
    finally:
        db.close()
    sim_manager.start_background()
    try:
        yield
    finally:
        sim_manager.stop_background()


app = FastAPI(
    title="ReliefGrid API",
    description="AI Emergency Response and Supply Chain Coordination Platform",
    version="0.3.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail
    if isinstance(detail, dict) and "code" in detail and "message" in detail:
        body = detail
    else:
        body = {"code": f"HTTP_{exc.status_code}", "message": str(detail), "details": None}
    return JSONResponse(status_code=exc.status_code, content=body)


app.include_router(api_router)


@app.get("/api/health")
def health_check() -> dict[str, str | bool]:
    return {
        "status": "ok",
        "service": "reliefgrid-backend",
        "weather_mode": settings.weather_mode,
        "gemini_configured": bool(settings.gemini_api_key),
    }
