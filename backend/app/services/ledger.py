"""Tamper-evident SHA-256 hash-chained provenance ledger service."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import ProvenanceLedgerEntry

GENESIS_HASH = "0" * 64


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_entry_hash(
    entry_id: str,
    run_id: str,
    candidate_id: str | None,
    actor_name: str,
    actor_role: str,
    action: str,
    before_state: dict[str, Any] | None,
    after_state: dict[str, Any] | None,
    notes: str | None,
    timestamp_iso: str,
    prev_hash: str,
) -> str:
    payload = _canonical_json(
        {
            "entry_id": entry_id,
            "run_id": run_id,
            "candidate_id": candidate_id,
            "actor_name": actor_name,
            "actor_role": actor_role,
            "action": action,
            "before_state": before_state,
            "after_state": after_state,
            "notes": notes,
            "timestamp_iso": timestamp_iso,
            "prev_hash": prev_hash,
        }
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def append_ledger_entry(
    db: Session,
    *,
    run_id: str,
    candidate_id: str | None,
    actor_name: str,
    actor_role: str,
    action: str,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
    notes: str | None = None,
) -> ProvenanceLedgerEntry:
    """Append a cryptographically chained entry linked to the current chain head."""
    last = (
        db.query(ProvenanceLedgerEntry)
        .order_by(ProvenanceLedgerEntry.seq_index.desc())
        .first()
    )
    prev_hash = last.entry_hash if last else GENESIS_HASH
    entry_id = f"LED-{uuid.uuid4().hex[:12]}"
    ts = datetime.now(timezone.utc).isoformat()
    entry_hash = compute_entry_hash(
        entry_id=entry_id,
        run_id=run_id,
        candidate_id=candidate_id,
        actor_name=actor_name,
        actor_role=actor_role,
        action=action,
        before_state=before_state,
        after_state=after_state,
        notes=notes,
        timestamp_iso=ts,
        prev_hash=prev_hash,
    )
    row = ProvenanceLedgerEntry(
        entry_id=entry_id,
        run_id=run_id,
        candidate_id=candidate_id,
        actor_name=actor_name,
        actor_role=actor_role,
        action=action,
        before_state_json=before_state,
        after_state_json=after_state,
        notes=notes,
        timestamp_iso=ts,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
    )
    db.add(row)
    db.flush()
    return row


def verify_ledger_integrity(db: Session) -> dict[str, Any]:
    """Recompute every SHA-256 hash link from genesis to head and report tampering if any."""
    rows = (
        db.query(ProvenanceLedgerEntry)
        .order_by(ProvenanceLedgerEntry.seq_index.asc())
        .all()
    )
    expected_prev = GENESIS_HASH
    head_hash = GENESIS_HASH

    for row in rows:
        if row.prev_hash != expected_prev:
            return {
                "valid": False,
                "checked_count": len(rows),
                "head_hash": row.entry_hash,
                "broken_at_index": row.seq_index,
                "detail": f"Chain break at seq_index={row.seq_index}: prev_hash mismatch.",
            }
        recomputed = compute_entry_hash(
            entry_id=row.entry_id,
            run_id=row.run_id,
            candidate_id=row.candidate_id,
            actor_name=row.actor_name,
            actor_role=row.actor_role,
            action=row.action,
            before_state=row.before_state_json,
            after_state=row.after_state_json,
            notes=row.notes,
            timestamp_iso=row.timestamp_iso,
            prev_hash=row.prev_hash,
        )
        if recomputed != row.entry_hash:
            return {
                "valid": False,
                "checked_count": len(rows),
                "head_hash": row.entry_hash,
                "broken_at_index": row.seq_index,
                "detail": f"Payload tampered at seq_index={row.seq_index} ({row.entry_id}): digest mismatch.",
            }
        expected_prev = row.entry_hash
        head_hash = row.entry_hash

    return {
        "valid": True,
        "checked_count": len(rows),
        "head_hash": head_hash,
        "broken_at_index": None,
        "detail": f"Verified {len(rows)} hash-chained ledger entries from genesis with zero tampering.",
    }
