"""Offline Mapbox Terrain-RGB tile renderer from local DEM GeoTIFF for 3D MapLibre terrain."""

from __future__ import annotations

import io
import math
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer
from rasterio.transform import Affine
from rasterio.warp import Resampling, reproject


def _tile_bounds_mercator(z: int, x: int, y: int) -> tuple[float, float, float, float]:
    n = 2**z
    lon_w = x / n * 360.0 - 180.0
    lon_e = (x + 1) / n * 360.0 - 180.0
    lat_n = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    lat_s = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / n))))
    to_3857 = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
    minx, miny = to_3857.transform(lon_w, lat_s)
    maxx, maxy = to_3857.transform(lon_e, lat_n)
    return minx, miny, maxx, maxy


def render_terrain_rgb_tile(dem_path: Path, z: int, x: int, y: int, tile_size: int = 256) -> bytes:
    """Encode DEM elevations into Mapbox Terrain-RGB PNG bytes (elev = -10000 + (R*65536 + G*256 + B)*0.1)."""
    minx, miny, maxx, maxy = _tile_bounds_mercator(z, x, y)
    res_x = (maxx - minx) / tile_size
    res_y = (maxy - miny) / tile_size
    dst_transform = Affine(res_x, 0.0, minx, 0.0, -res_y, maxy)
    elev = np.zeros((tile_size, tile_size), dtype=np.float32)

    if dem_path.exists():
        with rasterio.open(dem_path) as src:
            reproject(
                source=rasterio.band(src, 1),
                destination=elev,
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=dst_transform,
                dst_crs="EPSG:3857",
                resampling=Resampling.bilinear,
            )
    elev = np.nan_to_num(elev, nan=0.0, posinf=500.0, neginf=0.0)
    encoded = np.clip(np.round((elev + 10000.0) * 10.0), 0, 16777215).astype(np.uint32)
    r = ((encoded >> 16) & 255).astype(np.uint8)
    g = ((encoded >> 8) & 255).astype(np.uint8)
    b = (encoded & 255).astype(np.uint8)
    rgb = np.stack([r, g, b], axis=-1)

    buf = io.BytesIO()
    Image.fromarray(rgb, mode="RGB").save(buf, format="PNG")
    return buf.getvalue()
