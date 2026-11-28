"""Stage 4: SAR derivatives (Lee speckle filtering, texture, multi-look directional ratio edge detection)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import sobel, uniform_filter

from app.pipeline.s01_integration import IntegratedWorkspace


@dataclass
class SarDerivatives:
    vv_filtered: np.ndarray  # (H, W)
    vh_filtered: np.ndarray  # (H, W)
    texture_cv: np.ndarray  # (H, W)
    sar_edge_strength: np.ndarray  # (H, W) 0..1


def _lee_filter(img: np.ndarray, size: int = 5) -> np.ndarray:
    """Adaptive Lee speckle filter preserving linear fault/moisture boundaries."""
    img_mean = uniform_filter(img, size=size)
    img_sqr_mean = uniform_filter(img * img, size=size)
    img_var = np.maximum(img_sqr_mean - img_mean * img_mean, 0.0)
    overall_var = float(np.median(img_var) + 1e-6)
    weights = img_var / (img_var + overall_var + 1e-6)
    return (img_mean + weights * (img - img_mean)).astype(np.float32)


def run_stage_04_sar(ws: IntegratedWorkspace, overlay_dir: Path) -> SarDerivatives:
    """Filter SAR VV/VH backscatter and extract cloud- and canopy-penetrating structural edges."""
    vv_f = _lee_filter(ws.sar[0], size=5)
    vh_f = _lee_filter(ws.sar[1], size=5)

    # Local coefficient of variation texture (on linear-shifted amplitude proxy)
    vv_amp = np.power(10.0, np.clip(vv_f, -30.0, 5.0) / 20.0)
    amp_mean = uniform_filter(vv_amp, size=7)
    amp_std = np.sqrt(np.maximum(uniform_filter(vv_amp * vv_amp, size=7) - amp_mean * amp_mean, 0.0))
    texture_cv = np.clip(amp_std / (amp_mean + 1e-4), 0.0, 2.0).astype(np.float32)

    # Multi-look edge detection combining VV & VH gradients + local anomaly contrast
    gx_vv, gy_vv = sobel(vv_f, axis=1), sobel(vv_f, axis=0)
    gx_vh, gy_vh = sobel(vh_f, axis=1), sobel(vh_f, axis=0)
    grad_mag = np.hypot(gx_vv, gy_vv) + 0.65 * np.hypot(gx_vh, gy_vh)

    # Ridge enhancement via local difference-of-means (highlights narrow moisture/roughness lineaments)
    ridge_vv = np.abs(vv_f - uniform_filter(vv_f, size=9))
    combined = 0.65 * (grad_mag / (np.percentile(grad_mag, 97.5) + 1e-4)) + 0.35 * (
        ridge_vv / (np.percentile(ridge_vv, 97.5) + 1e-4)
    )
    sar_edge_strength = np.clip(combined, 0.0, 1.0).astype(np.float32)

    # Render crisp SAR VV teal-slate visualization
    lo, hi = np.percentile(vv_f, 3), np.percentile(vv_f, 97)
    vv_norm = np.clip((vv_f - lo) / (hi - lo + 1e-5), 0.0, 1.0)
    rgb = np.stack([vv_norm * 0.65, vv_norm * 0.92, vv_norm * 0.98], axis=-1)
    alpha = np.full(vv_norm.shape, 230, dtype=np.uint8)
    Image.fromarray(np.dstack([(rgb * 255).astype(np.uint8), alpha]), mode="RGBA").save(
        overlay_dir / "sar_vv.png"
    )

    return SarDerivatives(
        vv_filtered=vv_f,
        vh_filtered=vh_f,
        texture_cv=texture_cv,
        sar_edge_strength=sar_edge_strength,
    )
