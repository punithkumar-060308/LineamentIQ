"""Stage 9: InSAR-style deformation gradient & coherence proxy scoring (explicitly tagged as proxy)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import sobel

from app.pipeline.s01_integration import IntegratedWorkspace
from app.pipeline.s06_fusion import FusedCandidate, _sample_raster_along_line


def run_stage_09_deformation(
    ws: IntegratedWorkspace,
    candidates: list[FusedCandidate],
    overlay_dir: Path,
) -> list[FusedCandidate]:
    """Compute cross-fault LOS velocity gradient proxy and interferometric coherence."""
    gx = sobel(ws.deformation_vel, axis=1) / 8.0
    gy = sobel(ws.deformation_vel, axis=0) / 8.0
    grad = np.hypot(gx, gy)
    grad_norm = np.clip(grad / (np.percentile(grad, 97.5) + 1e-4), 0.0, 1.0).astype(np.float32)

    # Render web-registered deformation heatmap PNG
    v_clip = np.clip(ws.deformation_vel, -3.5, 3.5) / 3.5  # -1..+1
    r = np.clip(0.5 + 0.5 * v_clip, 0.0, 1.0)
    b = np.clip(0.5 - 0.5 * v_clip, 0.0, 1.0)
    g = np.clip(1.0 - np.abs(v_clip) * 0.75, 0.0, 1.0) * 0.55
    alpha = (np.clip(0.25 + 0.65 * np.abs(v_clip), 0.25, 0.88) * 255).astype(np.uint8)
    rgba = np.dstack([(np.stack([r, g, b], axis=-1) * 255).astype(np.uint8), alpha])
    Image.fromarray(rgba, mode="RGBA").save(overlay_dir / "deformation.png")

    for cand in candidates:
        g_vals = _sample_raster_along_line(grad_norm, cand.geometry_utm, ws, radius_px=3)
        c_vals = _sample_raster_along_line(ws.coherence, cand.geometry_utm, ws, radius_px=2)
        deform = float(np.clip(np.percentile(g_vals, 78) * 1.25, 0.0, 1.0))
        coh = float(np.clip(np.mean(c_vals), 0.0, 1.0))
        cand.deformation_score = round(deform, 3)
        cand.coherence_mean = round(coh, 3)

    return candidates
