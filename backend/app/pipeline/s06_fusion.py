"""Stage 6: Multi-stream segment fusion across Optical, Terrain, and SAR streams."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from shapely.geometry import LineString

from app.pipeline.s01_integration import IntegratedWorkspace
from app.pipeline.s02_terrain import TerrainDerivatives
from app.pipeline.s03_optical import OpticalDerivatives
from app.pipeline.s04_sar import SarDerivatives
from app.pipeline.s05_extraction import StreamSegment, angle_diff_deg, line_strike_deg


@dataclass
class FusedCandidate:
    code: str
    name: str
    geometry_utm: LineString
    length_km: float
    strike_deg: float
    stream_count: int
    streams_present: list[str]
    scale_persistence: float
    optical_score: float
    terrain_score: float
    sar_score: float
    scarp_sharpness: float
    drainage_offset_score: float
    offset_streams_count: int
    seismicity_score: float = 0.0
    aligned_eq_count: int = 0
    earthquake_ids: list[str] = field(default_factory=list)
    deformation_score: float = 0.0
    coherence_mean: float = 0.7
    anthropogenic_flag: bool = False
    anthropogenic_overlap: float = 0.0
    anthropogenic_reasons: list[str] = field(default_factory=list)
    rule_score: float = 0.0
    ml_score: float = 0.0
    confidence: float = 0.0
    ci_low: float = 0.0
    ci_high: float = 0.0
    ci_half_width: float = 0.0
    method_disagreement: float = 0.0
    survival_rate: float = 1.0
    feature_contributions: dict[str, float] = field(default_factory=dict)
    activity_class: str = "unknown"
    explanation_en: str = ""
    explanation_gu: str = ""
    matched_ref_name: str | None = None


def _sample_raster_along_line(arr: np.ndarray, line_utm: LineString, ws: IntegratedWorkspace, radius_px: int = 2) -> np.ndarray:
    minx = ws.transform.c
    maxy = ws.transform.f
    px = ws.pixel_size_m
    n_samples = max(12, int(line_utm.length / max(px, 1.0)))
    vals: list[float] = []
    h, w = arr.shape
    for i in range(n_samples):
        pt = line_utm.interpolate(i / max(1, n_samples - 1), normalized=True)
        col = int(round((pt.x - minx) / px - 0.5))
        row = int(round((maxy - pt.y) / px - 0.5))
        r0, r1 = max(0, row - radius_px), min(h, row + radius_px + 1)
        c0, c1 = max(0, col - radius_px), min(w, col + radius_px + 1)
        if r1 > r0 and c1 > c0:
            vals.append(float(np.max(arr[r0:r1, c0:c1])))
    return np.array(vals, dtype=np.float32) if vals else np.array([0.0], dtype=np.float32)


def _merge_cluster_geometry(lines: list[LineString]) -> LineString:
    """Compute a unified medial LineString from clustered multi-stream segments."""
    longest = max(lines, key=lambda g: g.length)
    p0 = np.array(longest.coords[0])
    p1 = np.array(longest.coords[-1])
    axis = p1 - p0
    alen = float(np.linalg.norm(axis))
    if alen < 1.0:
        return longest
    u = axis / alen

    sampled_pts: list[np.ndarray] = []
    for g in lines:
        for t in np.linspace(0.0, 1.0, 9):
            pt = g.interpolate(float(t), normalized=True)
            sampled_pts.append(np.array([pt.x, pt.y]))
    projs = np.array([float(np.dot(p - p0, u)) for p in sampled_pts])
    pmin, pmax = float(projs.min()), float(projs.max())
    bins = np.linspace(pmin, pmax, 6)
    ctrl: list[tuple[float, float]] = []
    for k in range(len(bins) - 1):
        lo = bins[k] - 1e-6
        hi = bins[k + 1] + 1e-6
        in_bin = [sampled_pts[idx] for idx, pr in enumerate(projs) if lo <= pr <= hi]
        if in_bin:
            med = np.median(np.vstack(in_bin), axis=0)
            ctrl.append((float(med[0]), float(med[1])))
    if len(ctrl) < 2:
        return longest
    return LineString(ctrl)


def _strike_compass(strike: float) -> str:
    if strike < 22.5 or strike >= 157.5:
        return "N–S"
    if strike < 67.5:
        return "NE–SW"
    if strike < 112.5:
        return "E–W"
    return "NW–SE"


def run_stage_06_fusion(
    ws: IntegratedWorkspace,
    stream_segments: dict[str, list[StreamSegment]],
    terrain: TerrainDerivatives,
    optical: OpticalDerivatives,
    sar: SarDerivatives,
    thresholds: dict[str, float],
) -> list[FusedCandidate]:
    """Cluster segments across Terrain, Optical, and SAR streams and score cross-stream agreement."""
    all_segs: list[StreamSegment] = (
        stream_segments.get("terrain", [])
        + stream_segments.get("optical", [])
        + stream_segments.get("sar", [])
    )
    all_segs.sort(key=lambda s: s.geometry_utm.length, reverse=True)

    corridor_m = thresholds.get("fusion_corridor_m", 1850.0)
    angle_tol = thresholds.get("fusion_angle_tol_deg", 16.0)
    min_len_m = thresholds.get("min_candidate_length_m", 8500.0)

    clusters: list[list[StreamSegment]] = []
    for seg in all_segs:
        placed = False
        for cluster in clusters:
            anchor = cluster[0]
            if angle_diff_deg(seg.strike_deg, anchor.strike_deg) > angle_tol:
                continue
            buf = anchor.geometry_utm.buffer(corridor_m)
            overlap_len = seg.geometry_utm.intersection(buf).length
            if overlap_len / max(1.0, seg.geometry_utm.length) >= 0.30 or seg.geometry_utm.distance(anchor.geometry_utm) <= corridor_m * 0.7:
                cluster.append(seg)
                placed = True
                break
        if not placed:
            clusters.append([seg])

    candidates: list[FusedCandidate] = []
    idx_counter = 1
    for cluster in clusters:
        geom = _merge_cluster_geometry([s.geometry_utm for s in cluster])
        if geom.length < min_len_m:
            continue
        streams = sorted(list({s.stream for s in cluster}))
        strike = round(line_strike_deg(geom), 1)
        scale_pers = round(float(np.mean([s.scale_persistence for s in cluster])), 3)

        # Direct raster evidence along fused trace ensures even concealed or partially cloud-occluded streams are faithfully measured
        t_vals = _sample_raster_along_line(terrain.terrain_edge_strength, geom, ws, radius_px=2)
        o_vals = _sample_raster_along_line(optical.optical_edge_strength, geom, ws, radius_px=2)
        s_vals = _sample_raster_along_line(sar.sar_edge_strength, geom, ws, radius_px=2)
        d_vals = _sample_raster_along_line(terrain.drainage_offset_proxy, geom, ws, radius_px=3)
        slope_vals = _sample_raster_along_line(terrain.slope_deg, geom, ws, radius_px=2)

        t_score = float(np.clip(np.percentile(t_vals, 75), 0.0, 1.0))
        o_score = float(np.clip(np.percentile(o_vals, 75), 0.0, 1.0))
        s_score = float(np.clip(np.percentile(s_vals, 75), 0.0, 1.0))
        if len(streams) == 1 and max(t_score, o_score, s_score) < 0.46:
            continue

        # Count streams present either by vector cluster OR clear raster corroboration (>=0.42)
        corroborated = set(streams)
        if t_score >= 0.44:
            corroborated.add("terrain")
        if o_score >= 0.42:
            corroborated.add("optical")
        if s_score >= 0.42:
            corroborated.add("sar")
        streams_final = sorted(corroborated)

        scarp_sharp = float(np.clip(np.percentile(slope_vals, 80) / 14.0, 0.0, 1.0))
        drain_score = float(np.clip(np.percentile(d_vals, 85) * 1.35, 0.0, 1.0))
        # Estimate count of discrete stream offset peaks along trace
        peaks = int(np.sum((d_vals[:-1] < 0.35) & (d_vals[1:] >= 0.35)))
        if drain_score > 0.45 and peaks == 0:
            peaks = 1
        offset_count = min(5, peaks)

        compass = _strike_compass(strike)
        candidates.append(
            FusedCandidate(
                code=f"CAND-{idx_counter:03d}",
                name=f"Candidate {compass} Lineament #{idx_counter:02d}",
                geometry_utm=geom,
                length_km=round(geom.length / 1000.0, 2),
                strike_deg=strike,
                stream_count=len(streams_final),
                streams_present=streams_final,
                scale_persistence=scale_pers,
                optical_score=round(o_score, 3),
                terrain_score=round(t_score, 3),
                sar_score=round(s_score, 3),
                scarp_sharpness=round(scarp_sharp, 3),
                drainage_offset_score=round(drain_score, 3),
                offset_streams_count=offset_count,
            )
        )
        idx_counter += 1

    return candidates
