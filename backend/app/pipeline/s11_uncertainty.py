"""Stage 11: Bootstrap Monte-Carlo uncertainty, method disagreement, and plain-English/Gujarati explainability."""

from __future__ import annotations

import numpy as np

from app.config import ScoringConfig
from app.pipeline.s06_fusion import FusedCandidate
from app.pipeline.s10_scoring import compute_rule_score


def _direction_label(strike_deg: float) -> str:
    if strike_deg < 22.5 or strike_deg >= 157.5:
        return "N–S"
    if strike_deg < 67.5:
        return "NE–SW"
    if strike_deg < 112.5:
        return "E–W"
    return "NW–SE"


def run_stage_11_uncertainty(
    candidates: list[FusedCandidate],
    cfg: ScoringConfig,
    seed: int,
) -> list[FusedCandidate]:
    """Run Monte-Carlo perturbation of weights & sensor scores to estimate CI and disagreement."""
    rng = np.random.default_rng(seed + 777)
    n_iter = int(cfg.uncertainty.get("bootstrap_iterations", 100))
    jitter = float(cfg.uncertainty.get("weight_jitter_frac", 0.20))
    noise_std = float(cfg.uncertainty.get("feature_noise_std", 0.05))
    min_disp = float(cfg.thresholds.get("min_confidence_display", 0.25))
    base_weights = cfg.weights
    base_penalty = cfg.penalties.get("anthropogenic_overlap", 0.42)

    for cand in candidates:
        samples = np.zeros(n_iter, dtype=np.float32)
        for i in range(n_iter):
            w_pert = {
                k: max(0.01, float(v * rng.uniform(1.0 - jitter, 1.0 + jitter)))
                for k, v in base_weights.items()
            }
            p_pert = max(0.05, float(base_penalty * rng.uniform(1.0 - jitter, 1.0 + jitter)))
            # Create lightweight perturbed proxy score
            cand_copy = FusedCandidate(
                code=cand.code,
                name=cand.name,
                geometry_utm=cand.geometry_utm,
                length_km=cand.length_km,
                strike_deg=cand.strike_deg,
                stream_count=cand.stream_count,
                streams_present=cand.streams_present,
                scale_persistence=float(np.clip(cand.scale_persistence + rng.normal(0.0, noise_std), 0.0, 1.0)),
                optical_score=float(np.clip(cand.optical_score + rng.normal(0.0, noise_std), 0.0, 1.0)),
                terrain_score=float(np.clip(cand.terrain_score + rng.normal(0.0, noise_std), 0.0, 1.0)),
                sar_score=float(np.clip(cand.sar_score + rng.normal(0.0, noise_std), 0.0, 1.0)),
                scarp_sharpness=float(np.clip(cand.scarp_sharpness + rng.normal(0.0, noise_std), 0.0, 1.0)),
                drainage_offset_score=float(np.clip(cand.drainage_offset_score + rng.normal(0.0, noise_std), 0.0, 1.0)),
                offset_streams_count=cand.offset_streams_count,
                seismicity_score=float(np.clip(cand.seismicity_score + rng.normal(0.0, noise_std), 0.0, 1.0)),
                aligned_eq_count=cand.aligned_eq_count,
                deformation_score=float(np.clip(cand.deformation_score + rng.normal(0.0, noise_std), 0.0, 1.0)),
                anthropogenic_overlap=cand.anthropogenic_overlap,
            )
            r_s = compute_rule_score(cand_copy, w_pert, p_pert)
            # Blend 55% perturbed rule score + 45% ML score with small jitter
            m_s = float(np.clip(cand.ml_score + rng.normal(0.0, noise_std * 0.7), 0.02, 0.98))
            samples[i] = 0.55 * r_s + 0.45 * m_s

        mean_c = float(np.mean(samples))
        lo = float(np.percentile(samples, 5))
        hi = float(np.percentile(samples, 95))
        half_w = max(0.02, (hi - lo) / 2.0)

        cand.confidence = round(float(np.clip(mean_c, 0.03, 0.97)), 3)
        cand.ci_low = round(float(np.clip(lo, 0.01, cand.confidence)), 3)
        cand.ci_high = round(float(np.clip(hi, cand.confidence, 0.99)), 3)
        cand.ci_half_width = round(half_w, 3)
        cand.method_disagreement = round(abs(cand.rule_score - cand.ml_score), 3)
        cand.survival_rate = round(float(np.mean(samples >= min_disp)), 3)

        dir_str = _direction_label(cand.strike_deg)
        if cand.anthropogenic_flag:
            reasons_txt = ", ".join(cand.anthropogenic_reasons) or "linear infrastructure"
            cand.explanation_en = (
                f"{cand.length_km:.1f} km {dir_str} feature flagged as likely non-geological ({reasons_txt}); "
                f"retained for auditability rather than deleted. Confidence {cand.confidence:.2f} (±{cand.ci_half_width:.2f})."
            )
            cand.explanation_gu = (
                f"{cand.length_km:.1f} કિમી {dir_str} રેખા માનવનિર્મિત માળખા ({reasons_txt}) સાથે મેળ ખાય છે; "
                f"ઓડિટ માટે જાળવેલ છે. વિશ્વસનીયતા {cand.confidence:.2f} (±{cand.ci_half_width:.2f})."
            )
        else:
            cand.explanation_en = (
                f"{cand.length_km:.1f} km {dir_str} lineament, seen in {cand.stream_count} of 3 data streams "
                f"({', '.join(cand.streams_present)}), offsets {cand.offset_streams_count} streams, "
                f"aligned with {cand.aligned_eq_count} past earthquakes. "
                f"Confidence {cand.confidence:.2f} (±{cand.ci_half_width:.2f})."
            )
            cand.explanation_gu = (
                f"{cand.length_km:.1f} કિમી {dir_str} સંભવિત ફોલ્ટ, 3 માંથી {cand.stream_count} ડેટા સ્ટ્રીમમાં દેખાય છે, "
                f"{cand.offset_streams_count} જળમાર્ગ વિચલન અને {cand.aligned_eq_count} ભૂકંપ સાથે સંરેખિત છે. "
                f"વિશ્વસનીયતા {cand.confidence:.2f} (±{cand.ci_half_width:.2f})."
            )

    return candidates
