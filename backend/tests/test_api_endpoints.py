"""End-to-end API tests: datasets, uploads, review split/merge, sensitivity, assistant, Site Shield, and exports."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.main import app


def test_full_api_workflow(test_workspace) -> None:
    with TestClient(app) as client:
        # 1. Health & datasets
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        runs = client.get("/api/runs").json()
        run_id = runs[0]["id"]
        cands = client.get(f"/api/runs/{run_id}/candidates").json()
        assert len(cands) >= 3
        c0 = cands[0]

        # 2. Sensitivity rescoring
        sens = client.post(
            f"/api/runs/{run_id}/sensitivity",
            json={
                "weights": {
                    "terrain_score": 0.30,
                    "optical_score": 0.15,
                    "sar_score": 0.25,
                    "stream_agreement": 0.10,
                    "scale_persistence": 0.05,
                    "scarp_sharpness": 0.05,
                    "drainage_offset_score": 0.04,
                    "seismicity_score": 0.03,
                    "deformation_score": 0.03,
                },
                "anthropogenic_penalty": 0.42,
                "confidence_threshold": 0.45,
            },
        )
        assert sens.status_code == 200
        assert sens.json()["total_count"] == len(cands)

        # 3. Site Shield pin screening & PDF report
        screen = client.post(
            "/api/sites/screen",
            json={
                "run_id": run_id,
                "name": "Bhuj Test Substation",
                "category": "Power Grid",
                "lat": 23.35,
                "lon": 69.75,
            },
        )
        assert screen.status_code == 200
        assert "indicative_exposure_score" in screen.json()

        site_pdf = client.post(
            "/api/sites/report-pdf",
            json={
                "run_id": run_id,
                "name": "Bhuj Test Substation",
                "category": "Power Grid",
                "lat": 23.35,
                "lon": 69.75,
            },
        )
        assert site_pdf.status_code == 200
        assert site_pdf.content.startswith(b"%PDF-")

        # 4. Ask LineamentIQ rule-based fallback
        nl = client.post(
            "/api/assistant/query",
            json={"run_id": run_id, "query": "high confidence faults within 15 km of Bhuj"},
        )
        assert nl.status_code == 200
        assert len(nl.json()["filter_chips"]) >= 1

        # 5. Split & revert geometry
        split_res = client.post(
            f"/api/candidates/{c0['id']}/review",
            json={"action": "split", "actor_name": "Tester", "actor_role": "analyst"},
        )
        assert split_res.status_code == 200

        # 6. Offline Terrain-RGB tile & raster overlay PNG
        tile = client.get(f"/api/rasters/{run_id}/terrain-rgb/9/355/219.png")
        assert tile.status_code == 200
        assert tile.content[:4] == b"\x89PNG"

        hs = client.get(f"/api/rasters/{run_id}/overlay/hillshade.png")
        assert hs.status_code == 200
        assert hs.content[:4] == b"\x89PNG"

        # 7. Upload CSV points
        csv_bytes = b"id,lat,lon,note\nFP-UP-1,23.35,69.78,Scarp outcrop\n"
        up = client.post(
            "/api/datasets/upload",
            files={"file": ("field_pts.csv", csv_bytes, "text/csv")},
            data={"dataset_name": "Uploaded Field Points", "layer_role": "field_points"},
        )
        assert up.status_code == 200
        assert up.json()["feature_count"] == 1

        # 8. Synchronous second run + Run Compare
        run2 = client.post("/api/runs?sync=true", json={"seed": 77}).json()
        cmp_res = client.get(f"/api/runs/compare?run_a={run_id}&run_b={run2['id']}")
        assert cmp_res.status_code == 200
        assert "matched" in cmp_res.json()

        # 9. Exports (GeoJSON, CSV, Shapefile zip, Executive PDF)
        for fmt, magic in [("geojson", b"{"), ("csv", b"id,code"), ("shapefile", b"PK"), ("pdf", b"%PDF-")]:
            exp = client.get(f"/api/exports/{run_id}/{fmt}")
            assert exp.status_code == 200, f"Export {fmt} failed: {exp.text}"
            assert exp.content.startswith(magic)

        gj = json.loads(client.get(f"/api/exports/{run_id}/geojson").content.decode("utf-8"))
        assert len(gj["features"]) >= 3

        # 10. Upload exported zipped Shapefile back into datasets
        shp_bytes = client.get(f"/api/exports/{run_id}/shapefile").content
        up_shp = client.post(
            "/api/datasets/upload",
            files={"file": ("exported.zip", shp_bytes, "application/zip")},
            data={"dataset_name": "Uploaded Shapefile", "layer_role": "reference_faults"},
        )
        assert up_shp.status_code == 200
        assert up_shp.json()["feature_count"] >= 3
