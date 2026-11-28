"""FastAPI application entrypoint for LineamentIQ."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.api.routes import ensure_default_dataset, router
from app.config import PROJECT_ROOT
from app.database import SessionLocal, init_db
from app.models import PipelineRun
from app.pipeline.orchestrator import PipelineOrchestrator, create_run_record
from app.ws_manager import ws_manager


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ws_manager.set_loop(asyncio.get_running_loop())
    init_db()
    db = SessionLocal()
    try:
        ds = ensure_default_dataset(db)
        # Ensure at least one completed baseline run exists so UI boots ready immediately
        existing_run = db.query(PipelineRun).filter(PipelineRun.status == "completed").first()
        if existing_run is None:
            run = create_run_record(db, dataset_id=ds.id, seed=42)
            PipelineOrchestrator(db).execute_run(run.id)
    finally:
        db.close()
    yield


app = FastAPI(
    title="LineamentIQ API",
    version=__version__,
    description=(
        "Expert-in-the-loop satellite lineament & active fault mapping system for critical-infrastructure "
        "site evaluation (Gujarat SpaceTech Hackathon GSH-ISR-01)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)

# Serve built React frontend automatically in single-process deployments if present
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
if FRONTEND_DIST.exists() and (FRONTEND_DIST / "index.html").exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
