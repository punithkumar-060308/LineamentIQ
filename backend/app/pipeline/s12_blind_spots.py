"""Stage 12: Satellite detectability & blind-spot mapping (vegetation, low relief, cloud gaps, SAR distortion)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from pyproj import Transformer
from rasterio.features import shapes
from scipy.ndimage import binary_closing, binary_opening
from shapely.geometry import mapping, shape
from shapely.ops import transform as shapely_transform

from app.config import ScoringConfig
from app.pipeline.s01_integration import IntegratedWorkspace
from app.pipeline.s02_terrain import TerrainDerivatives
from app.pipeline.s03_optical import OpticalDerivatives


@dataclass
class BlindSpotResult:
    id: str
    reason_code: str
    reason_label: str
    severity: float
    area_km2: float
    geometry_utm: Any
    geometry_ll: dict[str, Any]
    recommendation_hint: str


REASON_META: dict[int, tuple[str, str, str]] = {
    1: (
        "dense_vegetation",
        "Dense Vegetation Canopy (Optical & DEM Concealed)",
        "Deploy C/L-band SAR polarimetry + UAV LiDAR canopy penetration or ERT transects.",
    ),
    2: (
        "low_relief",
        "Ultra-Low Topographic Relief (Salt Flat / Alluvial Cover)",
        "Requires ERT/GPR subsurface imaging, micro-gravimetry, or InSAR time-series.",
    ),
    3: (
        "cloud_gaps",
        "Persistent Cloud Occlusion (Optical Stream Degraded)",
        "Task cloud-free VHR optical pass or rely on ascending/descending Sentinel-1 SAR.",
    ),
    4: (
        "sar_distortion",
        "Steep Slope SAR Layover / Foreshortening",
        "Acquire opposite-orbit SAR pass and nadir stereo optical imagery.",
    ),
}


def run_stage_12_blind_spots(
    ws: IntegratedWorkspace,
    terrain: TerrainDerivatives,
    optical: OpticalDerivatives,
    cfg: ScoringConfig,
) -> list[BlindSpotResult]:
    """Compute per-cell detectability insufficiency codes and vectorize blind-spot polygons."""
    bs_cfg = cfg.blind_spot
    ndvi_th = bs_cfg.get("ndvi_dense_veg", 0.48)
    slope_th = bs_cfg.get("slope_low_relief_deg", 0.55)
    cloud_th = bs_cfg.get("cloud_gap_thresh", 0.40)
    sar_slope_th = bs_cfg.get("sar_layover_slope_deg", 24.0)
    min_area_km2 = bs_cfg.get("min_polygon_area_km2", 6.0)

    # Priority order: cloud_gaps (3), dense_vegetation (1), sar_distortion (4), low_relief (2)
    code_grid = np.zeros((ws.height, ws.width), dtype=np.uint8)
    sev_grid = np.zeros((ws.height, ws.width), dtype=np.float32)

    low_relief_mask = terrain.slope_deg < slope_th
    veg_mask = optical.ndvi > ndvi_th
    cloud_mask_b = ws.cloud_mask > cloud_th
    sar_mask = terrain.slope_deg > sar_slope_th

    # Restrict low_relief slightly inside northern/alluvial plains so isolated tiny flat pixels aren't noisy
    code_grid[low_relief_mask] = 2
    sev_grid[low_relief_mask] = np.clip((slope_th - terrain.slope_deg[low_relief_mask]) / slope_th, 0.35, 0.90)

    code_grid[veg_mask] = 1
    sev_grid[veg_mask] = np.clip((optical.ndvi[veg_mask] - ndvi_th) / 0.35 + 0.45, 0.45, 0.95)

    code_grid[cloud_mask_b] = 3
    sev_grid[cloud_mask_b] = np.clip(ws.cloud_mask[cloud_mask_b], 0.45, 0.96)

    code_grid[sar_mask] = 4
    sev_grid[sar_mask] = 0.72

    to_ll = Transformer.from_crs(ws.crs, "EPSG:4326", always_xy=True)
    zones: list[BlindSpotResult] = []
    idx = 1

    for code_val, (rcode, rlabel, hint) in REASON_META.items():
        mask = code_grid == code_val
        if not np.any(mask):
            continue
        cleaned = binary_opening(binary_closing(mask, structure=np.ones((3, 3))), structure=np.ones((3, 3)))
        for geom_dict, val in shapes(cleaned.astype(np.uint8), mask=cleaned, transform=ws.transform):
            if int(val) != 1:
                continue
            poly_utm = shape(geom_dict).simplify(ws.pixel_size_m * 1.4, preserve_topology=True)
            area_km2 = float(poly_utm.area / 1_000_000.0)
            if area_km2 < min_area_km2:
                continue
            poly_ll = shapely_transform(to_ll.transform, poly_utm)
            # Average severity inside mask component
            mean_sev = float(np.clip(np.mean(sev_grid[mask]), 0.35, 0.96))
            zones.append(
                BlindSpotResult(
                    id=f"BS-{idx:03d}",
                    reason_code=rcode,
                    reason_label=rlabel,
                    severity=round(mean_sev, 3),
                    area_km2=round(area_km2, 2),
                    geometry_utm=poly_utm,
                    geometry_ll=mapping(poly_ll),
                    recommendation_hint=hint,
                )
            )
            idx += 1

    zones.sort(key=lambda z: z.area_km2, reverse=True)
    return zones
