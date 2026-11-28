"""Verify hash-chained Provenance Ledger integrity and tamper detection."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import ProvenanceLedgerEntry
from app.services.ledger import verify_ledger_integrity


def test_ledger_chain_and_tamper_detection(test_workspace) -> None:
    with TestClient(app) as client:
        runs = client.get("/api/runs").json()
        assert len(runs) >= 1
        run_id = runs[0]["id"]

        cands = client.get(f"/api/runs/{run_id}/candidates").json()
        assert len(cands) >= 2
        cid = cands[0]["id"]

        # Analyst proposes acceptance
        r1 = client.post(
            f"/api/candidates/{cid}/review",
            json={
                "action": "propose_accept",
                "actor_name": "Analyst Patel",
                "actor_role": "analyst",
                "notes": "Aligned with KMF scarp",
            },
        )
        assert r1.status_code == 200

        # Analyst cannot finalize approval (role check)
        r_forbidden = client.post(
            f"/api/candidates/{cid}/review",
            json={
                "action": "approve_accept",
                "actor_name": "Analyst Patel",
                "actor_role": "analyst",
            },
        )
        assert r_forbidden.status_code == 403

        # Senior Reviewer approves acceptance
        r2 = client.post(
            f"/api/candidates/{cid}/review",
            json={
                "action": "approve_accept",
                "actor_name": "Dr. Jadeja (ISR)",
                "actor_role": "senior_reviewer",
                "notes": "Approved for screening",
            },
        )
        assert r2.status_code == 200
        assert r2.json()["candidate"]["review_status"] == "accepted"

        verify_ok = client.get("/api/ledger/verify").json()
        assert verify_ok["valid"] is True
        assert verify_ok["checked_count"] >= 3

        # Simulate database tampering on an intermediate row
        db = SessionLocal()
        try:
            target = (
                db.query(ProvenanceLedgerEntry)
                .order_by(ProvenanceLedgerEntry.seq_index.asc())
                .offset(1)
                .first()
            )
            assert target is not None
            orig_notes = target.notes
            target.notes = "TAMPERED_RECORD"
            db.commit()

            tamper_res = verify_ledger_integrity(db)
            assert tamper_res["valid"] is False
            assert tamper_res["broken_at_index"] == target.seq_index

            # Restore clean state for subsequent tests
            target.notes = orig_notes
            db.commit()
            assert verify_ledger_integrity(db)["valid"] is True
        finally:
            db.close()
