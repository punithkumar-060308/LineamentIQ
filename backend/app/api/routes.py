"""Complete REST + WebSocket API routes for LineamentIQ."""

from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from pyproj import Transformer
from shapely.geometry import shape
from shapely.ops import transform as shapely_transform
from sqlalchemy.orm import Session

from app import __version__
from app.config import DATA_DIR, DEFAULT_KACHCHH_BBOX, DEFAULT_PIXEL_SIZE_M, DEFAULT_TARGET_CRS, PROJECT_ROOT, get_scoring_config
from app.database import get_db
from app.models import (
    BlindSpotZone,
    CandidateFault,
    Dataset,
    InfrastructureSite,
    PipelineRun,
    ProvenanceLedgerEntry,
    Recommendation,
)
from app.pipeline.orchestrator import PipelineOrchestrator, create_run_record, run_pipeline_sync
from app.pipeline.s01_integration import IntegratedWorkspace, run_stage_01_integration
from app.pipeline.s14_validation import evaluate_validation_at_tolerance
from app.pipeline.s15_site_screening import screen_single_site
from app.schemas import (
    AssistantQueryRequest,
    AssistantQueryResponse,
    BlindSpotOut,
    CandidateOut,
    DatasetOut,
    FetchRealRequest,
    HealthResponse,
    LedgerEntryOut,
    LedgerVerifyOut,
    MergeCandidatesRequest,
    RecommendationOut,
    ReviewActionRequest,
    RunCreateRequest,
    RunSummaryOut,
    SensitivityRequest,
    SensitivityResult,
    SiteOut,
    SiteScreenRequest,
    SiteScreenResult,
)
from app.services.assistant import run_assistant_query
from app.services.exporter import (
    export_csv,
    export_geojson,
    export_run_pdf,
    export_shapefile_zip,
    export_site_shield_pdf,
)
from app.services.ledger import verify_ledger_integrity
from app.services.review import apply_review_action, merge_candidates
from app.services.run_compare import compare_runs
from app.services.sensitivity import evaluate_sensitivity
from app.services.terrain_tiles import render_terrain_rgb_tile
from app.services.uploads import handle_file_upload
from app.synthetic.kachchh_generator import generate_synthetic_kachchh_dataset
from app.ws_manager import ws_manager

router = APIRouter()

DISCLAIMER_TEXT = (
    "Indicative candidate outputs only; require expert verification and field investigation. "
    "Activity classes are not a formal seismic hazard determination (IS 1893 / AERB context only)."
)


def _cand_to_out(c: CandidateFault) -> CandidateOut:
    return CandidateOut(
        id=c.id,
        run_id=c.run_id,
        code=c.code,
        name=c.name,
        geometry=c.geometry_json,
        original_geometry=c.original_geometry_json,
        length_km=c.length_km,
        strike_deg=c.strike_deg,
        stream_count=c.stream_count,
        streams_present=c.streams_present,
        scale_persistence=c.scale_persistence,
        optical_score=c.optical_score,
        terrain_score=c.terrain_score,
        sar_score=c.sar_score,
        scarp_sharpness=c.scarp_sharpness,
        drainage_offset_score=c.drainage_offset_score,
        offset_streams_count=c.offset_streams_count,
        seismicity_score=c.seismicity_score,
        aligned_eq_count=c.aligned_eq_count,
        earthquake_ids=c.earthquake_ids_json,
        deformation_score=c.deformation_score,
        coherence_mean=c.coherence_mean,
        anthropogenic_flag=c.anthropogenic_flag,
        anthropogenic_overlap=c.anthropogenic_overlap,
        anthropogenic_reasons=c.anthropogenic_reasons,
        rule_score=c.rule_score,
        ml_score=c.ml_score,
        confidence=c.confidence,
        ci_low=c.ci_low,
        ci_high=c.ci_high,
        ci_half_width=c.ci_half_width,
        method_disagreement=c.method_disagreement,
        survival_rate=c.survival_rate,
        feature_contributions=c.feature_contributions_json,
        activity_class=c.activity_class,
        review_status=c.review_status,
        proposed_status=c.proposed_status,
        reviewer_notes=c.reviewer_notes,
        explanation_en=c.explanation_en,
        explanation_gu=c.explanation_gu,
        matched_ref_name=c.matched_ref_name,
        is_archived=c.is_archived,
    )


def _run_to_out(r: PipelineRun) -> RunSummaryOut:
    return RunSummaryOut(
        id=r.id,
        dataset_id=r.dataset_id,
        status=r.status,
        current_stage=r.current_stage,
        stage_label=r.stage_label,
        seed=r.seed,
        code_version=r.code_version,
        parameters=r.parameters_json,
        input_hashes=r.input_hashes_json,
        validation=r.validation_json,
        ml_importances=r.ml_importances_json,
        raster_bounds=r.raster_bounds_json,
        summary=r.summary_json,
        error_message=r.error_message,
        started_at=r.started_at,
        completed_at=r.completed_at,
    )


def _ds_to_out(d: Dataset) -> DatasetOut:
    return DatasetOut(
        id=d.id,
        name=d.name,
        region=d.region,
        source_mode=d.source_mode,
        fallback_reason=d.fallback_reason,
        bbox=d.bbox_json,
        target_crs=d.target_crs,
        pixel_size_m=d.pixel_size_m,
        file_hashes=d.file_hashes_json,
        metadata=d.metadata_json,
        created_at=d.created_at,
    )


def ensure_default_dataset(db: Session) -> Dataset:
    """Create the default synthetic Kachchh dataset on first boot if empty."""
    existing = db.query(Dataset).order_by(Dataset.created_at.desc()).first()
    if existing is not None:
        return existing
    ds_id = "ds-kachchh-synthetic"
    ds_dir = DATA_DIR / "datasets" / ds_id
    meta = generate_synthetic_kachchh_dataset(ds_dir, bbox=DEFAULT_KACHCHH_BBOX, seed=42)
    ds = Dataset(
        id=ds_id,
        name="Kachchh Rift Basin — Synthetic Ground-Truth AOI",
        region="Kachchh, Gujarat",
        source_mode="synthetic",
        fallback_reason=None,
        bbox_json=meta["bbox"],
        target_crs=DEFAULT_TARGET_CRS,
        pixel_size_m=DEFAULT_PIXEL_SIZE_M,
        data_dir=str(ds_dir),
        file_hashes_json=meta["file_hashes"],
        metadata_json={"reference_fault_count": meta["reference_fault_count"], "earthquake_count": meta["earthquake_count"]},
    )
    db.add(ds)
    for s in meta["sites"]:
        db.add(
            InfrastructureSite(
                id=s["id"],
                dataset_id=ds_id,
                name=s["name"],
                category=s["category"],
                lat=float(s["lat"]),
                lon=float(s["lon"]),
                importance_tier=s["importance_tier"],
            )
        )
    db.commit()
    db.refresh(ds)
    return ds


# ---------------- WebSocket ---------------- #
@router.websocket("/ws/progress")
async def ws_progress(websocket: WebSocket) -> None:
    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)


# ---------------- Health & Config ---------------- #
@router.get("/api/health", response_model=HealthResponse, tags=["System"])
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    ds = ensure_default_dataset(db)
    return HealthResponse(
        status="ok",
        version=__version__,
        active_dataset_id=ds.id,
        active_source_mode=ds.source_mode,
        disclaimer=DISCLAIMER_TEXT,
    )


@router.get("/api/config/weights", tags=["System"])
def get_default_weights() -> dict[str, Any]:
    return get_scoring_config().model_dump()


# ---------------- Datasets & Uploads ---------------- #
@router.get("/api/datasets", response_model=list[DatasetOut], tags=["Datasets"])
def list_datasets(db: Session = Depends(get_db)) -> list[DatasetOut]:
    ensure_default_dataset(db)
    rows = db.query(Dataset).order_by(Dataset.created_at.desc()).all()
    return [_ds_to_out(d) for d in rows]


@router.post("/api/datasets/generate-synthetic", response_model=DatasetOut, tags=["Datasets"])
def create_synthetic_dataset(seed: int = 42, db: Session = Depends(get_db)) -> DatasetOut:
    ds_id = f"ds-syn-{uuid.uuid4().hex[:8]}"
    ds_dir = DATA_DIR / "datasets" / ds_id
    meta = generate_synthetic_kachchh_dataset(ds_dir, bbox=DEFAULT_KACHCHH_BBOX, seed=seed)
    ds = Dataset(
        id=ds_id,
        name=f"Kachchh Synthetic AOI (seed {seed})",
        region="Kachchh, Gujarat",
        source_mode="synthetic",
        fallback_reason=None,
        bbox_json=meta["bbox"],
        target_crs=DEFAULT_TARGET_CRS,
        pixel_size_m=DEFAULT_PIXEL_SIZE_M,
        data_dir=str(ds_dir),
        file_hashes_json=meta["file_hashes"],
        metadata_json={"seed": seed},
    )
    db.add(ds)
    for s in meta["sites"]:
        db.add(
            InfrastructureSite(
                id=f"{ds_id}-{s['id']}",
                dataset_id=ds_id,
                name=s["name"],
                category=s["category"],
                lat=float(s["lat"]),
                lon=float(s["lon"]),
                importance_tier=s["importance_tier"],
            )
        )
    db.commit()
    db.refresh(ds)
    return _ds_to_out(ds)


@router.post("/api/datasets/fetch-real", response_model=DatasetOut, tags=["Datasets"])
def fetch_real_dataset(req: FetchRealRequest, db: Session = Depends(get_db)) -> DatasetOut:
    scripts_dir = PROJECT_ROOT / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    from fetch_data import fetch_real_or_fallback  # type: ignore[import-not-found]

    ds_id = f"ds-real-{uuid.uuid4().hex[:8]}"
    ds_dir = DATA_DIR / "datasets" / ds_id
    meta = fetch_real_or_fallback(ds_dir, bbox=req.bbox, seed=req.seed)
    ds = Dataset(
        id=ds_id,
        name=req.name,
        region="Kachchh, Gujarat",
        source_mode=meta["source_mode"],
        fallback_reason=meta["fallback_reason"],
        bbox_json=meta["bbox"],
        target_crs=DEFAULT_TARGET_CRS,
        pixel_size_m=DEFAULT_PIXEL_SIZE_M,
        data_dir=str(ds_dir),
        file_hashes_json=meta["file_hashes"],
        metadata_json={
            "real_sources": meta.get("real_sources", []),
            "fallback_sources": meta.get("fallback_sources", []),
        },
    )
    db.add(ds)
    for s in meta["sites"]:
        db.add(
            InfrastructureSite(
                id=f"{ds_id}-{s['id']}",
                dataset_id=ds_id,
                name=s["name"],
                category=s["category"],
                lat=float(s["lat"]),
                lon=float(s["lon"]),
                importance_tier=s["importance_tier"],
            )
        )
    db.commit()
    db.refresh(ds)
    return _ds_to_out(ds)


@router.post("/api/datasets/upload", tags=["Datasets"])
async def upload_dataset_file(
    file: UploadFile = File(...),
    dataset_name: str = Form("Uploaded Geospatial Study"),
    layer_role: str = Form("auto"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    content = await file.read()
    try:
        return handle_file_upload(
            db,
            filename=file.filename or "upload.geojson",
            content=content,
            dataset_name=dataset_name,
            layer_role=layer_role,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/api/datasets/{dataset_id}/vectors/{layer_name}", tags=["Datasets"])
def get_dataset_vector_layer(dataset_id: str, layer_name: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    allowed = {
        "reference_faults": "reference_faults.geojson",
        "anthropogenic": "anthropogenic.geojson",
        "earthquakes": "earthquakes.geojson",
        "geophysical_lines": "geophysical_lines.geojson",
        "field_points": "field_points.geojson",
    }
    if layer_name not in allowed:
        raise HTTPException(status_code=404, detail="Unknown vector layer")
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found")
    path = Path(ds.data_dir) / allowed[layer_name]
    if not path.exists():
        return {"type": "FeatureCollection", "features": []}
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------- Pipeline Runs ---------------- #
@router.get("/api/runs", response_model=list[RunSummaryOut], tags=["Runs"])
def list_runs(db: Session = Depends(get_db)) -> list[RunSummaryOut]:
    rows = db.query(PipelineRun).order_by(PipelineRun.started_at.desc()).all()
    return [_run_to_out(r) for r in rows]


@router.post("/api/runs", response_model=RunSummaryOut, tags=["Runs"])
def start_pipeline_run(
    req: RunCreateRequest,
    background_tasks: BackgroundTasks,
    sync: bool = Query(default=False, description="Run synchronously when true"),
    db: Session = Depends(get_db),
) -> RunSummaryOut:
    ds = db.get(Dataset, req.dataset_id) if req.dataset_id else ensure_default_dataset(db)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found")

    run = create_run_record(db, dataset_id=ds.id, seed=req.seed, parameters=req.parameters)
    if sync:
        run = PipelineOrchestrator(db).execute_run(run.id)
    else:
        background_tasks.add_task(run_pipeline_sync, run.id)
    return _run_to_out(run)


@router.get("/api/runs/compare", tags=["Runs"])
def api_compare_runs(run_a: str, run_b: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        res = compare_runs(db, run_a, run_b)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "run_a_id": res["run_a_id"],
        "run_b_id": res["run_b_id"],
        "matched": res["matched"],
        "added_in_b": [_cand_to_out(c).model_dump() for c in res["added_in_b"]],
        "removed_from_a": [_cand_to_out(c).model_dump() for c in res["removed_from_a"]],
        "summary": res["summary"],
    }


@router.get("/api/runs/{run_id}", response_model=RunSummaryOut, tags=["Runs"])
def get_run(run_id: str, db: Session = Depends(get_db)) -> RunSummaryOut:
    run = db.get(PipelineRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return _run_to_out(run)


# ---------------- Candidates & Blind Spots & Recommendations ---------------- #
@router.get("/api/runs/{run_id}/candidates", response_model=list[CandidateOut], tags=["Candidates"])
def list_candidates(
    run_id: str,
    include_archived: bool = False,
    db: Session = Depends(get_db),
) -> list[CandidateOut]:
    q = db.query(CandidateFault).filter(CandidateFault.run_id == run_id)
    if not include_archived:
        q = q.filter(CandidateFault.is_archived.is_(False))
    rows = q.order_by(CandidateFault.confidence.desc()).all()
    return [_cand_to_out(c) for c in rows]


@router.get("/api/candidates/{candidate_id}", response_model=CandidateOut, tags=["Candidates"])
def get_candidate(candidate_id: str, db: Session = Depends(get_db)) -> CandidateOut:
    c = db.get(CandidateFault, candidate_id)
    if not c:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return _cand_to_out(c)


@router.get("/api/runs/{run_id}/blind-spots", response_model=list[BlindSpotOut], tags=["Blind Spots"])
def list_blind_spots(run_id: str, db: Session = Depends(get_db)) -> list[BlindSpotOut]:
    rows = db.query(BlindSpotZone).filter(BlindSpotZone.run_id == run_id).order_by(BlindSpotZone.area_km2.desc()).all()
    return [
        BlindSpotOut(
            id=b.id,
            run_id=b.run_id,
            reason_code=b.reason_code,
            reason_label=b.reason_label,
            severity=b.severity,
            area_km2=b.area_km2,
            geometry=b.geometry_json,
            recommendation_hint=b.recommendation_hint,
        )
        for b in rows
    ]


@router.get("/api/runs/{run_id}/recommendations", response_model=list[RecommendationOut], tags=["Next Best Look"])
def list_recommendations(run_id: str, db: Session = Depends(get_db)) -> list[RecommendationOut]:
    rows = db.query(Recommendation).filter(Recommendation.run_id == run_id).order_by(Recommendation.rank.asc()).all()
    return [
        RecommendationOut(
            id=r.id,
            run_id=r.run_id,
            rank=r.rank,
            title=r.title,
            candidate_id=r.candidate_id,
            blind_spot_id=r.blind_spot_id,
            site_name=r.site_name,
            lat=r.lat,
            lon=r.lon,
            eig_score=r.eig_score,
            suggested_method=r.suggested_method,
            effort_tier=r.effort_tier,
            rationale=r.rationale,
        )
        for r in rows
    ]


# ---------------- Review Actions ---------------- #
@router.post("/api/candidates/{candidate_id}/review", tags=["Review"])
def review_candidate(candidate_id: str, req: ReviewActionRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        res = apply_review_action(db, candidate_id, req)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"candidate": _cand_to_out(res["candidate"]).model_dump(), "ledger_entry_id": res["ledger_entry_id"]}


@router.post("/api/candidates/merge", tags=["Review"])
def api_merge_candidates(req: MergeCandidatesRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        res = merge_candidates(db, req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "merged_candidate": _cand_to_out(res["merged_candidate"]).model_dump(),
        "archived_candidate_id": res["archived_candidate_id"],
    }


# ---------------- Provenance Ledger ---------------- #
@router.get("/api/ledger", response_model=list[LedgerEntryOut], tags=["Provenance Ledger"])
def list_ledger(run_id: str | None = None, db: Session = Depends(get_db)) -> list[LedgerEntryOut]:
    q = db.query(ProvenanceLedgerEntry)
    if run_id:
        q = q.filter(ProvenanceLedgerEntry.run_id == run_id)
    rows = q.order_by(ProvenanceLedgerEntry.seq_index.desc()).limit(250).all()
    return [
        LedgerEntryOut(
            seq_index=r.seq_index,
            entry_id=r.entry_id,
            run_id=r.run_id,
            candidate_id=r.candidate_id,
            actor_name=r.actor_name,
            actor_role=r.actor_role,
            action=r.action,
            before_state=r.before_state_json,
            after_state=r.after_state_json,
            notes=r.notes,
            timestamp_iso=r.timestamp_iso,
            prev_hash=r.prev_hash,
            entry_hash=r.entry_hash,
        )
        for r in rows
    ]


@router.get("/api/ledger/candidate/{candidate_id}", response_model=list[LedgerEntryOut], tags=["Provenance Ledger"])
def list_candidate_ledger(candidate_id: str, db: Session = Depends(get_db)) -> list[LedgerEntryOut]:
    rows = (
        db.query(ProvenanceLedgerEntry)
        .filter(ProvenanceLedgerEntry.candidate_id == candidate_id)
        .order_by(ProvenanceLedgerEntry.seq_index.desc())
        .all()
    )
    return [
        LedgerEntryOut(
            seq_index=r.seq_index,
            entry_id=r.entry_id,
            run_id=r.run_id,
            candidate_id=r.candidate_id,
            actor_name=r.actor_name,
            actor_role=r.actor_role,
            action=r.action,
            before_state=r.before_state_json,
            after_state=r.after_state_json,
            notes=r.notes,
            timestamp_iso=r.timestamp_iso,
            prev_hash=r.prev_hash,
            entry_hash=r.entry_hash,
        )
        for r in rows
    ]


@router.get("/api/ledger/verify", response_model=LedgerVerifyOut, tags=["Provenance Ledger"])
def verify_ledger(db: Session = Depends(get_db)) -> LedgerVerifyOut:
    return LedgerVerifyOut(**verify_ledger_integrity(db))


# ---------------- Validation, Sensitivity, Site Shield ---------------- #
@router.get("/api/runs/{run_id}/validation", tags=["Validation"])
def get_validation_at_tolerance(
    run_id: str,
    tolerance_m: float = Query(default=1500.0, ge=100.0, le=10000.0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run = db.get(PipelineRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    dataset = db.get(Dataset, run.dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    cands = (
        db.query(CandidateFault)
        .filter(CandidateFault.run_id == run_id, CandidateFault.is_archived.is_(False))
        .all()
    )
    ws: IntegratedWorkspace = run_stage_01_integration(
        Path(dataset.data_dir), target_crs=dataset.target_crs, pixel_size_m=dataset.pixel_size_m
    )
    to_utm = Transformer.from_crs("EPSG:4326", dataset.target_crs, always_xy=True)
    cand_dicts = [
        {
            "code": c.code,
            "strike_deg": c.strike_deg,
            "anthropogenic_flag": c.anthropogenic_flag,
            "geometry_utm": shapely_transform(to_utm.transform, shape(c.geometry_json)),
        }
        for c in cands
    ]
    res = evaluate_validation_at_tolerance(ws, cand_dicts, tolerance_m=tolerance_m)
    res["curve"] = (run.validation_json or {}).get("curve", [])
    return res


@router.post("/api/runs/{run_id}/sensitivity", response_model=SensitivityResult, tags=["Sensitivity"])
def run_sensitivity(run_id: str, req: SensitivityRequest, db: Session = Depends(get_db)) -> SensitivityResult:
    return evaluate_sensitivity(db, run_id, req)


@router.get("/api/sites", response_model=list[SiteOut], tags=["Site Shield"])
def list_sites(dataset_id: str | None = None, db: Session = Depends(get_db)) -> list[SiteOut]:
    ds = db.get(Dataset, dataset_id) if dataset_id else ensure_default_dataset(db)
    if not ds:
        return []
    rows = db.query(InfrastructureSite).filter(InfrastructureSite.dataset_id == ds.id).all()
    return [
        SiteOut(
            id=s.id,
            dataset_id=s.dataset_id,
            name=s.name,
            category=s.category,
            lat=s.lat,
            lon=s.lon,
            importance_tier=s.importance_tier,
        )
        for s in rows
    ]


@router.post("/api/sites/screen", response_model=SiteScreenResult, tags=["Site Shield"])
def screen_site_pin(req: SiteScreenRequest, db: Session = Depends(get_db)) -> SiteScreenResult:
    run = db.get(PipelineRun, req.run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    dataset = db.get(Dataset, run.dataset_id)
    target_crs = dataset.target_crs if dataset else DEFAULT_TARGET_CRS
    to_utm = Transformer.from_crs("EPSG:4326", target_crs, always_xy=True)

    cands = (
        db.query(CandidateFault)
        .filter(CandidateFault.run_id == req.run_id, CandidateFault.is_archived.is_(False))
        .all()
    )
    bs_zones = db.query(BlindSpotZone).filter(BlindSpotZone.run_id == req.run_id).all()

    cand_dicts = [
        {
            "id": c.id,
            "code": c.code,
            "name": c.name,
            "geometry_utm": shapely_transform(to_utm.transform, shape(c.geometry_json)),
            "confidence": c.confidence,
            "activity_class": c.activity_class,
            "review_status": c.review_status,
            "anthropogenic_flag": c.anthropogenic_flag,
            "explanation_en": c.explanation_en,
            "is_archived": c.is_archived,
        }
        for c in cands
    ]
    bs_dicts = [
        {
            "geometry_utm": shapely_transform(to_utm.transform, shape(b.geometry_json)),
            "reason_label": b.reason_label,
        }
        for b in bs_zones
    ]
    res = screen_single_site(
        site_name=req.name,
        category=req.category,
        lat=req.lat,
        lon=req.lon,
        target_crs=target_crs,
        candidates=cand_dicts,
        blind_spots=bs_dicts,
    )
    return SiteScreenResult(**res)


@router.post("/api/sites/report-pdf", tags=["Site Shield"])
def download_site_shield_pdf(req: SiteScreenRequest, db: Session = Depends(get_db)) -> Response:
    screen_res = screen_site_pin(req, db).model_dump()
    pdf_bytes = export_site_shield_pdf(db, req.run_id, screen_res)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="site_shield_{req.run_id}.pdf"'},
    )


# ---------------- Ask LineamentIQ Assistant ---------------- #
@router.post("/api/assistant/query", response_model=AssistantQueryResponse, tags=["Assistant"])
def assistant_query(req: AssistantQueryRequest, db: Session = Depends(get_db)) -> AssistantQueryResponse:
    try:
        return run_assistant_query(db, req.run_id, req.query)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# ---------------- Exports ---------------- #
@router.get("/api/exports/{run_id}/{fmt}", tags=["Exports"])
def export_run(run_id: str, fmt: str, db: Session = Depends(get_db)) -> Response:
    fmt_l = fmt.lower()
    try:
        if fmt_l == "geojson":
            data = export_geojson(db, run_id)
            return Response(
                content=data,
                media_type="application/geo+json",
                headers={"Content-Disposition": f'attachment; filename="lineamentiq_{run_id}.geojson"'},
            )
        if fmt_l == "csv":
            data = export_csv(db, run_id)
            return Response(
                content=data,
                media_type="text/csv",
                headers={"Content-Disposition": f'attachment; filename="lineamentiq_{run_id}.csv"'},
            )
        if fmt_l in ("shapefile", "shp", "zip"):
            data = export_shapefile_zip(db, run_id)
            return Response(
                content=data,
                media_type="application/zip",
                headers={"Content-Disposition": f'attachment; filename="lineamentiq_{run_id}_shp.zip"'},
            )
        if fmt_l == "pdf":
            data = export_run_pdf(db, run_id)
            return Response(
                content=data,
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="lineamentiq_{run_id}_report.pdf"'},
            )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")


# ---------------- Raster Overlays & Offline 3D Terrain-RGB Tiles ---------------- #
@router.get("/api/rasters/{run_id}/bounds", tags=["Rasters"])
def get_raster_bounds(run_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    run = db.get(PipelineRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return {"bounds": run.raster_bounds_json}


@router.get("/api/rasters/{run_id}/overlay/{layer_name}.png", tags=["Rasters"])
def get_raster_overlay(run_id: str, layer_name: str) -> Response:
    allowed = {"hillshade", "slope_tpi", "optical_rgb", "optical_pca", "sar_vv", "deformation"}
    if layer_name not in allowed:
        raise HTTPException(status_code=404, detail="Unknown overlay")
    path = DATA_DIR / "runs" / run_id / "overlays" / f"{layer_name}.png"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Overlay not rendered yet")
    return Response(content=path.read_bytes(), media_type="image/png")


@router.get("/api/rasters/{run_id}/terrain-rgb/{z}/{x}/{y}.png", tags=["Rasters"])
def get_terrain_rgb_tile(run_id: str, z: int, x: int, y: int, db: Session = Depends(get_db)) -> Response:
    run = db.get(PipelineRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    dataset = db.get(Dataset, run.dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    dem_path = Path(dataset.data_dir) / "dem.tif"
    png_bytes = render_terrain_rgb_tile(dem_path, z=z, x=x, y=y)
    return Response(content=png_bytes, media_type="image/png")
