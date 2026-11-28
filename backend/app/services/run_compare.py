"""Run Compare service: spatially diff two runs to highlight added, removed, and shifted candidates."""

from __future__ import annotations

from typing import Any

from pyproj import Transformer
from shapely.geometry import shape
from shapely.ops import transform as shapely_transform
from sqlalchemy.orm import Session

from app.models import CandidateFault, PipelineRun


def compare_runs(db: Session, run_a_id: str, run_b_id: str) -> dict[str, Any]:
    run_a = db.get(PipelineRun, run_a_id)
    run_b = db.get(PipelineRun, run_b_id)
    if not run_a or not run_b:
        raise ValueError("Both run_a and run_b must exist")

    cands_a = (
        db.query(CandidateFault)
        .filter(CandidateFault.run_id == run_a_id, CandidateFault.is_archived.is_(False))
        .all()
    )
    cands_b = (
        db.query(CandidateFault)
        .filter(CandidateFault.run_id == run_b_id, CandidateFault.is_archived.is_(False))
        .all()
    )

    to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32642", always_xy=True)
    geoms_a = {c.id: shapely_transform(to_utm.transform, shape(c.geometry_json)) for c in cands_a}
    geoms_b = {c.id: shapely_transform(to_utm.transform, shape(c.geometry_json)) for c in cands_b}

    matched: list[dict[str, Any]] = []
    matched_b_ids: set[str] = set()
    removed: list[CandidateFault] = []

    for ca in cands_a:
        ga = geoms_a[ca.id]
        best_b: CandidateFault | None = None
        best_dist = 1e9
        for cb in cands_b:
            if cb.id in matched_b_ids:
                continue
            d = float(ga.distance(geoms_b[cb.id]))
            if d < 1800.0 and abs(ca.strike_deg - cb.strike_deg) <= 18.0 and d < best_dist:
                best_dist = d
                best_b = cb
        if best_b is not None:
            matched_b_ids.add(best_b.id)
            matched.append(
                {
                    "run_a_candidate_id": ca.id,
                    "run_b_candidate_id": best_b.id,
                    "code_a": ca.code,
                    "code_b": best_b.code,
                    "confidence_a": ca.confidence,
                    "confidence_b": best_b.confidence,
                    "confidence_delta": round(best_b.confidence - ca.confidence, 3),
                    "distance_shift_m": round(best_dist, 1),
                }
            )
        else:
            removed.append(ca)

    added = [cb for cb in cands_b if cb.id not in matched_b_ids]
    return {
        "run_a_id": run_a_id,
        "run_b_id": run_b_id,
        "matched": matched,
        "added_in_b": added,
        "removed_from_a": removed,
        "summary": {
            "matched_count": len(matched),
            "added_count": len(added),
            "removed_count": len(removed),
            "seed_a": run_a.seed,
            "seed_b": run_b.seed,
        },
    }
