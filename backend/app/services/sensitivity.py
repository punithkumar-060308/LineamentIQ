"""Sensitivity Lab live rescoring service."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import CandidateFault
from app.pipeline.s06_fusion import FusedCandidate
from app.pipeline.s10_scoring import compute_rule_score
from app.schemas import SensitivityItemOut, SensitivityRequest, SensitivityResult


def evaluate_sensitivity(db: Session, run_id: str, req: SensitivityRequest) -> SensitivityResult:
    """Re-score every candidate under live user weight sliders without mutating persisted run."""
    cands = (
        db.query(CandidateFault)
        .filter(CandidateFault.run_id == run_id, CandidateFault.is_archived.is_(False))
        .order_by(CandidateFault.confidence.desc())
        .all()
    )
    items: list[SensitivityItemOut] = []
    surviving = 0

    for c in cands:
        proxy = FusedCandidate(
            code=c.code,
            name=c.name,
            geometry_utm=None,  # type: ignore[arg-type]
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
            deformation_score=c.deformation_score,
            anthropogenic_overlap=c.anthropogenic_overlap,
        )
        new_rule = compute_rule_score(proxy, req.weights, req.anthropogenic_penalty)
        new_conf = round(0.55 * new_rule + 0.45 * c.ml_score, 3)
        survives = new_conf >= req.confidence_threshold and not c.anthropogenic_flag
        if survives:
            surviving += 1
        delta = round(new_conf - c.confidence, 3)
        robust = survives and abs(delta) <= 0.12 and c.survival_rate >= 0.85
        items.append(
            SensitivityItemOut(
                candidate_id=c.id,
                code=c.code,
                base_score=c.confidence,
                new_score=new_conf,
                delta=delta,
                survives=survives,
                robust=robust,
            )
        )

    return SensitivityResult(
        run_id=run_id,
        surviving_count=surviving,
        total_count=len(items),
        items=items,
    )
