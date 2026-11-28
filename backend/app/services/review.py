"""Role-based candidate review actions: propose, approve, edit vertices, split, merge, undo, revert."""

from __future__ import annotations

import uuid
from typing import Any

from pyproj import Geod
from shapely.geometry import LineString, shape
from sqlalchemy.orm import Session

from app.models import CandidateFault, ProvenanceLedgerEntry
from app.schemas import MergeCandidatesRequest, ReviewActionRequest
from app.services.ledger import append_ledger_entry

_GEOD = Geod(ellps="WGS84")


def _line_length_km_and_strike(geom_dict: dict[str, Any]) -> tuple[float, float]:
    geom = shape(geom_dict)
    coords = list(geom.coords)
    length_m = float(_GEOD.geometry_length(geom))
    if len(coords) >= 2:
        az, _, _ = _GEOD.inv(coords[0][0], coords[0][1], coords[-1][0], coords[-1][1])
        strike = float(az % 180.0)
    else:
        strike = 0.0
    return round(length_m / 1000.0, 2), round(strike, 1)


def _snapshot(cand: CandidateFault) -> dict[str, Any]:
    return {
        "review_status": cand.review_status,
        "proposed_status": cand.proposed_status,
        "geometry": cand.geometry_json,
        "length_km": cand.length_km,
        "strike_deg": cand.strike_deg,
        "reviewer_notes": cand.reviewer_notes,
        "is_archived": cand.is_archived,
    }


def apply_review_action(db: Session, candidate_id: str, req: ReviewActionRequest) -> dict[str, Any]:
    """Apply an expert review action and log it in the hash-chained provenance ledger."""
    cand = db.get(CandidateFault, candidate_id)
    if cand is None:
        raise ValueError(f"Candidate {candidate_id} not found")

    before = _snapshot(cand)

    if req.action == "propose_accept":
        cand.proposed_status = "accepted"
        cand.reviewer_notes = req.notes or cand.reviewer_notes

    elif req.action == "propose_reject":
        cand.proposed_status = "rejected"
        cand.reviewer_notes = req.notes or cand.reviewer_notes

    elif req.action == "approve_accept":
        if req.actor_role != "senior_reviewer":
            raise PermissionError("Only Senior Reviewer can finalize acceptance.")
        cand.review_status = "accepted"
        cand.proposed_status = "accepted"
        cand.reviewer_notes = req.notes or cand.reviewer_notes

    elif req.action == "approve_reject":
        if req.actor_role != "senior_reviewer":
            raise PermissionError("Only Senior Reviewer can finalize rejection.")
        cand.review_status = "rejected"
        cand.proposed_status = "rejected"
        cand.reviewer_notes = req.notes or cand.reviewer_notes

    elif req.action == "edit_geometry":
        if not req.geometry:
            raise ValueError("geometry is required for edit_geometry")
        length_km, strike_deg = _line_length_km_and_strike(req.geometry)
        cand.geometry_json = req.geometry
        cand.length_km = length_km
        cand.strike_deg = strike_deg
        cand.reviewer_notes = req.notes or cand.reviewer_notes

    elif req.action == "revert_original":
        length_km, strike_deg = _line_length_km_and_strike(cand.original_geometry_json)
        cand.geometry_json = cand.original_geometry_json
        cand.length_km = length_km
        cand.strike_deg = strike_deg
        cand.review_status = "candidate"
        cand.proposed_status = None

    elif req.action == "undo":
        last_edit = (
            db.query(ProvenanceLedgerEntry)
            .filter(
                ProvenanceLedgerEntry.candidate_id == cand.id,
                ProvenanceLedgerEntry.before_state_json.isnot(None),
                ProvenanceLedgerEntry.action != "undo",
            )
            .order_by(ProvenanceLedgerEntry.seq_index.desc())
            .first()
        )
        if last_edit and last_edit.before_state_json:
            prev = last_edit.before_state_json
            cand.review_status = prev.get("review_status", cand.review_status)
            cand.proposed_status = prev.get("proposed_status")
            if prev.get("geometry"):
                cand.geometry_json = prev["geometry"]
                cand.length_km = float(prev.get("length_km", cand.length_km))
                cand.strike_deg = float(prev.get("strike_deg", cand.strike_deg))
            cand.reviewer_notes = prev.get("reviewer_notes")
            cand.is_archived = bool(prev.get("is_archived", False))

    elif req.action == "split":
        coords = list(cand.geometry_json.get("coordinates", []))
        if len(coords) < 3:
            # Subdivide midpoint first if only 2 vertices exist
            mid = [(coords[0][0] + coords[1][0]) / 2.0, (coords[0][1] + coords[1][1]) / 2.0]
            coords = [coords[0], mid, coords[1]]
        split_idx = req.split_vertex_index if req.split_vertex_index is not None else len(coords) // 2
        split_idx = max(1, min(len(coords) - 2, split_idx))

        geom_a = {"type": "LineString", "coordinates": coords[: split_idx + 1]}
        geom_b = {"type": "LineString", "coordinates": coords[split_idx:]}
        len_a, str_a = _line_length_km_and_strike(geom_a)
        len_b, str_b = _line_length_km_and_strike(geom_b)

        cand.geometry_json = geom_a
        cand.length_km = len_a
        cand.strike_deg = str_a

        child_id = f"{cand.run_id}-{cand.code}-S{uuid.uuid4().hex[:4]}"
        child = CandidateFault(
            id=child_id,
            run_id=cand.run_id,
            code=f"{cand.code}B",
            name=f"{cand.name} (Split Segment)",
            geometry_json=geom_b,
            original_geometry_json=geom_b,
            length_km=len_b,
            strike_deg=str_b,
            stream_count=cand.stream_count,
            streams_present=cand.streams_present,
            scale_persistence=cand.scale_persistence,
            optical_score=cand.optical_score,
            terrain_score=cand.terrain_score,
            sar_score=cand.sar_score,
            scarp_sharpness=cand.scarp_sharpness,
            drainage_offset_score=cand.drainage_offset_score,
            offset_streams_count=cand.offset_streams_count,
            seismicity_score=cand.seismicity_score,
            aligned_eq_count=cand.aligned_eq_count,
            earthquake_ids_json=cand.earthquake_ids_json,
            deformation_score=cand.deformation_score,
            coherence_mean=cand.coherence_mean,
            anthropogenic_flag=cand.anthropogenic_flag,
            anthropogenic_overlap=cand.anthropogenic_overlap,
            anthropogenic_reasons=cand.anthropogenic_reasons,
            rule_score=cand.rule_score,
            ml_score=cand.ml_score,
            confidence=cand.confidence,
            ci_low=cand.ci_low,
            ci_high=cand.ci_high,
            ci_half_width=cand.ci_half_width,
            method_disagreement=cand.method_disagreement,
            survival_rate=cand.survival_rate,
            feature_contributions_json=cand.feature_contributions_json,
            activity_class=cand.activity_class,
            review_status="candidate",
            explanation_en=f"Split segment from {cand.code}: {len_b:.1f} km trace.",
            explanation_gu=f"{cand.code} માંથી વિભાજિત ભાગ: {len_b:.1f} કિમી.",
            matched_ref_name=cand.matched_ref_name,
        )
        db.add(child)
        db.flush()
        append_ledger_entry(
            db,
            run_id=cand.run_id,
            candidate_id=child_id,
            actor_name=req.actor_name,
            actor_role=req.actor_role,
            action="split_create_child",
            before_state=None,
            after_state=_snapshot(child),
            notes=f"Split from {cand.code}",
        )

    after = _snapshot(cand)
    entry = append_ledger_entry(
        db,
        run_id=cand.run_id,
        candidate_id=cand.id,
        actor_name=req.actor_name,
        actor_role=req.actor_role,
        action=req.action,
        before_state=before,
        after_state=after,
        notes=req.notes,
    )
    db.commit()
    db.refresh(cand)
    return {"candidate": cand, "ledger_entry_id": entry.entry_id}


def merge_candidates(db: Session, req: MergeCandidatesRequest) -> dict[str, Any]:
    """Merge two candidates into the primary candidate and archive the secondary with audit lineage."""
    primary = db.get(CandidateFault, req.primary_candidate_id)
    secondary = db.get(CandidateFault, req.secondary_candidate_id)
    if primary is None or secondary is None:
        raise ValueError("Both primary and secondary candidates must exist")
    if primary.id == secondary.id:
        raise ValueError("Cannot merge a candidate with itself")

    before_p = _snapshot(primary)
    before_s = _snapshot(secondary)

    c1 = list(primary.geometry_json.get("coordinates", []))
    c2 = list(secondary.geometry_json.get("coordinates", []))
    # Choose nearest endpoints to stitch smoothly
    d_end_start = (c1[-1][0] - c2[0][0]) ** 2 + (c1[-1][1] - c2[0][1]) ** 2
    d_end_end = (c1[-1][0] - c2[-1][0]) ** 2 + (c1[-1][1] - c2[-1][1]) ** 2
    d_start_end = (c1[0][0] - c2[-1][0]) ** 2 + (c1[0][1] - c2[-1][1]) ** 2
    d_start_start = (c1[0][0] - c2[0][0]) ** 2 + (c1[0][1] - c2[0][1]) ** 2
    best = min(d_end_start, d_end_end, d_start_end, d_start_start)
    if best == d_end_start:
        merged_coords = c1 + c2
    elif best == d_end_end:
        merged_coords = c1 + list(reversed(c2))
    elif best == d_start_end:
        merged_coords = c2 + c1
    else:
        merged_coords = list(reversed(c2)) + c1

    merged_geom = {"type": "LineString", "coordinates": merged_coords}
    length_km, strike_deg = _line_length_km_and_strike(merged_geom)

    primary.geometry_json = merged_geom
    primary.length_km = length_km
    primary.strike_deg = strike_deg
    primary.streams_present = sorted(list(set(primary.streams_present) | set(secondary.streams_present)))
    primary.stream_count = len(primary.streams_present)
    primary.confidence = round((primary.confidence + secondary.confidence) / 2.0, 3)
    primary.aligned_eq_count += secondary.aligned_eq_count
    primary.earthquake_ids_json = sorted(list(set(primary.earthquake_ids_json) | set(secondary.earthquake_ids_json)))
    primary.explanation_en = f"Merged trace ({primary.code} + {secondary.code}), {length_km:.1f} km total."

    secondary.is_archived = True
    secondary.reviewer_notes = f"Merged into {primary.code}"

    append_ledger_entry(
        db,
        run_id=primary.run_id,
        candidate_id=primary.id,
        actor_name=req.actor_name,
        actor_role=req.actor_role,
        action="merge_primary",
        before_state=before_p,
        after_state=_snapshot(primary),
        notes=req.notes or f"Merged {secondary.code} into {primary.code}",
    )
    append_ledger_entry(
        db,
        run_id=secondary.run_id,
        candidate_id=secondary.id,
        actor_name=req.actor_name,
        actor_role=req.actor_role,
        action="merge_archive_secondary",
        before_state=before_s,
        after_state=_snapshot(secondary),
        notes=f"Archived after merge into {primary.code}",
    )
    db.commit()
    db.refresh(primary)
    return {"merged_candidate": primary, "archived_candidate_id": secondary.id}
