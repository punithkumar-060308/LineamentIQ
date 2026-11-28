"""Stage 7: Non-geological (anthropogenic) filtering — FLAG roads/canals/field grids, NEVER delete."""

from __future__ import annotations

from app.pipeline.s01_integration import IntegratedWorkspace
from app.pipeline.s05_extraction import angle_diff_deg, line_strike_deg
from app.pipeline.s06_fusion import FusedCandidate


def run_stage_07_filtering(
    ws: IntegratedWorkspace,
    candidates: list[FusedCandidate],
    thresholds: dict[str, float],
) -> list[FusedCandidate]:
    """Flag candidates that align closely with roads, canals, field boundaries, or embankments."""
    buf_m = thresholds.get("anthropogenic_buffer_m", 950.0)
    ang_tol = thresholds.get("anthropogenic_angle_tol_deg", 14.0)

    for cand in candidates:
        max_overlap = 0.0
        reasons: list[str] = []

        for feat in ws.anthropogenic:
            geom_a = feat["geometry_utm"]
            props = feat["properties"]
            a_strike = line_strike_deg(geom_a)
            if angle_diff_deg(cand.strike_deg, a_strike) > ang_tol:
                continue
            inter_len = cand.geometry_utm.intersection(geom_a.buffer(buf_m)).length
            overlap_frac = float(inter_len / max(1.0, cand.geometry_utm.length))
            if overlap_frac >= 0.35:
                max_overlap = max(max_overlap, overlap_frac)
                rc = str(props.get("reason_code", "ANTHROPOGENIC_OVERLAP"))
                if rc not in reasons:
                    reasons.append(rc)

        cand.anthropogenic_overlap = round(min(1.0, max_overlap), 3)
        cand.anthropogenic_flag = max_overlap >= 0.38
        cand.anthropogenic_reasons = reasons
        if cand.anthropogenic_flag:
            cand.name = f"{cand.name} [Flagged Non-Geological]"

    return candidates
