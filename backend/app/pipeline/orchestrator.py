"""16-stage deterministic PipelineOrchestrator with WebSocket progress and SQLite persistence."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pyproj import Transformer
from shapely.geometry import mapping
from shapely.ops import transform as shapely_transform
from sqlalchemy.orm import Session

from app import __version__
from app.config import DATA_DIR, ScoringConfig, get_scoring_config
from app.database import SessionLocal
from app.models import (
    BlindSpotZone,
    CandidateFault,
    Dataset,
    InfrastructureSite,
    PipelineRun,
    Recommendation,
)
from app.pipeline.s01_integration import run_stage_01_integration
from app.pipeline.s02_terrain import run_stage_02_terrain
from app.pipeline.s03_optical import run_stage_03_optical
from app.pipeline.s04_sar import run_stage_04_sar
from app.pipeline.s05_extraction import run_stage_05_extraction
from app.pipeline.s06_fusion import run_stage_06_fusion
from app.pipeline.s07_filtering import run_stage_07_filtering
from app.pipeline.s08_seismicity import run_stage_08_seismicity
from app.pipeline.s09_deformation import run_stage_09_deformation
from app.pipeline.s10_scoring import run_stage_10_scoring
from app.pipeline.s11_uncertainty import run_stage_11_uncertainty
from app.pipeline.s12_blind_spots import run_stage_12_blind_spots
from app.pipeline.s13_activity import run_stage_13_activity
from app.pipeline.s14_validation import run_stage_14_validation
from app.pipeline.s15_site_screening import run_stage_15_site_screening
from app.pipeline.s16_next_best_look import run_stage_16_next_best_look
from app.services.ledger import append_ledger_entry
from app.ws_manager import ws_manager


STAGES: list[tuple[int, str, str]] = [
    (1, "integration", "Integrating & reprojecting multi-sensor data"),
    (2, "terrain", "Computing 8-azimuth hillshade & drainage offsets"),
    (3, "optical", "Computing optical PCA, NDVI & Gabor edges"),
    (4, "sar", "Applying SAR Lee speckle filter & structural edges"),
    (5, "extraction", "Extracting multi-scale lineaments in 3 streams"),
    (6, "fusion", "Fusing & scoring multi-stream agreement"),
    (7, "filtering", "Flagging anthropogenic corridors (never deleted)"),
    (8, "seismicity", "Aligning catalog earthquakes & focal trends"),
    (9, "deformation", "Evaluating InSAR deformation gradient proxy"),
    (10, "scoring", "Running YAML Rule & Random Forest ML scoring"),
    (11, "uncertainty", "Running Monte-Carlo bootstrap & disagreement"),
    (12, "blind_spots", "Mapping satellite detectability blind spots"),
    (13, "activity", "Assigning indicative tectonic activity classes"),
    (14, "validation", "Validating against reference faults & field lines"),
    (15, "site_screening", "Screening critical-infrastructure distance bands"),
    (16, "next_best_look", "Ranking Next Best Look ISR field targets"),
]


class PipelineOrchestrator:
    """Executes all 16 deterministic stages and updates DB + WebSocket progress."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def _emit_progress(self, run: PipelineRun, stage_idx: int, stage_key: str, label: str, detail: str = "") -> None:
        run.current_stage = stage_idx
        run.stage_label = label
        self.db.commit()
        ws_manager.broadcast_threadsafe(
            {
                "type": "pipeline_progress",
                "run_id": run.id,
                "status": run.status,
                "stage_index": stage_idx,
                "total_stages": 16,
                "stage_key": stage_key,
                "stage_label": label,
                "pct": round((stage_idx / 16.0) * 100.0, 1),
                "detail": detail,
            }
        )

    def execute_run(self, run_id: str) -> PipelineRun:
        run = self.db.get(PipelineRun, run_id)
        if run is None:
            raise ValueError(f"Run {run_id} not found")
        dataset = self.db.get(Dataset, run.dataset_id)
        if dataset is None:
            raise ValueError(f"Dataset {run.dataset_id} not found")

        base_cfg = get_scoring_config()
        merged_params = dict(base_cfg.model_dump())
        if run.parameters_json:
            for k, v in run.parameters_json.items():
                if isinstance(v, dict) and isinstance(merged_params.get(k), dict):
                    merged_params[k] = {**merged_params[k], **v}
                else:
                    merged_params[k] = v
        cfg = ScoringConfig(**merged_params)
        run.parameters_json = cfg.model_dump()
        run.status = "running"
        run.code_version = __version__
        self.db.commit()

        data_dir = Path(dataset.data_dir)
        run_dir = DATA_DIR / "runs" / run.id
        overlay_dir = run_dir / "overlays"
        overlay_dir.mkdir(parents=True, exist_ok=True)

        try:
            # Stage 1
            self._emit_progress(run, *STAGES[0], detail="Reprojecting DEM, Optical, SAR & vectors")
            ws = run_stage_01_integration(data_dir, target_crs=dataset.target_crs, pixel_size_m=dataset.pixel_size_m)
            run.input_hashes_json = ws.input_hashes
            run.raster_bounds_json = ws.bounds_lonlat

            # Stage 2
            self._emit_progress(run, *STAGES[1], detail="8-azimuth hillshade & stream deflection proxy")
            terrain = run_stage_02_terrain(ws, overlay_dir)

            # Stage 3
            self._emit_progress(run, *STAGES[2], detail="Sign-canonical SVD PCA & cloud masking")
            optical = run_stage_03_optical(ws, overlay_dir)

            # Stage 4
            self._emit_progress(run, *STAGES[3], detail="Lee speckle filter & VV/VH texture edges")
            sar = run_stage_04_sar(ws, overlay_dir)

            # Stage 5
            self._emit_progress(run, *STAGES[4], detail="3 resolutions x 3 independent streams")
            stream_segs = run_stage_05_extraction(
                ws,
                terrain.terrain_edge_strength,
                optical.optical_edge_strength,
                sar.sar_edge_strength,
                seed=run.seed,
                thresholds=cfg.thresholds,
            )

            # Stage 6
            self._emit_progress(run, *STAGES[5], detail="Cross-stream corridor clustering")
            candidates = run_stage_06_fusion(ws, stream_segs, terrain, optical, sar, cfg.thresholds)

            # Stage 7
            self._emit_progress(run, *STAGES[6], detail="Checking roads, canals & field grids")
            candidates = run_stage_07_filtering(ws, candidates, cfg.thresholds)

            # Stage 8
            self._emit_progress(run, *STAGES[7], detail=f"Correlating {len(ws.earthquakes)} earthquakes")
            candidates = run_stage_08_seismicity(ws, candidates, cfg.thresholds)

            # Stage 9
            self._emit_progress(run, *STAGES[8], detail="Sampling LOS gradient & coherence proxy")
            candidates = run_stage_09_deformation(ws, candidates, overlay_dir)

            # Stage 10
            self._emit_progress(run, *STAGES[9], detail="YAML rules + Random Forest classifier")
            candidates, importances = run_stage_10_scoring(ws, candidates, cfg, seed=run.seed)
            run.ml_importances_json = importances

            # Stage 11
            self._emit_progress(run, *STAGES[10], detail="100x Monte-Carlo bootstrap & explainability")
            candidates = run_stage_11_uncertainty(candidates, cfg, seed=run.seed)

            # Stage 12
            self._emit_progress(run, *STAGES[11], detail="Vectorizing vegetation/cloud/low-relief zones")
            blind_spots = run_stage_12_blind_spots(ws, terrain, optical, cfg)

            # Stage 13
            self._emit_progress(run, *STAGES[12], detail="Assigning indicative activity tags")
            candidates = run_stage_13_activity(candidates)

            # Stage 14
            self._emit_progress(run, *STAGES[13], detail="Computing Precision, Recall, F1 & curve")
            val_metrics = run_stage_14_validation(
                ws, candidates, default_tolerance_m=cfg.thresholds.get("validation_tolerance_m", 1500.0)
            )
            run.validation_json = val_metrics

            # Load registered sites
            site_rows = (
                self.db.query(InfrastructureSite)
                .filter(InfrastructureSite.dataset_id == dataset.id)
                .all()
            )
            sites_dicts = [
                {"id": s.id, "name": s.name, "category": s.category, "lat": s.lat, "lon": s.lon}
                for s in site_rows
            ]

            # Stage 15
            self._emit_progress(run, *STAGES[14], detail=f"Screening {len(sites_dicts)} infrastructure sites")
            site_screenings = run_stage_15_site_screening(ws, candidates, blind_spots, sites_dicts)

            # Stage 16
            self._emit_progress(run, *STAGES[15], detail="Ranking Expected Information Gain targets")
            recommendations = run_stage_16_next_best_look(ws, candidates, blind_spots, sites_dicts)

            # Persist Candidates, Blind Spots, Recommendations, and Hash-Chained Ledger entries
            to_ll = Transformer.from_crs(ws.crs, "EPSG:4326", always_xy=True)
            cand_id_by_code: dict[str, str] = {}

            # Sort deterministically by confidence descending, then code
            candidates.sort(key=lambda c: (-c.confidence, c.code))
            for c in candidates:
                geom_ll = mapping(shapely_transform(to_ll.transform, c.geometry_utm))
                cid = f"{run.id}-{c.code}"
                cand_id_by_code[c.code] = cid
                row = CandidateFault(
                    id=cid,
                    run_id=run.id,
                    code=c.code,
                    name=c.name,
                    geometry_json=geom_ll,
                    original_geometry_json=geom_ll,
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
                    earthquake_ids_json=c.earthquake_ids,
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
                    feature_contributions_json=c.feature_contributions,
                    activity_class=c.activity_class,
                    review_status="candidate",
                    explanation_en=c.explanation_en,
                    explanation_gu=c.explanation_gu,
                    matched_ref_name=c.matched_ref_name,
                )
                self.db.add(row)
                append_ledger_entry(
                    self.db,
                    run_id=run.id,
                    candidate_id=cid,
                    actor_name="LineamentIQ Pipeline",
                    actor_role="system",
                    action="detect_candidate",
                    before_state=None,
                    after_state={
                        "code": c.code,
                        "review_status": "candidate",
                        "confidence": c.confidence,
                        "geometry": geom_ll,
                    },
                    notes=f"Deterministic extraction seed={run.seed} v{__version__}",
                )

            for bs in blind_spots:
                self.db.add(
                    BlindSpotZone(
                        id=f"{run.id}-{bs.id}",
                        run_id=run.id,
                        reason_code=bs.reason_code,
                        reason_label=bs.reason_label,
                        severity=bs.severity,
                        area_km2=bs.area_km2,
                        geometry_json=bs.geometry_ll,
                        recommendation_hint=bs.recommendation_hint,
                    )
                )

            for rec in recommendations:
                self.db.add(
                    Recommendation(
                        id=f"{run.id}-REC-{rec.rank:02d}",
                        run_id=run.id,
                        rank=rec.rank,
                        title=rec.title,
                        candidate_id=cand_id_by_code.get(rec.candidate_code or ""),
                        blind_spot_id=f"{run.id}-{rec.blind_spot_id}" if rec.blind_spot_id else None,
                        site_name=rec.site_name,
                        lat=rec.lat,
                        lon=rec.lon,
                        eig_score=rec.eig_score,
                        suggested_method=rec.suggested_method,
                        effort_tier=rec.effort_tier,
                        rationale=rec.rationale,
                    )
                )

            total_bs_area = round(sum(b.area_km2 for b in blind_spots), 2)
            flagged_count = sum(1 for c in candidates if c.anthropogenic_flag)
            run.summary_json = {
                "candidate_count": len(candidates),
                "tectonic_candidate_count": len(candidates) - flagged_count,
                "anthropogenic_flagged_count": flagged_count,
                "blind_spot_count": len(blind_spots),
                "blind_spot_area_km2": total_bs_area,
                "recommendation_count": len(recommendations),
                "site_screenings": site_screenings,
                "validation_f1": val_metrics.get("f1", 0.0),
                "source_mode": dataset.source_mode,
            }
            run.status = "completed"
            run.current_stage = 16
            run.stage_label = "Completed all 16 deterministic stages"
            run.completed_at = datetime.now(timezone.utc)
            self.db.commit()

            ws_manager.broadcast_threadsafe(
                {
                    "type": "pipeline_complete",
                    "run_id": run.id,
                    "status": "completed",
                    "stage_index": 16,
                    "total_stages": 16,
                    "pct": 100.0,
                    "summary": run.summary_json,
                }
            )
            return run

        except Exception as exc:
            run.status = "failed"
            run.error_message = str(exc)
            self.db.commit()
            ws_manager.broadcast_threadsafe(
                {
                    "type": "pipeline_error",
                    "run_id": run.id,
                    "status": "failed",
                    "error": str(exc),
                }
            )
            raise


def run_pipeline_sync(run_id: str) -> None:
    """Background worker entrypoint using an isolated DB session."""
    db = SessionLocal()
    try:
        PipelineOrchestrator(db).execute_run(run_id)
    finally:
        db.close()


def create_run_record(
    db: Session,
    dataset_id: str,
    seed: int = 42,
    parameters: dict[str, Any] | None = None,
) -> PipelineRun:
    """Create a queued PipelineRun ORM record."""
    run = PipelineRun(
        id=f"run-{uuid.uuid4().hex[:10]}",
        dataset_id=dataset_id,
        status="queued",
        current_stage=0,
        stage_label="Queued",
        seed=seed,
        code_version=__version__,
        parameters_json=parameters or {},
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run
