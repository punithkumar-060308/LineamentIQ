"""Stage 16: Next Best Look active-learning engine ranking ISR follow-up investigations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pyproj import Transformer
from shapely.geometry import Point

from app.pipeline.s01_integration import IntegratedWorkspace
from app.pipeline.s06_fusion import FusedCandidate
from app.pipeline.s12_blind_spots import BlindSpotResult


@dataclass
class RecommendationItem:
    rank: int
    title: str
    candidate_code: str | None
    blind_spot_id: str | None
    site_name: str | None
    lat: float
    lon: float
    eig_score: float
    suggested_method: str
    effort_tier: str
    rationale: str


def run_stage_16_next_best_look(
    ws: IntegratedWorkspace,
    candidates: list[FusedCandidate],
    blind_spots: list[BlindSpotResult],
    sites: list[dict[str, Any]],
) -> list[RecommendationItem]:
    """Rank ISR investigations by Expected Information Gain = confidence * uncertainty * insufficiency * site_proximity."""
    to_utm = Transformer.from_crs("EPSG:4326", ws.crs, always_xy=True)
    to_ll = Transformer.from_crs(ws.crs, "EPSG:4326", always_xy=True)

    site_pts = [
        (s["name"], Point(*to_utm.transform(float(s["lon"]), float(s["lat"]))))
        for s in sites
    ]

    raw_recs: list[RecommendationItem] = []

    # 1. Score non-anthropogenic candidate corridors, especially where they cross blind spots or lie near sites
    for cand in candidates:
        if cand.anthropogenic_flag:
            continue
        mid_pt = cand.geometry_utm.interpolate(0.5, normalized=True)
        target_pt = mid_pt

        # Check intersection with any blind spot -> focus investigation where visibility is degraded
        best_bs: BlindSpotResult | None = None
        insufficiency = 0.35
        for bs in blind_spots:
            inter = cand.geometry_utm.intersection(bs.geometry_utm)
            if not inter.is_empty and inter.length > 500.0:
                best_bs = bs
                insufficiency = max(insufficiency, float(0.60 + 0.40 * bs.severity))
                target_pt = inter.representative_point()
                break

        # Site proximity boost
        closest_site_name: str | None = None
        closest_site_km = 999.0
        for sname, spt in site_pts:
            dkm = float(cand.geometry_utm.distance(spt) / 1000.0)
            if dkm < closest_site_km:
                closest_site_km = dkm
                closest_site_name = sname
        prox_boost = 1.0 + 1.4 * float(2.71828 ** (-closest_site_km / 10.0))

        # Uncertainty normalized (higher CI width or method disagreement = higher information gain)
        norm_uncert = min(1.0, max(0.25, cand.ci_half_width * 3.5 + cand.method_disagreement * 1.4))
        eig = cand.confidence * norm_uncert * insufficiency * prox_boost

        if best_bs and best_bs.reason_code in ("dense_vegetation", "low_relief"):
            method = "ERT / GPR Subsurface Profiling"
            effort = "Medium"
        elif best_bs and best_bs.reason_code == "cloud_gaps":
            method = "Tasked VHR Stereo Optical + SAR Pass"
            effort = "Low"
        elif cand.activity_class == "likely_active" and closest_site_km <= 8.0:
            method = "Paleoseismic Trenching"
            effort = "High"
        else:
            method = "Airborne / UAV LiDAR Strip Survey"
            effort = "Medium"

        lon, lat = to_ll.transform(target_pt.x, target_pt.y)
        bs_note = f" inside {best_bs.reason_code.replace('_', ' ')} blind spot" if best_bs else ""
        site_note = f" ({closest_site_km:.1f} km from {closest_site_name})" if closest_site_name else ""
        rationale = (
            f"Candidate {cand.code} shows confidence {cand.confidence:.2f} with method disagreement "
            f"{cand.method_disagreement:.2f}{bs_note}{site_note}. {method} directly resolves slip geometry."
        )
        raw_recs.append(
            RecommendationItem(
                rank=0,
                title=f"Investigate {cand.code} via {method.split('/')[0].strip()}",
                candidate_code=cand.code,
                blind_spot_id=best_bs.id if best_bs else None,
                site_name=closest_site_name,
                lat=round(float(lat), 5),
                lon=round(float(lon), 5),
                eig_score=round(float(eig), 4),
                suggested_method=method,
                effort_tier=effort,
                rationale=rationale,
            )
        )

    # 2. Also add top blind-spot zones near critical sites that lack clear candidate traces
    for bs in blind_spots[:3]:
        rep = bs.geometry_utm.representative_point()
        closest_site_name = None
        closest_site_km = 999.0
        for sname, spt in site_pts:
            dkm = float(bs.geometry_utm.distance(spt) / 1000.0)
            if dkm < closest_site_km:
                closest_site_km = dkm
                closest_site_name = sname
        if closest_site_km > 15.0:
            continue
        prox_boost = 1.0 + 1.3 * float(2.71828 ** (-closest_site_km / 10.0))
        eig = 0.52 * bs.severity * prox_boost
        lon, lat = to_ll.transform(rep.x, rep.y)
        method = "ERT / GPR Subsurface Profiling" if bs.reason_code != "cloud_gaps" else "Tasked VHR Stereo Optical"
        raw_recs.append(
            RecommendationItem(
                rank=0,
                title=f"Clear {bs.id} Blind Spot near {closest_site_name}",
                candidate_code=None,
                blind_spot_id=bs.id,
                site_name=closest_site_name,
                lat=round(float(lat), 5),
                lon=round(float(lon), 5),
                eig_score=round(float(eig), 4),
                suggested_method=method,
                effort_tier="Medium",
                rationale=(
                    f"{bs.area_km2:.1f} km² {bs.reason_label} lies {closest_site_km:.1f} km from {closest_site_name}. "
                    f"Satellite visibility is insufficient; ground/UAV survey required."
                ),
            )
        )

    raw_recs.sort(key=lambda r: (r.eig_score, r.title), reverse=True)
    top = raw_recs[:8]
    for idx, item in enumerate(top, start=1):
        item.rank = idx
    return top
