"""Stage 14: Validation against reference faults, geophysical transects, and field points."""

from __future__ import annotations

from typing import Any

import numpy as np
from shapely.geometry import LineString

from app.pipeline.s01_integration import IntegratedWorkspace
from app.pipeline.s05_extraction import angle_diff_deg, line_strike_deg
from app.pipeline.s06_fusion import FusedCandidate


def evaluate_validation_at_tolerance(
    ws: IntegratedWorkspace,
    candidates: list[FusedCandidate] | list[dict[str, Any]],
    tolerance_m: float = 1500.0,
) -> dict[str, Any]:
    """Compute length-weighted precision, recall, F1, mean distance, and angular offset."""
    refs = ws.reference_faults
    if not refs:
        return {
            "tolerance_m": tolerance_m,
            "precision": 0.0,
            "recall": 0.0,
            "f1": 0.0,
            "mean_distance_m": None,
            "mean_angle_deg": None,
            "ref_count": 0,
            "detected_non_anthro_count": 0,
            "geophysical_corroborations": 0,
            "field_point_hits": 0,
            "matched_refs": [],
        }

    # Filter out flagged non-geological or very weak noise candidates during tectonic validation
    active_cands: list[tuple[LineString, float, str]] = []
    for c in candidates:
        if isinstance(c, FusedCandidate):
            if c.anthropogenic_flag or c.confidence < 0.35:
                continue
            active_cands.append((c.geometry_utm, c.strike_deg, c.code))
        else:
            if c.get("anthropogenic_flag") or float(c.get("confidence", 1.0)) < 0.35:
                continue
            geom_utm = c["geometry_utm"]
            active_cands.append((geom_utm, float(c["strike_deg"]), str(c["code"])))

    if not active_cands:
        return {
            "tolerance_m": tolerance_m,
            "precision": 0.0,
            "recall": 0.0,
            "f1": 0.0,
            "mean_distance_m": None,
            "mean_angle_deg": None,
            "ref_count": len(refs),
            "detected_non_anthro_count": 0,
            "geophysical_corroborations": 0,
            "field_point_hits": 0,
            "matched_refs": [],
        }

    # Sample points every 500m along candidates -> Precision
    cand_total = 0
    cand_tp = 0
    dists: list[float] = []
    angs: list[float] = []

    for c_geom, c_strike, _ in active_cands:
        n_pts = max(8, int(c_geom.length / 500.0))
        for k in range(n_pts):
            pt = c_geom.interpolate(k / max(1, n_pts - 1), normalized=True)
            cand_total += 1
            best_d = min(float(pt.distance(r["geometry_utm"])) for r in refs)
            if best_d <= tolerance_m:
                cand_tp += 1
                dists.append(best_d)
                # Find closest ref strike
                best_r = min(refs, key=lambda r: float(pt.distance(r["geometry_utm"])))
                r_strike = line_strike_deg(best_r["geometry_utm"])
                angs.append(angle_diff_deg(c_strike, r_strike))

    # Sample points every 500m along reference faults -> Recall
    ref_total = 0
    ref_tp = 0
    matched_refs: list[dict[str, Any]] = []
    for r in refs:
        r_geom: LineString = r["geometry_utm"]
        n_pts = max(8, int(r_geom.length / 500.0))
        hit = 0
        for k in range(n_pts):
            pt = r_geom.interpolate(k / max(1, n_pts - 1), normalized=True)
            ref_total += 1
            best_d = min(float(pt.distance(cg)) for cg, _, _ in active_cands)
            if best_d <= tolerance_m:
                ref_tp += 1
                hit += 1
        matched_refs.append(
            {
                "code": r["properties"].get("code", ""),
                "name": r["properties"].get("name", ""),
                "recall_fraction": round(hit / max(1, n_pts), 3),
                "concealed": bool(r["properties"].get("concealed", False)),
            }
        )

    precision = cand_tp / max(1, cand_total)
    recall = ref_tp / max(1, ref_total)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    # Geophysical line intersections & field point hits within tolerance
    geoph_hits = sum(
        1
        for g in ws.geophysical_lines
        if any(cg.distance(g["geometry_utm"]) <= tolerance_m for cg, _, _ in active_cands)
    )
    field_hits = sum(
        1
        for fp in ws.field_points
        if any(cg.distance(fp["geometry_utm"]) <= tolerance_m for cg, _, _ in active_cands)
    )

    return {
        "tolerance_m": tolerance_m,
        "precision": round(float(precision), 3),
        "recall": round(float(recall), 3),
        "f1": round(float(f1), 3),
        "mean_distance_m": round(float(np.mean(dists)), 1) if dists else None,
        "mean_angle_deg": round(float(np.mean(angs)), 2) if angs else None,
        "ref_count": len(refs),
        "detected_non_anthro_count": len(active_cands),
        "geophysical_corroborations": geoph_hits,
        "geophysical_total": len(ws.geophysical_lines),
        "field_point_hits": field_hits,
        "field_point_total": len(ws.field_points),
        "matched_refs": matched_refs,
    }


def run_stage_14_validation(
    ws: IntegratedWorkspace,
    candidates: list[FusedCandidate],
    default_tolerance_m: float = 1500.0,
) -> dict[str, Any]:
    """Match candidates to reference faults and compute multi-tolerance validation curve."""
    # Tag each candidate with nearest reference fault name if within 2000m
    for cand in candidates:
        if ws.reference_faults and not cand.anthropogenic_flag:
            best_r = min(ws.reference_faults, key=lambda r: cand.geometry_utm.distance(r["geometry_utm"]))
            if cand.geometry_utm.distance(best_r["geometry_utm"]) <= 2200.0:
                cand.matched_ref_name = str(best_r["properties"].get("name", ""))

    primary = evaluate_validation_at_tolerance(ws, candidates, tolerance_m=default_tolerance_m)
    curve = []
    for tol in [250, 500, 750, 1000, 1500, 2000, 3000, 5000]:
        pt = evaluate_validation_at_tolerance(ws, candidates, tolerance_m=float(tol))
        curve.append(
            {
                "tolerance_m": tol,
                "precision": pt["precision"],
                "recall": pt["recall"],
                "f1": pt["f1"],
            }
        )
    primary["curve"] = curve
    return primary
