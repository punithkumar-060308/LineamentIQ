"""Stage 13: Indicative activity classification (likely_active / possibly_active / unknown — never a hazard determination)."""

from __future__ import annotations

from app.pipeline.s06_fusion import FusedCandidate


def run_stage_13_activity(candidates: list[FusedCandidate]) -> list[FusedCandidate]:
    """Assign indicative tectonic activity class from scarp, offset streams, seismicity, and deformation."""
    for cand in candidates:
        if cand.anthropogenic_flag:
            cand.activity_class = "unknown"
            continue

        activity_index = (
            0.30 * cand.scarp_sharpness
            + 0.25 * cand.drainage_offset_score
            + 0.25 * cand.seismicity_score
            + 0.20 * cand.deformation_score
        )
        if activity_index >= 0.50 and (cand.aligned_eq_count >= 5 or cand.offset_streams_count >= 2):
            cand.activity_class = "likely_active"
        elif activity_index >= 0.28 or cand.aligned_eq_count >= 3 or cand.deformation_score >= 0.35:
            cand.activity_class = "possibly_active"
        else:
            cand.activity_class = "unknown"

    return candidates
