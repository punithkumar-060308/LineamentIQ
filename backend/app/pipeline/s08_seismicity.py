"""Stage 8: Seismicity alignment scoring by corridor proximity, magnitude, and strike alignment."""

from __future__ import annotations

import numpy as np

from app.pipeline.s01_integration import IntegratedWorkspace
from app.pipeline.s05_extraction import angle_diff_deg
from app.pipeline.s06_fusion import FusedCandidate


def run_stage_08_seismicity(
    ws: IntegratedWorkspace,
    candidates: list[FusedCandidate],
    thresholds: dict[str, float],
) -> list[FusedCandidate]:
    """Associate catalog earthquakes with candidate faults and score spatial/azimuthal alignment."""
    corridor_m = thresholds.get("seismicity_corridor_m", 6500.0)

    for cand in candidates:
        matched_ids: list[str] = []
        weighted_sum = 0.0

        for eq in ws.earthquakes:
            pt = eq["geometry_utm"]
            dist_m = float(cand.geometry_utm.distance(pt))
            if dist_m > corridor_m:
                continue
            props = eq["properties"]
            mag = float(props.get("magnitude", 3.0))
            eq_strike = props.get("strike_proxy_deg")
            strike_factor = 1.0
            if eq_strike is not None:
                d_ang = angle_diff_deg(cand.strike_deg, float(eq_strike))
                strike_factor = float(np.clip(1.1 - d_ang / 45.0, 0.35, 1.15))

            dist_decay = float(np.exp(-((dist_m / (corridor_m * 0.55)) ** 2)))
            mag_weight = float(np.clip((mag - 1.5) / 4.0, 0.25, 1.6))
            weighted_sum += dist_decay * mag_weight * strike_factor
            matched_ids.append(str(props.get("id", f"EQ-{len(matched_ids)}")))

        cand.aligned_eq_count = len(matched_ids)
        cand.earthquake_ids = matched_ids
        cand.seismicity_score = round(float(1.0 - np.exp(-weighted_sum / 5.5)), 3)

    return candidates
