"""Stage 3: Optical derivatives (sign-canonical PCA, NDVI, ferric ratio, Gabor/Sobel edge enhancement)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, sobel

from app.pipeline.s01_integration import IntegratedWorkspace


@dataclass
class OpticalDerivatives:
    pca_rgb: np.ndarray  # (3, H, W)
    ndvi: np.ndarray  # (H, W)
    iron_oxide_ratio: np.ndarray  # (H, W)
    optical_edge_strength: np.ndarray  # (H, W) 0..1


def run_stage_03_optical(ws: IntegratedWorkspace, overlay_dir: Path) -> OpticalDerivatives:
    """Compute cloud-attenuated optical PCA, NDVI, mineral ratio, and edge enhancement."""
    blue, green, red, nir = ws.optical[0], ws.optical[1], ws.optical[2], ws.optical[3]

    ndvi = ((nir - red) / (nir + red + 1e-4)).astype(np.float32)
    iron_ratio = (red / (blue + 1e-4)).astype(np.float32)

    # Sign-canonical SVD PCA across the 4 optical bands
    h, w = blue.shape
    flat = np.stack([blue, green, red, nir], axis=0).reshape(4, -1).T.astype(np.float64)
    mean = flat.mean(axis=0)
    centered = flat - mean
    _, _, vt = np.linalg.svd(centered, full_matrices=False)
    for k in range(3):
        if vt[k, np.argmax(np.abs(vt[k]))] < 0:
            vt[k] *= -1.0
    pcs = (centered @ vt[:3].T).T.reshape(3, h, w).astype(np.float32)

    pca_norm = np.zeros_like(pcs)
    for k in range(3):
        lo, hi = np.percentile(pcs[k], 2), np.percentile(pcs[k], 98)
        pca_norm[k] = np.clip((pcs[k] - lo) / (hi - lo + 1e-5), 0.0, 1.0)

    # Edge strength from PC1 & Red-NIR contrast, attenuated in cloudy pixels
    pc1_s = gaussian_filter(pca_norm[0], sigma=0.8)
    gx1 = sobel(pc1_s, axis=1)
    gy1 = sobel(pc1_s, axis=0)
    pc2_s = gaussian_filter(pca_norm[1], sigma=0.8)
    gx2 = sobel(pc2_s, axis=1)
    gy2 = sobel(pc2_s, axis=0)
    raw_edge = np.hypot(gx1, gy1) + 0.7 * np.hypot(gx2, gy2)
    clear_weight = np.clip(1.0 - 1.15 * ws.cloud_mask, 0.05, 1.0)
    edge_norm = np.clip(raw_edge / (np.percentile(raw_edge, 97.5) + 1e-4), 0.0, 1.0) * clear_weight

    # Render web-registered true-color & PCA PNGs
    def _stretch(band: np.ndarray) -> np.ndarray:
        lo, hi = np.percentile(band, 2), np.percentile(band, 98)
        return np.clip((band - lo) / (hi - lo + 1e-5), 0.0, 1.0)

    rgb = np.stack([_stretch(red), _stretch(green), _stretch(blue)], axis=-1)
    alpha = np.full((h, w), 235, dtype=np.uint8)
    Image.fromarray(np.dstack([(rgb * 255).astype(np.uint8), alpha]), mode="RGBA").save(
        overlay_dir / "optical_rgb.png"
    )
    pca_vis = np.transpose(pca_norm, (1, 2, 0))
    Image.fromarray(np.dstack([(pca_vis * 255).astype(np.uint8), alpha]), mode="RGBA").save(
        overlay_dir / "optical_pca.png"
    )

    return OpticalDerivatives(
        pca_rgb=pca_norm,
        ndvi=ndvi,
        iron_oxide_ratio=iron_ratio,
        optical_edge_strength=edge_norm.astype(np.float32),
    )
