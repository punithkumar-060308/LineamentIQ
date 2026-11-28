"""Stage 10: Dual scoring (YAML Rule-Based Score + Random Forest ML Classifier) & bilingual explainability."""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import RandomForestClassifier

from app.config import ScoringConfig
from app.pipeline.s01_integration import IntegratedWorkspace
from app.pipeline.s06_fusion import FusedCandidate

FEATURE_NAMES: list[str] = [
    "terrain_score",
    "optical_score",
    "sar_score",
    "stream_agreement",
    "scale_persistence",
    "scarp_sharpness",
    "drainage_offset_score",
    "seismicity_score",
    "deformation_score",
    "anthropogenic_overlap",
]


def candidate_feature_vector(cand: FusedCandidate) -> list[float]:
    return [
        cand.terrain_score,
        cand.optical_score,
        cand.sar_score,
        round(cand.stream_count / 3.0, 3),
        cand.scale_persistence,
        cand.scarp_sharpness,
        cand.drainage_offset_score,
        cand.seismicity_score,
        cand.deformation_score,
        cand.anthropogenic_overlap,
    ]


def compute_rule_score(cand: FusedCandidate, weights: dict[str, float], anthro_penalty: float) -> float:
    stream_agree = cand.stream_count / 3.0
    raw = (
        weights.get("terrain_score", 0.22) * cand.terrain_score
        + weights.get("optical_score", 0.16) * cand.optical_score
        + weights.get("sar_score", 0.18) * cand.sar_score
        + weights.get("stream_agreement", 0.14) * stream_agree
        + weights.get("scale_persistence", 0.08) * cand.scale_persistence
        + weights.get("scarp_sharpness", 0.07) * cand.scarp_sharpness
        + weights.get("drainage_offset_score", 0.06) * cand.drainage_offset_score
        + weights.get("seismicity_score", 0.05) * cand.seismicity_score
        + weights.get("deformation_score", 0.04) * cand.deformation_score
    )
    w_sum = sum(
        weights.get(k, 0.0)
        for k in [
            "terrain_score",
            "optical_score",
            "sar_score",
            "stream_agreement",
            "scale_persistence",
            "scarp_sharpness",
            "drainage_offset_score",
            "seismicity_score",
            "deformation_score",
        ]
    )
    norm = raw / max(1e-6, w_sum)
    penalized = norm - anthro_penalty * cand.anthropogenic_overlap
    return round(float(np.clip(penalized, 0.02, 0.98)), 3)


def _build_training_corpus(ws: IntegratedWorkspace, candidates: list[FusedCandidate], seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Build deterministic calibration dataset combining synthetic tectonic priors + reference fault matches."""
    rng = np.random.default_rng(seed + 555)
    x_rows: list[list[float]] = []
    y_rows: list[int] = []

    # Positive tectonic prototypes (exposed scarps + concealed SAR/seismicity faults)
    for _ in range(90):
        concealed = bool(rng.random() < 0.25)
        if concealed:
            t, o, s = rng.uniform(0.15, 0.42), rng.uniform(0.12, 0.35), rng.uniform(0.62, 0.95)
            scarp = rng.uniform(0.05, 0.25)
            agree = rng.choice([0.333, 0.667])
        else:
            t, o, s = rng.uniform(0.55, 0.95), rng.uniform(0.45, 0.92), rng.uniform(0.55, 0.94)
            scarp = rng.uniform(0.42, 0.92)
            agree = rng.choice([0.667, 1.0, 1.0])
        x_rows.append(
            [
                float(t),
                float(o),
                float(s),
                float(agree),
                float(rng.uniform(0.55, 1.0)),
                float(scarp),
                float(rng.uniform(0.25, 0.88)),
                float(rng.uniform(0.30, 0.95)),
                float(rng.uniform(0.25, 0.90)),
                float(rng.uniform(0.0, 0.12)),
            ]
        )
        y_rows.append(1)

    # Negative anthropogenic & random noise prototypes
    for _ in range(90):
        is_anthro = bool(rng.random() < 0.6)
        if is_anthro:
            x_rows.append(
                [
                    float(rng.uniform(0.15, 0.45)),
                    float(rng.uniform(0.55, 0.92)),
                    float(rng.uniform(0.50, 0.88)),
                    float(rng.choice([0.333, 0.667])),
                    float(rng.uniform(0.33, 0.85)),
                    float(rng.uniform(0.05, 0.30)),
                    float(rng.uniform(0.0, 0.15)),
                    float(rng.uniform(0.0, 0.22)),
                    float(rng.uniform(0.0, 0.20)),
                    float(rng.uniform(0.50, 1.0)),
                ]
            )
        else:
            x_rows.append(
                [
                    float(rng.uniform(0.08, 0.38)),
                    float(rng.uniform(0.08, 0.38)),
                    float(rng.uniform(0.08, 0.38)),
                    0.333,
                    0.333,
                    float(rng.uniform(0.05, 0.28)),
                    float(rng.uniform(0.0, 0.18)),
                    float(rng.uniform(0.0, 0.25)),
                    float(rng.uniform(0.0, 0.22)),
                    float(rng.uniform(0.0, 0.25)),
                ]
            )
        y_rows.append(0)

    # Augment lightly with clear reference-matched / anthropogenic-flagged priors if available
    for c in candidates:
        if c.anthropogenic_flag:
            x_rows.append(candidate_feature_vector(c))
            y_rows.append(0)

    return np.array(x_rows, dtype=np.float32), np.array(y_rows, dtype=np.int32)


def run_stage_10_scoring(
    ws: IntegratedWorkspace,
    candidates: list[FusedCandidate],
    cfg: ScoringConfig,
    seed: int,
) -> tuple[list[FusedCandidate], dict[str, float]]:
    """Compute transparent rule scores and Random Forest probabilities with feature importances."""
    if not candidates:
        return candidates, {name: round(1.0 / len(FEATURE_NAMES), 3) for name in FEATURE_NAMES}

    weights = cfg.weights
    penalty = cfg.penalties.get("anthropogenic_overlap", 0.42)

    X_train, y_train = _build_training_corpus(ws, candidates, seed)
    clf = RandomForestClassifier(
        n_estimators=120,
        max_depth=6,
        min_samples_leaf=3,
        random_state=seed,
        n_jobs=1,
    )
    clf.fit(X_train, y_train)

    importances = {
        name: round(float(val), 4) for name, val in zip(FEATURE_NAMES, clf.feature_importances_)
    }

    X_cand = np.array([candidate_feature_vector(c) for c in candidates], dtype=np.float32)
    probs = clf.predict_proba(X_cand)[:, 1]

    for cand, ml_p in zip(candidates, probs):
        cand.rule_score = compute_rule_score(cand, weights, penalty)
        cand.ml_score = round(float(np.clip(ml_p, 0.02, 0.98)), 3)
        vec = candidate_feature_vector(cand)
        cand.feature_contributions = {
            name: round(float(val * imp), 4)
            for name, val, imp in zip(FEATURE_NAMES, vec, clf.feature_importances_)
        }

    return candidates, importances
