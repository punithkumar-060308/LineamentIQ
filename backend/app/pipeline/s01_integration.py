"""Stage 1: Multi-sensor raster integration, reprojection, common grid resampling, and input hashing."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.transform import Affine, from_origin
from rasterio.warp import Resampling, calculate_default_transform, reproject
from shapely.geometry import shape
from shapely.ops import transform as shapely_transform


@dataclass
class IntegratedWorkspace:
    """Common-grid, metric-projected data cube ready for multi-stream extraction."""

    crs: str
    transform: Affine
    pixel_size_m: float
    width: int
    height: int
    bounds_utm: tuple[float, float, float, float]
    bounds_lonlat: list[float]  # [west, south, east, north]
    dem: np.ndarray
    optical: np.ndarray  # (4, H, W) Blue, Green, Red, NIR
    sar: np.ndarray  # (2, H, W) VV, VH
    cloud_mask: np.ndarray  # (H, W)
    deformation_vel: np.ndarray  # (H, W)
    coherence: np.ndarray  # (H, W)
    reference_faults: list[dict[str, Any]]
    anthropogenic: list[dict[str, Any]]
    earthquakes: list[dict[str, Any]]
    geophysical_lines: list[dict[str, Any]]
    field_points: list[dict[str, Any]]
    input_hashes: dict[str, str]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest()


def _reproject_to_grid(
    src_path: Path,
    dst_crs: str,
    dst_transform: Affine,
    dst_width: int,
    dst_height: int,
    band_count: int,
    resampling: Resampling = Resampling.bilinear,
) -> np.ndarray:
    with rasterio.open(src_path) as src:
        out = np.zeros((band_count, dst_height, dst_width), dtype=np.float32)
        src_bands = min(src.count, band_count)
        for b in range(1, src_bands + 1):
            reproject(
                source=rasterio.band(src, b),
                destination=out[b - 1],
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=dst_transform,
                dst_crs=dst_crs,
                resampling=resampling,
            )
        if src_bands < band_count:
            for b in range(src_bands, band_count):
                out[b] = out[src_bands - 1]
    return np.nan_to_num(out, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)


def _load_geojson_utm(path: Path, to_utm: Transformer) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    features: list[dict[str, Any]] = []
    for feat in raw.get("features", []):
        geom_raw = feat.get("geometry")
        if not geom_raw:
            continue
        geom_ll = shape(geom_raw)
        geom_utm = shapely_transform(to_utm.transform, geom_ll)
        features.append(
            {
                "properties": dict(feat.get("properties", {})),
                "geometry_ll": geom_ll,
                "geometry_utm": geom_utm,
            }
        )
    return features


def run_stage_01_integration(
    data_dir: Path,
    target_crs: str = "EPSG:32642",
    pixel_size_m: float = 250.0,
) -> IntegratedWorkspace:
    """Reproject all multi-sensor rasters & vectors to a common UTM grid with SHA-256 provenance."""
    dem_path = data_dir / "dem.tif"
    opt_path = data_dir / "optical.tif"
    sar_path = data_dir / "sar.tif"
    cloud_path = data_dir / "cloud_mask.tif"
    deform_path = data_dir / "deformation_proxy.tif"

    with rasterio.open(dem_path) as src:
        if str(src.crs) == target_crs and abs(src.transform.a - pixel_size_m) < 1e-3:
            dst_transform = src.transform
            dst_width = src.width
            dst_height = src.height
        else:
            dst_transform, dst_width, dst_height = calculate_default_transform(
                src.crs, target_crs, src.width, src.height, *src.bounds, resolution=pixel_size_m
            )

    minx = dst_transform.c
    maxy = dst_transform.f
    maxx = minx + dst_width * dst_transform.a
    miny = maxy + dst_height * dst_transform.e

    dem = _reproject_to_grid(dem_path, target_crs, dst_transform, dst_width, dst_height, 1)[0]
    optical = _reproject_to_grid(opt_path, target_crs, dst_transform, dst_width, dst_height, 4)
    sar = _reproject_to_grid(sar_path, target_crs, dst_transform, dst_width, dst_height, 2)

    if cloud_path.exists():
        cloud_mask = _reproject_to_grid(cloud_path, target_crs, dst_transform, dst_width, dst_height, 1)[0]
    else:
        cloud_mask = np.zeros((dst_height, dst_width), dtype=np.float32)

    if deform_path.exists():
        deform_arr = _reproject_to_grid(deform_path, target_crs, dst_transform, dst_width, dst_height, 2)
        deformation_vel = deform_arr[0]
        coherence = np.clip(deform_arr[1], 0.0, 1.0)
    else:
        deformation_vel = np.zeros((dst_height, dst_width), dtype=np.float32)
        coherence = np.full((dst_height, dst_width), 0.7, dtype=np.float32)

    to_utm = Transformer.from_crs("EPSG:4326", target_crs, always_xy=True)
    to_ll = Transformer.from_crs(target_crs, "EPSG:4326", always_xy=True)

    west, south = to_ll.transform(minx, miny)
    east, north = to_ll.transform(maxx, maxy)

    tracked_files = sorted(
        [p for p in data_dir.iterdir() if p.is_file() and p.suffix.lower() in {".tif", ".geojson", ".json"}]
    )
    input_hashes = {p.name: _sha256_file(p) for p in tracked_files}

    return IntegratedWorkspace(
        crs=target_crs,
        transform=from_origin(minx, maxy, abs(dst_transform.a), abs(dst_transform.e)),
        pixel_size_m=float(abs(dst_transform.a)),
        width=int(dst_width),
        height=int(dst_height),
        bounds_utm=(float(minx), float(miny), float(maxx), float(maxy)),
        bounds_lonlat=[float(west), float(south), float(east), float(north)],
        dem=dem,
        optical=optical,
        sar=sar,
        cloud_mask=cloud_mask,
        deformation_vel=deformation_vel,
        coherence=coherence,
        reference_faults=_load_geojson_utm(data_dir / "reference_faults.geojson", to_utm),
        anthropogenic=_load_geojson_utm(data_dir / "anthropogenic.geojson", to_utm),
        earthquakes=_load_geojson_utm(data_dir / "earthquakes.geojson", to_utm),
        geophysical_lines=_load_geojson_utm(data_dir / "geophysical_lines.geojson", to_utm),
        field_points=_load_geojson_utm(data_dir / "field_points.geojson", to_utm),
        input_hashes=input_hashes,
    )
