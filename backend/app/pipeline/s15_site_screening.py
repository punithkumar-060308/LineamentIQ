"""Stage 15: Critical infrastructure site proximity screening (1 / 5 / 10 km bands)."""

from __future__ import annotations

from typing import Any

from pyproj import Transformer
from shapely.geometry import Point

from app.pipeline.s01_integration import IntegratedWorkspace
from app.pipeline.s06_fusion import FusedCandidate
from app.pipeline.s12_blind_spots import BlindSpotResult


def screen_single_site(
    site_name: str,
    category: str,
    lat: float,
    lon: float,
    target_crs: str,
    candidates: list[dict[str, Any]],
    blind_spots: list[dict[str, Any]],
) -> dict[str, Any]:
    """Screen an arbitrary site coordinate against candidate faults and blind spots."""
    to_utm = Transformer.from_crs("EPSG:4326", target_crs, always_xy=True)
    sx, sy = to_utm.transform(lon, lat)
    site_pt = Point(sx, sy)

    nearby: list[dict[str, Any]] = []
    counts = {"1km": 0, "5km": 0, "10km": 0}
    closest_km: float | None = None
    weighted_risk = 0.0

    for cand in candidates:
        if cand.get("is_archived") or cand.get("review_status") == "rejected":
            continue
        dist_km = float(site_pt.distance(cand["geometry_utm"]) / 1000.0)
        if closest_km is None or dist_km < closest_km:
            closest_km = dist_km
        if dist_km > 10.0:
            continue

        if dist_km <= 1.0:
            band = "1km"
            band_weight = 1.0
        elif dist_km <= 5.0:
            band = "5km"
            band_weight = 0.55
        else:
            band = "10km"
            band_weight = 0.25

        counts[band] += 1
        if not cand.get("anthropogenic_flag"):
            act_boost = 1.25 if cand.get("activity_class") == "likely_active" else 1.0
            weighted_risk += float(cand["confidence"]) * band_weight * act_boost

        nearby.append(
            {
                "candidate_id": cand["id"],
                "code": cand["code"],
                "name": cand["name"],
                "distance_km": round(dist_km, 2),
                "band": band,
                "confidence": cand["confidence"],
                "activity_class": cand["activity_class"],
                "review_status": cand["review_status"],
                "anthropogenic_flag": bool(cand.get("anthropogenic_flag", False)),
                "explanation_en": cand["explanation_en"],
            }
        )

    nearby.sort(key=lambda x: x["distance_km"])

    bs_reasons: list[str] = []
    for bs in blind_spots:
        if site_pt.distance(bs["geometry_utm"]) <= 1500.0:
            bs_reasons.append(bs["reason_label"])

    exposure_score = min(100.0, round(weighted_risk * 46.0 + (12.0 if bs_reasons else 0.0), 1))
    tier = "Elevated" if exposure_score >= 55.0 else ("Moderate" if exposure_score >= 25.0 else "Low")

    return {
        "site_name": site_name,
        "category": category,
        "lat": lat,
        "lon": lon,
        "indicative_exposure_score": exposure_score,
        "exposure_tier": tier,
        "closest_candidate_km": round(closest_km, 2) if closest_km is not None else None,
        "counts_by_band": counts,
        "in_blind_spot": len(bs_reasons) > 0,
        "blind_spot_reasons": bs_reasons,
        "nearby_candidates": nearby,
        "disclaimer": (
            "Indicative screening output only; candidate structures require field verification and are NOT "
            "a substitute for formal site-specific seismic hazard assessment (e.g., IS 1893 / AERB guidelines)."
        ),
    }


def run_stage_15_site_screening(
    ws: IntegratedWorkspace,
    candidates: list[FusedCandidate],
    blind_spots: list[BlindSpotResult],
    sites: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Run proximity screening across all registered infrastructure sites."""
    cand_dicts = [
        {
            "id": c.code,
            "code": c.code,
            "name": c.name,
            "geometry_utm": c.geometry_utm,
            "confidence": c.confidence,
            "activity_class": c.activity_class,
            "review_status": "candidate",
            "anthropogenic_flag": c.anthropogenic_flag,
            "explanation_en": c.explanation_en,
            "is_archived": False,
        }
        for c in candidates
    ]
    bs_dicts = [{"geometry_utm": b.geometry_utm, "reason_label": b.reason_label} for b in blind_spots]
    return [
        screen_single_site(
            site_name=s["name"],
            category=s["category"],
            lat=float(s["lat"]),
            lon=float(s["lon"]),
            target_crs=ws.crs,
            candidates=cand_dicts,
            blind_spots=bs_dicts,
        )
        for s in sites
    ]
