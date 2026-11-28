"""Export service: GeoJSON, zipped Shapefile, CSV, executive run PDF report, and Site Shield PDF report."""

from __future__ import annotations

import csv
import io
import json
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import matplotlib
import shapefile
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from shapely.geometry import shape
from sqlalchemy.orm import Session

from app.models import BlindSpotZone, CandidateFault, Dataset, PipelineRun, Recommendation
from app.services.ledger import verify_ledger_integrity


def export_geojson(db: Session, run_id: str) -> bytes:
    run = db.get(PipelineRun, run_id)
    if not run:
        raise ValueError(f"Run {run_id} not found")
    cands = (
        db.query(CandidateFault)
        .filter(CandidateFault.run_id == run_id, CandidateFault.is_archived.is_(False))
        .order_by(CandidateFault.confidence.desc())
        .all()
    )
    features = []
    for c in cands:
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "id": c.id,
                    "code": c.code,
                    "name": c.name,
                    "review_status": c.review_status,
                    "proposed_status": c.proposed_status,
                    "activity_class": c.activity_class,
                    "confidence": c.confidence,
                    "ci_half_width": c.ci_half_width,
                    "rule_score": c.rule_score,
                    "ml_score": c.ml_score,
                    "stream_count": c.stream_count,
                    "streams_present": ",".join(c.streams_present),
                    "anthropogenic_flag": c.anthropogenic_flag,
                    "anthropogenic_reasons": ",".join(c.anthropogenic_reasons),
                    "length_km": c.length_km,
                    "strike_deg": c.strike_deg,
                    "explanation_en": c.explanation_en,
                    "run_id": run.id,
                    "seed": run.seed,
                    "code_version": run.code_version,
                },
                "geometry": c.geometry_json,
            }
        )
    payload = {
        "type": "FeatureCollection",
        "metadata": {
            "system": "LineamentIQ",
            "run_id": run.id,
            "seed": run.seed,
            "code_version": run.code_version,
            "input_hashes": run.input_hashes_json,
            "disclaimer": "Indicative candidate output only; requires expert review and field validation.",
        },
        "features": features,
    }
    return json.dumps(payload, indent=2).encode("utf-8")


def export_csv(db: Session, run_id: str) -> bytes:
    run = db.get(PipelineRun, run_id)
    if not run:
        raise ValueError(f"Run {run_id} not found")
    cands = (
        db.query(CandidateFault)
        .filter(CandidateFault.run_id == run_id, CandidateFault.is_archived.is_(False))
        .order_by(CandidateFault.confidence.desc())
        .all()
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "code",
            "name",
            "review_status",
            "activity_class",
            "confidence",
            "ci_low",
            "ci_high",
            "rule_score",
            "ml_score",
            "method_disagreement",
            "stream_count",
            "streams_present",
            "length_km",
            "strike_deg",
            "aligned_eq_count",
            "offset_streams_count",
            "anthropogenic_flag",
            "anthropogenic_reasons",
            "run_id",
            "seed",
            "explanation_en",
        ]
    )
    for c in cands:
        writer.writerow(
            [
                c.id,
                c.code,
                c.name,
                c.review_status,
                c.activity_class,
                c.confidence,
                c.ci_low,
                c.ci_high,
                c.rule_score,
                c.ml_score,
                c.method_disagreement,
                c.stream_count,
                "|".join(c.streams_present),
                c.length_km,
                c.strike_deg,
                c.aligned_eq_count,
                c.offset_streams_count,
                c.anthropogenic_flag,
                "|".join(c.anthropogenic_reasons),
                run.id,
                run.seed,
                c.explanation_en,
            ]
        )
    return buf.getvalue().encode("utf-8")


def export_shapefile_zip(db: Session, run_id: str) -> bytes:
    run = db.get(PipelineRun, run_id)
    if not run:
        raise ValueError(f"Run {run_id} not found")
    cands = (
        db.query(CandidateFault)
        .filter(CandidateFault.run_id == run_id, CandidateFault.is_archived.is_(False))
        .all()
    )
    rows = []
    geoms = []
    for c in cands:
        geoms.append(shape(c.geometry_json))
        rows.append(
            {
                "code": c.code[:16],
                "status": c.review_status[:16],
                "activity": c.activity_class[:16],
                "conf": float(c.confidence),
                "rule_sc": float(c.rule_score),
                "ml_sc": float(c.ml_score),
                "streams": int(c.stream_count),
                "anthro": int(c.anthropogenic_flag),
                "len_km": float(c.length_km),
                "strike": float(c.strike_deg),
                "run_id": run.id[:18],
            }
        )
    if not rows:
        raise ValueError("No candidates to export")

    wgs84_prj = (
        'GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]],'
        'PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]]'
    )
    with tempfile.TemporaryDirectory() as tmp:
        shp_base = Path(tmp) / f"lineamentiq_{run.id}"
        w = shapefile.Writer(str(shp_base), shapeType=shapefile.POLYLINE)
        w.field("code", "C", size=16)
        w.field("status", "C", size=16)
        w.field("activity", "C", size=16)
        w.field("conf", "N", decimal=3)
        w.field("rule_sc", "N", decimal=3)
        w.field("ml_sc", "N", decimal=3)
        w.field("streams", "N", decimal=0)
        w.field("anthro", "N", decimal=0)
        w.field("len_km", "N", decimal=2)
        w.field("strike", "N", decimal=1)
        w.field("run_id", "C", size=24)

        for geom, rec in zip(geoms, rows):
            w.line([[list(pt) for pt in geom.coords]])
            w.record(
                rec["code"],
                rec["status"],
                rec["activity"],
                rec["conf"],
                rec["rule_sc"],
                rec["ml_sc"],
                rec["streams"],
                rec["anthro"],
                rec["len_km"],
                rec["strike"],
                rec["run_id"],
            )
        w.close()
        (Path(tmp) / f"lineamentiq_{run.id}.prj").write_text(wgs84_prj, encoding="utf-8")

        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for p in Path(tmp).iterdir():
                zf.write(p, arcname=p.name)
        return zip_buf.getvalue()


def _render_map_snapshot(
    cands: list[CandidateFault],
    blind_spots: list[BlindSpotZone],
    bounds: list[float],
    site_marker: tuple[float, float, str] | None = None,
) -> io.BytesIO:
    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=150)
    fig.patch.set_facecolor("#0a1222")
    ax.set_facecolor("#0f1b33")

    for bs in blind_spots:
        geom = shape(bs.geometry_json)
        polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
        for poly in polys:
            xs, ys = poly.exterior.xy
            ax.fill(xs, ys, facecolor="#f59e0b", alpha=0.22, edgecolor="#f59e0b", linewidth=0.8)

    for c in cands:
        geom = shape(c.geometry_json)
        xs, ys = geom.xy
        color = "#f59e0b" if c.anthropogenic_flag else ("#2dd4bf" if c.review_status == "accepted" else "#38bdf8")
        ls = "--" if c.review_status == "candidate" else "-"
        ax.plot(xs, ys, color=color, linewidth=1.2 + 2.2 * c.confidence, linestyle=ls)
        mid = geom.interpolate(0.5, normalized=True)
        ax.text(mid.x, mid.y, c.code, color="#e2e8f0", fontsize=6.5, fontweight="bold")

    if site_marker:
        slon, slat, sname = site_marker
        ax.scatter([slon], [slat], color="#ef4444", s=65, zorder=10, edgecolors="white", linewidths=1.0)
        ax.text(slon, slat + 0.015, sname, color="#fecaca", fontsize=7.5, fontweight="bold", ha="center")

    if len(bounds) == 4:
        ax.set_xlim(bounds[0], bounds[2])
        ax.set_ylim(bounds[1], bounds[3])
    ax.tick_params(colors="#94a3b8", labelsize=7)
    ax.set_xlabel("Longitude (°E)", color="#cbd5e1", fontsize=8)
    ax.set_ylabel("Latitude (°N)", color="#cbd5e1", fontsize=8)
    ax.set_title("LineamentIQ Candidate Map & Satellite Blind Spots", color="#f8fafc", fontsize=10, pad=8)
    ax.grid(color="#1e293b", linestyle=":", linewidth=0.6)

    out = io.BytesIO()
    plt.tight_layout()
    fig.savefig(out, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    out.seek(0)
    return out


def export_run_pdf(db: Session, run_id: str) -> bytes:
    run = db.get(PipelineRun, run_id)
    if not run:
        raise ValueError(f"Run {run_id} not found")
    dataset = db.get(Dataset, run.dataset_id)
    cands = (
        db.query(CandidateFault)
        .filter(CandidateFault.run_id == run_id, CandidateFault.is_archived.is_(False))
        .order_by(CandidateFault.confidence.desc())
        .all()
    )
    blind_spots = db.query(BlindSpotZone).filter(BlindSpotZone.run_id == run_id).all()
    recs = (
        db.query(Recommendation)
        .filter(Recommendation.run_id == run_id)
        .order_by(Recommendation.rank.asc())
        .all()
    )
    ledger_check = verify_ledger_integrity(db)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
    styles = getSampleStyleSheet()
    story: list[Any] = []

    story.append(Paragraph("<b>LineamentIQ — Technical Fault &amp; Site Screening Report (GSH-ISR-01)</b>", styles["Title"]))
    story.append(
        Paragraph(
            f"Run ID: <b>{run.id}</b> | Study Area: <b>{dataset.name if dataset else 'Kachchh'}</b> | "
            f"Mode: <b>{dataset.source_mode if dataset else 'synthetic'}</b> | Seed: <b>{run.seed}</b> | "
            f"Ledger Head Hash: <font size=7>{ledger_check['head_hash'][:28]}...</font> ({'VERIFIED' if ledger_check['valid'] else 'BROKEN'})",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "<font color='#b91c1c'><b>IMPORTANT DISCLAIMER:</b> All mapped features remain indicative candidates until "
            "accepted by a Senior Reviewer and verified in the field. Activity classes are indicative only and do NOT "
            "constitute a formal seismic hazard determination (contextualized with IS 1893 / AERB siting workflows).</font>",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 8))

    snap = _render_map_snapshot(cands, blind_spots, run.raster_bounds_json)
    story.append(RLImage(snap, width=175 * mm, height=102 * mm))
    story.append(Spacer(1, 8))

    # Validation & summary table
    val = run.validation_json or {}
    story.append(Paragraph("<b>1. Run Metrics &amp; Validation Summary</b>", styles["Heading2"]))
    val_tbl = Table(
        [
            ["Candidates", "Flagged Non-Geo", "Blind-Spot Area", "Precision", "Recall", "F1 @ 1.5 km", "Mean Offset"],
            [
                str(len(cands)),
                str(sum(1 for c in cands if c.anthropogenic_flag)),
                f"{sum(b.area_km2 for b in blind_spots):.1f} km²",
                f"{val.get('precision', 0):.2f}",
                f"{val.get('recall', 0):.2f}",
                f"{val.get('f1', 0):.2f}",
                f"{val.get('mean_distance_m', 'N/A')} m",
            ],
        ],
        colWidths=[24 * mm] * 7,
    )
    val_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    story.append(val_tbl)
    story.append(Spacer(1, 8))

    # Top Candidates
    story.append(Paragraph("<b>2. Extracted Candidates &amp; Dual-Scoring Evidence</b>", styles["Heading2"]))
    cand_rows = [["Code", "Status", "Activity", "Conf (±CI)", "Rule / ML", "Streams", "Notes / Flag"]]
    for c in cands[:14]:
        cand_rows.append(
            [
                c.code,
                c.review_status.upper(),
                c.activity_class,
                f"{c.confidence:.2f} (±{c.ci_half_width:.2f})",
                f"{c.rule_score:.2f} / {c.ml_score:.2f}",
                f"{c.stream_count}/3",
                "NON-GEO FLAG" if c.anthropogenic_flag else f"{c.length_km:.1f} km, {c.aligned_eq_count} EQ",
            ]
        )
    c_tbl = Table(cand_rows, colWidths=[21 * mm, 22 * mm, 25 * mm, 24 * mm, 24 * mm, 16 * mm, 45 * mm])
    c_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ]
        )
    )
    story.append(c_tbl)
    story.append(Spacer(1, 8))

    # Next Best Look Recommendations
    story.append(Paragraph("<b>3. Next Best Look — Prioritized ISR Investigations</b>", styles["Heading2"]))
    rec_rows = [["Rank", "Target", "Method", "Effort", "EIG"]]
    for r in recs[:6]:
        rec_rows.append([str(r.rank), r.title[:48], r.suggested_method, r.effort_tier, f"{r.eig_score:.3f}"])
    r_tbl = Table(rec_rows, colWidths=[12 * mm, 76 * mm, 52 * mm, 18 * mm, 19 * mm])
    r_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#b45309")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ]
        )
    )
    story.append(r_tbl)
    story.append(Spacer(1, 8))

    # Limitations
    story.append(Paragraph("<b>4. Methodological Limitations</b>", styles["Heading2"]))
    story.append(
        Paragraph(
            "• Satellite optical &amp; DEM detectability drops severely under dense scrub (NDVI &gt; 0.48), flat salt flats (&lt; 0.55°), and monsoon cloud cover.<br/>"
            "• Deformation gradient is a proxy indicator unless paired with multi-temporal Sentinel-1 interferograms.<br/>"
            "• Subsurface fault dip, slip rate, and recurrence interval cannot be measured from surface lineaments alone and require paleoseismic trenching or ERT/GPR.",
            styles["Normal"],
        )
    )

    doc.build(story)
    return buf.getvalue()


def export_site_shield_pdf(db: Session, run_id: str, screen_result: dict[str, Any]) -> bytes:
    """One-click printable PDF report for a dropped Site Shield pin."""
    run = db.get(PipelineRun, run_id)
    if not run:
        raise ValueError(f"Run {run_id} not found")
    cands = (
        db.query(CandidateFault)
        .filter(CandidateFault.run_id == run_id, CandidateFault.is_archived.is_(False))
        .all()
    )
    blind_spots = db.query(BlindSpotZone).filter(BlindSpotZone.run_id == run_id).all()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
    styles = getSampleStyleSheet()
    story: list[Any] = []

    story.append(Paragraph("<b>LineamentIQ — Site Shield Screening Report</b>", styles["Title"]))
    story.append(
        Paragraph(
            f"Site: <b>{screen_result['site_name']}</b> ({screen_result['category']}) | "
            f"Coordinates: <b>{screen_result['lat']:.4f}°N, {screen_result['lon']:.4f}°E</b> | "
            f"Indicative Exposure: <b>{screen_result['exposure_tier']} ({screen_result['indicative_exposure_score']}/100)</b>",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"<font color='#b91c1c'><b>DISCLAIMER:</b> {screen_result['disclaimer']}</font>", styles["Normal"]))
    story.append(Spacer(1, 8))

    snap = _render_map_snapshot(
        cands,
        blind_spots,
        run.raster_bounds_json,
        site_marker=(screen_result["lon"], screen_result["lat"], screen_result["site_name"]),
    )
    story.append(RLImage(snap, width=175 * mm, height=100 * mm))
    story.append(Spacer(1, 8))

    rows = [["Band", "Code", "Distance (km)", "Status", "Activity", "Confidence"]]
    for h in screen_result["nearby_candidates"]:
        rows.append([h["band"], h["code"], f"{h['distance_km']:.2f}", h["review_status"], h["activity_class"], f"{h['confidence']:.2f}"])
    if len(rows) == 1:
        rows.append(["10 km", "None", "-", "-", "-", "-"])

    tbl = Table(rows, colWidths=[22 * mm, 28 * mm, 28 * mm, 30 * mm, 35 * mm, 30 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(tbl)
    doc.build(story)
    return buf.getvalue()
