"""Stage 5: Multi-scale lineament extraction across 3 resolutions in 3 independent streams (Optical, Terrain, SAR)."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from scipy.ndimage import zoom
from shapely.geometry import LineString
from skimage.feature import canny
from skimage.morphology import skeletonize
from skimage.transform import probabilistic_hough_line

from app.pipeline.s01_integration import IntegratedWorkspace


@dataclass
class StreamSegment:
    stream: str  # "optical" | "terrain" | "sar"
    geometry_utm: LineString
    scale_hits: int
    scale_persistence: float
    mean_strength: float
    strike_deg: float


def line_strike_deg(line: LineString) -> float:
    """Compute orientation strike in [0, 180) degrees clockwise from North."""
    c = list(line.coords)
    dx = c[-1][0] - c[0][0]
    dy = c[-1][1] - c[0][1]
    return float(np.degrees(np.arctan2(dx, dy)) % 180.0)


def angle_diff_deg(a: float, b: float) -> float:
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


def _merge_collinear_segments(
    segments: list[tuple[LineString, float, int]],
    angle_tol_deg: float,
    corridor_tol_m: float,
    gap_tol_m: float,
    min_length_m: float,
) -> list[tuple[LineString, float, int]]:
    """Iteratively merge nearly collinear segments into coherent lineament traces."""
    items = [
        {"geom": geom, "strength": s, "scales": sc}
        for geom, s, sc in segments
        if geom.length >= 1200.0
    ]
    changed = True
    while changed and len(items) > 1:
        changed = False
        used = [False] * len(items)
        merged_list: list[dict] = []
        # Deterministic sort by length descending
        items.sort(key=lambda x: x["geom"].length, reverse=True)

        for i in range(len(items)):
            if used[i]:
                continue
            used[i] = True
            cur_pts = list(items[i]["geom"].coords)
            cur_s = items[i]["strength"]
            cur_w = items[i]["geom"].length
            cur_scales = items[i]["scales"]

            for j in range(i + 1, len(items)):
                if used[j]:
                    continue
                g_a = LineString([cur_pts[0], cur_pts[-1]])
                g_b = items[j]["geom"]
                if angle_diff_deg(line_strike_deg(g_a), line_strike_deg(g_b)) > angle_tol_deg:
                    continue
                if g_a.distance(g_b) > gap_tol_m:
                    continue

                # Check perpendicular corridor offset of b's endpoints relative to line a's axis
                p0 = np.array(cur_pts[0])
                p1 = np.array(cur_pts[-1])
                axis = p1 - p0
                alen = float(np.linalg.norm(axis))
                if alen < 1.0:
                    continue
                u = axis / alen
                n = np.array([-u[1], u[0]])
                b_pts = [np.array(g_b.coords[0]), np.array(g_b.coords[-1])]
                perp = max(abs(float(np.dot(bp - p0, n))) for bp in b_pts)
                if perp > corridor_tol_m:
                    continue

                # Merge by projecting all endpoints along dominant axis and taking outer ordered points
                all_pts = [np.array(pt) for pt in cur_pts] + b_pts
                projs = [float(np.dot(pt - p0, u)) for pt in all_pts]
                ordered = [pt for _, pt in sorted(zip(projs, all_pts), key=lambda z: z[0])]
                # Re-anchor endpoints with intermediate median point to keep polyline realistic
                if len(ordered) >= 3:
                    mid = ordered[len(ordered) // 2]
                    cur_pts = [tuple(ordered[0]), tuple(mid), tuple(ordered[-1])]
                else:
                    cur_pts = [tuple(ordered[0]), tuple(ordered[-1])]
                w_b = g_b.length
                cur_s = (cur_s * cur_w + items[j]["strength"] * w_b) / (cur_w + w_b)
                cur_w += w_b
                cur_scales = cur_scales | items[j]["scales"]
                used[j] = True
                changed = True

            merged_list.append({"geom": LineString(cur_pts), "strength": cur_s, "scales": cur_scales})
        items = merged_list

    out: list[tuple[LineString, float, int]] = []
    for it in items:
        g: LineString = it["geom"]
        if g.length >= min_length_m:
            out.append((g, float(it["strength"]), int(it["scales"]).bit_count()))
    return out


def _extract_stream_multiscale(
    edge_map: np.ndarray,
    ws: IntegratedWorkspace,
    stream_name: str,
    seed: int,
    thresholds: dict[str, float],
) -> list[StreamSegment]:
    """Run Canny + skeletonization + Probabilistic Hough & LSD at 3 resolutions, then merge."""
    scales = [1.0, 0.65, 0.45]
    raw_segments: list[tuple[LineString, float, int]] = []

    minx = ws.transform.c
    maxy = ws.transform.f
    px = ws.pixel_size_m

    for scale_idx, sc in enumerate(scales):
        if sc < 0.99:
            scaled = zoom(edge_map, zoom=sc, order=1)
        else:
            scaled = edge_map.copy()

        sh, sw = scaled.shape
        # Zero outer border margin so dataset boundary is never misclassified as a fault
        margin = max(4, int(round(6 * sc)))
        scaled[:margin, :] = 0.0
        scaled[-margin:, :] = 0.0
        scaled[:, :margin] = 0.0
        scaled[:, -margin:] = 0.0

        thresh_val = max(0.46, float(np.percentile(scaled[scaled > 0.02], 92) if np.any(scaled > 0.02) else 0.55))
        ridge_bin = scaled >= thresh_val
        combined_bin = skeletonize(ridge_bin)

        min_line_px = max(8, int(round(16 * sc)))
        max_gap_px = max(4, int(round(10 * sc)))
        hough_lines = probabilistic_hough_line(
            combined_bin,
            threshold=max(6, int(round(10 * sc))),
            line_length=min_line_px,
            line_gap=max_gap_px,
            rng=seed + scale_idx * 17,
        )

        # Also extract OpenCV HoughLinesP on the thinned medial ridge skeleton for crisp continuity
        u8 = (combined_bin.astype(np.uint8) * 255)
        cv_lines = cv2.HoughLinesP(
            u8,
            rho=1,
            theta=np.pi / 180.0,
            threshold=max(10, int(round(14 * sc))),
            minLineLength=min_line_px,
            maxLineGap=max_gap_px,
        )

        pixel_lines: list[tuple[tuple[float, float], tuple[float, float]]] = []
        for p0, p1 in hough_lines:
            pixel_lines.append(((float(p0[0]), float(p0[1])), (float(p1[0]), float(p1[1]))))
        if cv_lines is not None and len(cv_lines) > 0:
            for row in np.asarray(cv_lines).reshape(-1, 4):
                pixel_lines.append(((float(row[0]), float(row[1])), (float(row[2]), float(row[3]))))

        for (c0, r0), (c1, r1) in pixel_lines:
            # Sample mean strength along pixel segment
            ts = np.linspace(0.0, 1.0, 12)
            cs = np.clip((c0 + ts * (c1 - c0)).astype(int), 0, sw - 1)
            rs = np.clip((r0 + ts * (r1 - r0)).astype(int), 0, sh - 1)
            seg_strength = float(np.mean(scaled[rs, cs]))
            if seg_strength < 0.40:
                continue

            x0 = minx + (c0 / sc + 0.5) * px
            y0 = maxy - (r0 / sc + 0.5) * px
            x1 = minx + (c1 / sc + 0.5) * px
            y1 = maxy - (r1 / sc + 0.5) * px
            geom = LineString([(x0, y0), (x1, y1)])
            raw_segments.append((geom, seg_strength, 1 << scale_idx))

    merged = _merge_collinear_segments(
        raw_segments,
        angle_tol_deg=thresholds.get("collinear_angle_tol_deg", 13.5),
        corridor_tol_m=thresholds.get("collinear_corridor_m", 1200.0),
        gap_tol_m=thresholds.get("collinear_gap_m", 4200.0),
        min_length_m=thresholds.get("min_candidate_length_m", 8500.0),
    )

    out: list[StreamSegment] = []
    for geom, strength, hit_count in merged:
        out.append(
            StreamSegment(
                stream=stream_name,
                geometry_utm=geom,
                scale_hits=hit_count,
                scale_persistence=round(min(1.0, hit_count / 3.0), 3),
                mean_strength=round(min(1.0, strength * 1.35), 3),
                strike_deg=round(line_strike_deg(geom), 2),
            )
        )
    return out


def run_stage_05_extraction(
    ws: IntegratedWorkspace,
    terrain_edge: np.ndarray,
    optical_edge: np.ndarray,
    sar_edge: np.ndarray,
    seed: int,
    thresholds: dict[str, float],
) -> dict[str, list[StreamSegment]]:
    """Extract multi-scale lineaments independently across terrain, optical, and SAR streams."""
    return {
        "terrain": _extract_stream_multiscale(terrain_edge, ws, "terrain", seed + 101, thresholds),
        "optical": _extract_stream_multiscale(optical_edge, ws, "optical", seed + 202, thresholds),
        "sar": _extract_stream_multiscale(sar_edge, ws, "sar", seed + 303, thresholds),
    }
