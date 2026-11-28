"""FastAPI application entrypoint for LineamentIQ."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app import __version__
from app.api.routes import ensure_default_dataset, export_run, router
from app.config import PROJECT_ROOT
from app.database import SessionLocal, get_db, init_db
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


@app.middleware("http")
async def disable_root_html_cache(request: Request, call_next):
    response = await call_next(request)
    content_type = response.headers.get("content-type", "")
    if request.url.path in ("/", "/index.html") or "text/html" in content_type:
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


app.include_router(router)


@app.get("/api/export/{fmt}", tags=["Exports"])
def export_run_query_alias(
    fmt: str,
    run_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    """Convenience query-parameter alias for /api/exports/{run_id}/{fmt}."""
    target_run_id = run_id
    if not target_run_id:
        latest = db.query(PipelineRun).filter(PipelineRun.status == "completed").order_by(PipelineRun.started_at.desc()).first()
        if not latest:
            raise HTTPException(status_code=404, detail="No completed run found")
        target_run_id = latest.id
    return export_run(target_run_id, fmt, db)


# Serve built React frontend automatically in single-process deployments if present
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"


@app.get("/", include_in_schema=False)
def serve_root_index() -> Response:
    index_path = FRONTEND_DIST / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend bundle not built yet")
    return Response(
        content=index_path.read_text(encoding="utf-8"),
        media_type="text/html; charset=utf-8",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


if FRONTEND_DIST.exists() and (FRONTEND_DIST / "index.html").exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
