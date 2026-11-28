"""Ask LineamentIQ natural-language query parser (Claude API + deterministic offline fallback)."""

from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx
from pyproj import Transformer
from shapely.geometry import Point, shape
from shapely.ops import transform as shapely_transform
from sqlalchemy.orm import Session

from app.models import CandidateFault, InfrastructureSite, PipelineRun
from app.schemas import AssistantQueryResponse, FilterChip


def _parse_rules(query: str, sites: list[InfrastructureSite]) -> dict[str, Any]:
    q = query.lower()
    filters: dict[str, Any] = {}

    if "high confidence" in q or "high-confidence" in q or "strong" in q:
        filters["min_confidence"] = 0.65
    elif "moderate" in q:
        filters["min_confidence"] = 0.45
    elif m := re.search(r"confidence\s*(?:>=|>|above|over)\s*(0\.\d+)", q):
        filters["min_confidence"] = float(m.group(1))

    if "likely active" in q or "active" in q:
        filters["activity_class"] = "likely_active" if "likely" in q else "active_or_possible"
    if "concealed" in q or "sar" in q or "blind" in q:
        filters["sar_only_or_concealed"] = True
    if "disagree" in q or "disagreement" in q:
        filters["min_disagreement"] = 0.14
    if "anthropogenic" in q or "road" in q or "canal" in q or "flagged" in q:
        filters["anthropogenic_only"] = True
    elif "hide anthropogenic" in q or "geological only" in q:
        filters["exclude_anthropogenic"] = True

    if m_dist := re.search(r"(?:within|under|<)\s*(\d+(?:\.\d+)?)\s*km", q):
        filters["within_km"] = float(m_dist.group(1))
    elif "near" in q:
        filters["within_km"] = 10.0

    for site in sites:
        tokens = [t.lower() for t in site.name.split() if len(t) > 3]
        if any(tok in q for tok in tokens):
            filters["site_id"] = site.id
            filters["site_name"] = site.name
            filters["site_lat"] = site.lat
            filters["site_lon"] = site.lon
            if "within_km" not in filters:
                filters["within_km"] = 10.0
            break

    if "bhuj" in q and "site_id" not in filters:
        filters["site_name"] = "Bhuj"
        filters["site_lat"] = 23.252
        filters["site_lon"] = 69.667
        filters.setdefault("within_km", 10.0)
    elif "khavda" in q and "site_id" not in filters:
        filters["site_name"] = "Khavda"
        filters["site_lat"] = 23.595
        filters["site_lon"] = 69.740
        filters.setdefault("within_km", 10.0)
    elif "bhachau" in q and "site_id" not in filters:
        filters["site_name"] = "Bhachau"
        filters["site_lat"] = 23.298
        filters["site_lon"] = 70.342
        filters.setdefault("within_km", 10.0)

    return filters


def _try_claude_parse(query: str, sites: list[InfrastructureSite]) -> dict[str, Any] | None:
    api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        return None
    site_list = ", ".join(f"{s.name} ({s.lat},{s.lon})" for s in sites)
    prompt = (
        "Convert this geospatial fault-screening query into strict JSON with optional keys: "
        "min_confidence (float 0..1), activity_class ('likely_active'|'possibly_active'|'active_or_possible'), "
        "within_km (float), site_name (str), site_lat (float), site_lon (float), "
        "min_disagreement (float), sar_only_or_concealed (bool), anthropogenic_only (bool), exclude_anthropogenic (bool). "
        f"Known sites: {site_list}. Query: {query}"
    )
    try:
        resp = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-3-5-haiku-latest",
                "max_tokens": 250,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=6.0,
        )
        resp.raise_for_status()
        text = resp.json()["content"][0]["text"]
        match = re.search(r"\{.*\}", text, flags=re.S)
        if match:
            return json.loads(match.group(0))
    except Exception:
        return None
    return None


def run_assistant_query(db: Session, run_id: str, query: str) -> AssistantQueryResponse:
    run = db.get(PipelineRun, run_id)
    if run is None:
        raise ValueError(f"Run {run_id} not found")

    sites = (
        db.query(InfrastructureSite)
        .filter(InfrastructureSite.dataset_id == run.dataset_id)
        .all()
    )
    cands = (
        db.query(CandidateFault)
        .filter(CandidateFault.run_id == run_id, CandidateFault.is_archived.is_(False))
        .all()
    )

    claude_filters = _try_claude_parse(query, sites)
    mode = "claude" if claude_filters is not None else "rule_fallback"
    filters = claude_filters if claude_filters is not None else _parse_rules(query, sites)

    to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32642", always_xy=True)
    site_pt = None
    if "site_lat" in filters and "site_lon" in filters:
        site_pt = Point(*to_utm.transform(float(filters["site_lon"]), float(filters["site_lat"])))

    matched_ids: list[str] = []
    for c in cands:
        if "min_confidence" in filters and c.confidence < float(filters["min_confidence"]):
            continue
        if filters.get("activity_class") == "likely_active" and c.activity_class != "likely_active":
            continue
        if filters.get("activity_class") == "active_or_possible" and c.activity_class not in ("likely_active", "possibly_active"):
            continue
        if filters.get("min_disagreement") and c.method_disagreement < float(filters["min_disagreement"]):
            continue
        if filters.get("anthropogenic_only") and not c.anthropogenic_flag:
            continue
        if filters.get("exclude_anthropogenic") and c.anthropogenic_flag:
            continue
        if filters.get("sar_only_or_concealed") and not (c.sar_score >= 0.45 and c.terrain_score < 0.48):
            continue
        if site_pt is not None and "within_km" in filters:
            c_utm = shapely_transform(to_utm.transform, shape(c.geometry_json))
            if c_utm.distance(site_pt) / 1000.0 > float(filters["within_km"]):
                continue
        matched_ids.append(c.id)

    chips: list[FilterChip] = []
    if "min_confidence" in filters:
        chips.append(FilterChip(key="min_confidence", label=f"Confidence ≥ {filters['min_confidence']:.2f}", value=filters["min_confidence"]))
    if "activity_class" in filters:
        chips.append(FilterChip(key="activity_class", label=f"Activity: {filters['activity_class'].replace('_', ' ')}", value=filters["activity_class"]))
    if "site_name" in filters and "within_km" in filters:
        chips.append(FilterChip(key="proximity", label=f"Within {filters['within_km']:.0f} km of {filters['site_name']}", value=filters["within_km"]))
    if filters.get("min_disagreement"):
        chips.append(FilterChip(key="min_disagreement", label=f"Method Disagreement ≥ {filters['min_disagreement']:.2f}", value=filters["min_disagreement"]))
    if filters.get("sar_only_or_concealed"):
        chips.append(FilterChip(key="concealed", label="SAR-Detected / Concealed", value=True))
    if filters.get("anthropogenic_only"):
        chips.append(FilterChip(key="anthropogenic_only", label="Flagged Non-Geological Only", value=True))
    if filters.get("exclude_anthropogenic"):
        chips.append(FilterChip(key="exclude_anthropogenic", label="Geological Candidates Only", value=True))

    fly_to = None
    if "site_lat" in filters and "site_lon" in filters:
        fly_to = {"lat": float(filters["site_lat"]), "lon": float(filters["site_lon"]), "zoom": 10.5}
    elif matched_ids:
        first = next(c for c in cands if c.id == matched_ids[0])
        mid = shape(first.geometry_json).interpolate(0.5, normalized=True)
        fly_to = {"lat": float(mid.y), "lon": float(mid.x), "zoom": 10.2}

    answer = (
        f"Matched {len(matched_ids)} candidate lineament(s) out of {len(cands)} using "
        + (", ".join(ch.label for ch in chips) if chips else "full catalog filter")
        + ". All outputs remain indicative candidates until reviewed."
    )
    return AssistantQueryResponse(
        query=query,
        mode=mode,
        answer=answer,
        filter_chips=chips,
        filters=filters,
        matched_candidate_ids=matched_ids,
        fly_to=fly_to,
    )
