"""Verify synthetic fault recovery F1 threshold, anthropogenic flagging, blind spots, and determinism."""

from __future__ import annotations

from pathlib import Path

from app.config import get_scoring_config
from app.pipeline.s01_integration import run_stage_01_integration
from app.pipeline.s02_terrain import run_stage_02_terrain
from app.pipeline.s03_optical import run_stage_03_optical
from app.pipeline.s04_sar import run_stage_04_sar
from app.pipeline.s05_extraction import run_stage_05_extraction
from app.pipeline.s06_fusion import run_stage_06_fusion
from app.pipeline.s07_filtering import run_stage_07_filtering
from app.pipeline.s08_seismicity import run_stage_08_seismicity
from app.pipeline.s09_deformation import run_stage_09_deformation
from app.pipeline.s10_scoring import run_stage_10_scoring
from app.pipeline.s11_uncertainty import run_stage_11_uncertainty
from app.pipeline.s12_blind_spots import run_stage_12_blind_spots
from app.pipeline.s13_activity import run_stage_13_activity
from app.pipeline.s14_validation import run_stage_14_validation
from app.pipeline.s16_next_best_look import run_stage_16_next_best_look
from app.synthetic.kachchh_generator import DEFAULT_SITES, generate_synthetic_kachchh_dataset


def _run_full_memory_pipeline(data_dir: Path, overlay_dir: Path, seed: int = 42):
    cfg = get_scoring_config()
    ws = run_stage_01_integration(data_dir)
    terrain = run_stage_02_terrain(ws, overlay_dir)
    optical = run_stage_03_optical(ws, overlay_dir)
    sar = run_stage_04_sar(ws, overlay_dir)
    segs = run_stage_05_extraction(
        ws,
        terrain.terrain_edge_strength,
        optical.optical_edge_strength,
        sar.sar_edge_strength,
        seed=seed,
        thresholds=cfg.thresholds,
    )
    cands = run_stage_06_fusion(ws, segs, terrain, optical, sar, cfg.thresholds)
    cands = run_stage_07_filtering(ws, cands, cfg.thresholds)
    cands = run_stage_08_seismicity(ws, cands, cfg.thresholds)
    cands = run_stage_09_deformation(ws, cands, overlay_dir)
    cands, importances = run_stage_10_scoring(ws, cands, cfg, seed=seed)
    cands = run_stage_11_uncertainty(cands, cfg, seed=seed)
    blind_spots = run_stage_12_blind_spots(ws, terrain, optical, cfg)
    cands = run_stage_13_activity(cands)
    val = run_stage_14_validation(ws, cands, default_tolerance_m=1500.0)
    recs = run_stage_16_next_best_look(ws, cands, blind_spots, DEFAULT_SITES)
    cands.sort(key=lambda c: (-c.confidence, c.code))
    return cands, blind_spots, val, recs, importances


def test_synthetic_f1_anthropogenic_flagging_and_determinism(tmp_path: Path) -> None:
    data_dir = tmp_path / "syn_data"
    generate_synthetic_kachchh_dataset(data_dir, seed=42)

    cands_1, bs_1, val_1, recs_1, imp_1 = _run_full_memory_pipeline(data_dir, tmp_path / "ov1", seed=42)
    cands_2, bs_2, val_2, recs_2, imp_2 = _run_full_memory_pipeline(data_dir, tmp_path / "ov2", seed=42)

    # 1. Validation F1 threshold on synthetic Kachchh ground truth
    assert val_1["f1"] >= 0.72, f"Expected F1 >= 0.72, got {val_1}"
    assert val_1["precision"] >= 0.68
    assert val_1["recall"] >= 0.72

    # 2. Anthropogenic features are flagged, NEVER deleted
    flagged = [c for c in cands_1 if c.anthropogenic_flag]
    assert len(flagged) >= 2, "Expected road/canal/field features to be retained & flagged"
    assert all(len(c.anthropogenic_reasons) >= 1 for c in flagged)

    # 3. Blind spots & Next Best Look outputs populated
    assert len(bs_1) >= 2
    assert any(b.reason_code in ("dense_vegetation", "low_relief", "cloud_gaps") for b in bs_1)
    assert len(recs_1) >= 3
    assert recs_1[0].eig_score >= recs_1[-1].eig_score

    # 4. Strict determinism with identical seed
    assert [(c.code, c.confidence, c.rule_score, c.ml_score, c.length_km) for c in cands_1] == [
        (c.code, c.confidence, c.rule_score, c.ml_score, c.length_km) for c in cands_2
    ]
    assert imp_1 == imp_2
    assert [(r.title, r.eig_score) for r in recs_1] == [(r.title, r.eig_score) for r in recs_2]
    assert val_1["f1"] == val_2["f1"]
