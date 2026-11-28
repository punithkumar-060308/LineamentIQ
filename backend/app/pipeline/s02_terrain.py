"""Stage 2: Terrain derivatives (8-azimuth hillshade, slope, aspect, curvature, TPI, streams, drainage-offset proxy)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, sobel, uniform_filter

from app.pipeline.s01_integration import IntegratedWorkspace


@dataclass
class TerrainDerivatives:
    hillshades_8: np.ndarray  # (8, H, W)
    hillshade_composite: np.ndarray  # (H, W) 0..1
    slope_deg: np.ndarray  # (H, W)
    aspect_deg: np.ndarray  # (H, W)
    curvature: np.ndarray  # (H, W)
    tpi: np.ndarray  # (H, W)
    stream_mask: np.ndarray  # (H, W) float 0..1
    drainage_offset_proxy: np.ndarray  # (H, W) float 0..1
    terrain_edge_strength: np.ndarray  # (H, W) float 0..1


def _compute_hillshade(dz_dx: np.ndarray, dz_dy: np.ndarray, azimuth_deg: float, altitude_deg: float = 40.0) -> np.ndarray:
    az_rad = np.radians(360.0 - azimuth_deg + 90.0)
    zen_rad = np.radians(90.0 - altitude_deg)
    slope_rad = np.arctan(np.hypot(dz_dx, dz_dy))
    aspect_rad = np.arctan2(dz_dy, -dz_dx)
    hs = (
        np.cos(zen_rad) * np.cos(slope_rad)
        + np.sin(zen_rad) * np.sin(slope_rad) * np.cos(az_rad - aspect_rad)
    )
    return np.clip(hs, 0.0, 1.0).astype(np.float32)


def _save_png(arr: np.ndarray, path: Path, colormap: str = "gray") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    norm = np.clip(arr, 0.0, 1.0)
    if colormap == "gray":
        rgb = np.stack([norm, norm, norm], axis=-1)
        alpha = np.full(norm.shape, 235, dtype=np.uint8)
    elif colormap == "terrain_tpi":
        r = np.clip(0.15 + 0.85 * norm, 0.0, 1.0)
        g = np.clip(0.55 + 0.35 * (1.0 - np.abs(norm - 0.5) * 2.0), 0.0, 1.0)
        b = np.clip(0.95 - 0.80 * norm, 0.0, 1.0)
        rgb = np.stack([r, g, b], axis=-1)
        alpha = np.full(norm.shape, 200, dtype=np.uint8)
    else:
        rgb = np.stack([norm, norm, norm], axis=-1)
        alpha = np.full(norm.shape, 220, dtype=np.uint8)
    rgba = np.dstack([(rgb * 255).astype(np.uint8), alpha])
    Image.fromarray(rgba, mode="RGBA").save(path)


def run_stage_02_terrain(ws: IntegratedWorkspace, overlay_dir: Path) -> TerrainDerivatives:
    """Compute multi-azimuth hillshades, morphometric indices, and drainage-offset proxy."""
    dem_smooth = gaussian_filter(ws.dem, sigma=0.75)
    dz_dy, dz_dx = np.gradient(dem_smooth, ws.pixel_size_m)
    slope_rad = np.arctan(np.hypot(dz_dx, dz_dy))
    slope_deg = np.degrees(slope_rad).astype(np.float32)
    aspect_deg = (np.degrees(np.arctan2(dz_dy, -dz_dx)) % 360.0).astype(np.float32)

    azimuths = [0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0]
    hs_stack = np.stack([_compute_hillshade(dz_dx, dz_dy, az) for az in azimuths], axis=0)
    # Multi-directional PCA-like / variance-enhanced composite preserves scarps at every strike
    hs_mean = np.mean(hs_stack, axis=0)
    hs_std = np.std(hs_stack, axis=0)
    hs_comp = np.clip(0.75 * hs_mean + 0.65 * hs_std, 0.0, 1.0).astype(np.float32)

    # Profile + plan curvature approximation via Laplacian
    d2x = sobel(dz_dx, axis=1) / (8.0 * ws.pixel_size_m)
    d2y = sobel(dz_dy, axis=0) / (8.0 * ws.pixel_size_m)
    curvature = (d2x + d2y).astype(np.float32)

    # Topographic Position Index (TPI) at 7-pixel window
    local_mean = uniform_filter(ws.dem, size=7)
    tpi = (ws.dem - local_mean).astype(np.float32)

    # Incised stream network proxy: negative TPI channels where local valley depth is pronounced
    valley_depth = np.clip(-tpi, 0.0, None)
    stream_norm = valley_depth / (np.percentile(valley_depth, 98.5) + 1e-4)
    stream_mask = np.clip((stream_norm - 0.18) / 0.55, 0.0, 1.0).astype(np.float32)

    # Drainage-offset proxy: local high-curvature channel deflection near high slope-break zones
    slope_break = np.clip(slope_deg / (np.percentile(slope_deg, 96) + 1e-3), 0.0, 1.0)
    st_gx, st_gy = np.gradient(gaussian_filter(stream_mask, sigma=1.2))
    stream_bend = np.hypot(sobel(st_gx, axis=0), sobel(st_gy, axis=1))
    stream_bend_n = stream_bend / (np.percentile(stream_bend, 98) + 1e-4)
    drainage_offset_proxy = np.clip(
        gaussian_filter(stream_mask * stream_bend_n, sigma=2.2) * (0.4 + 0.8 * slope_break),
        0.0,
        1.0,
    ).astype(np.float32)

    # Terrain scarp-break strength combining slope-break and directional hillshade gradient
    hs_grad = np.zeros_like(slope_deg)
    for i in range(4):
        gx, gy = np.gradient(hs_stack[i])
        hs_grad = np.maximum(hs_grad, np.hypot(gx, gy))
    scarp_raw = 0.55 * slope_break + 0.45 * np.clip(hs_grad / (np.percentile(hs_grad, 97) + 1e-4), 0.0, 1.0)
    terrain_edge_strength = np.clip(scarp_raw, 0.0, 1.0).astype(np.float32)

    _save_png(hs_comp, overlay_dir / "hillshade.png", colormap="gray")
    tpi_vis = np.clip((tpi - np.percentile(tpi, 4)) / (np.percentile(tpi, 96) - np.percentile(tpi, 4) + 1e-4), 0.0, 1.0)
    _save_png(0.6 * slope_break + 0.4 * tpi_vis, overlay_dir / "slope_tpi.png", colormap="terrain_tpi")

    return TerrainDerivatives(
        hillshades_8=hs_stack,
        hillshade_composite=hs_comp,
        slope_deg=slope_deg,
        aspect_deg=aspect_deg,
        curvature=curvature,
        tpi=tpi,
        stream_mask=stream_mask,
        drainage_offset_proxy=drainage_offset_proxy,
        terrain_edge_strength=terrain_edge_strength,
    )
