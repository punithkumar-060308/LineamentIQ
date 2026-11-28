"""Deterministic synthetic Kachchh Basin dataset generator (ground truth + multi-sensor rasters).

Generates:
- dem.tif (float32 UTM 42N 250m grid, with fault scarps and deflected drainage channels)
- optical.tif (4-band Blue, Green, Red, NIR float32 reflectance, with cloud attenuation & scrub NDVI)
- sar.tif (2-band VV, VH backscatter dB float32, penetrating clouds and vegetation)
- cloud_mask.tif (float32 0..1)
- deformation_proxy.tif (2-band LOS velocity gradient mm/yr + coherence)
- reference_faults.geojson (6 tectonic faults, including 1 concealed Banni fault)
- anthropogenic.geojson (4 non-geological lineaments: road, canal, field boundary, embankment)
- earthquakes.geojson (180 seeded events 1985-2026)
- geophysical_lines.geojson (4 seismic/ERT profiles)
- field_points.geojson (12 paleoseismic trench & outcrop observations)
- sites.json (3 critical-infrastructure sites in Kachchh)
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.transform import from_origin
from scipy.ndimage import gaussian_filter
from shapely.geometry import LineString, Point, mapping
from shapely.ops import transform as shapely_transform

from app.config import DEFAULT_KACHCHH_BBOX, DEFAULT_PIXEL_SIZE_M, DEFAULT_TARGET_CRS


@dataclass(frozen=True)
class SyntheticFaultSpec:
    name: str
    code: str
    coords_lonlat: list[tuple[float, float]]
    scarp_m: float
    optical_contrast: float
    sar_contrast_db: float
    deform_mm_yr: float
    eq_count: int
    concealed: bool = False
    activity_hint: str = "likely_active"


SYNTHETIC_FAULTS: list[SyntheticFaultSpec] = [
    SyntheticFaultSpec(
        name="Kachchh Mainland Fault (KMF)",
        code="REF-KMF",
        coords_lonlat=[(69.46, 23.39), (69.78, 23.35), (70.14, 23.30)],
        scarp_m=68.0,
        optical_contrast=0.14,
        sar_contrast_db=4.4,
        deform_mm_yr=3.4,
        eq_count=34,
        activity_hint="likely_active",
    ),
    SyntheticFaultSpec(
        name="Katrol Hill Fault (KHF)",
        code="REF-KHF",
        coords_lonlat=[(69.50, 23.17), (69.77, 23.16), (70.03, 23.14)],
        scarp_m=52.0,
        optical_contrast=0.12,
        sar_contrast_db=3.9,
        deform_mm_yr=2.6,
        eq_count=22,
        activity_hint="likely_active",
    ),
    SyntheticFaultSpec(
        name="South Wagad Fault Zone (SWF)",
        code="REF-SWF",
        coords_lonlat=[(70.06, 23.38), (70.24, 23.40), (70.41, 23.42)],
        scarp_m=36.0,
        optical_contrast=0.10,
        sar_contrast_db=4.2,
        deform_mm_yr=4.1,
        eq_count=38,
        activity_hint="likely_active",
    ),
    SyntheticFaultSpec(
        name="Vigodi–Gora Dungar Fault",
        code="REF-VGD",
        coords_lonlat=[(69.39, 23.54), (69.56, 23.47), (69.71, 23.41)],
        scarp_m=42.0,
        optical_contrast=0.11,
        sar_contrast_db=3.6,
        deform_mm_yr=2.1,
        eq_count=16,
        activity_hint="possibly_active",
    ),
    SyntheticFaultSpec(
        name="Banni Concealed Basement Fault",
        code="REF-BCF",
        coords_lonlat=[(69.56, 23.57), (69.78, 23.55), (70.00, 23.53)],
        scarp_m=1.4,
        optical_contrast=0.015,
        sar_contrast_db=4.3,
        deform_mm_yr=2.8,
        eq_count=18,
        concealed=True,
        activity_hint="possibly_active",
    ),
    SyntheticFaultSpec(
        name="Anjar–Rapar Transverse Lineament",
        code="REF-ART",
        coords_lonlat=[(69.96, 23.10), (70.10, 23.21), (70.23, 23.31)],
        scarp_m=33.0,
        optical_contrast=0.10,
        sar_contrast_db=3.5,
        deform_mm_yr=2.2,
        eq_count=15,
        activity_hint="possibly_active",
    ),
]


ANTHROPOGENIC_SPECS: list[dict[str, Any]] = [
    {
        "name": "NH-27 Highway Corridor",
        "feature_type": "road",
        "reason_code": "ROAD_CORRIDOR_NH27",
        "coords_lonlat": [(69.62, 23.23), (70.38, 23.31)],
    },
    {
        "name": "Kachchh Branch Canal",
        "feature_type": "canal",
        "reason_code": "CANAL_EMBANKMENT",
        "coords_lonlat": [(69.85, 23.08), (70.35, 23.22)],
    },
    {
        "name": "Nakhatrana Rectilinear Field Grid",
        "feature_type": "field_boundary",
        "reason_code": "FIELD_BOUNDARY_GRID",
        "coords_lonlat": [(69.40, 23.25), (69.60, 23.25)],
    },
    {
        "name": "Northern Salt-Pan Embankment",
        "feature_type": "embankment",
        "reason_code": "SALT_PAN_BUND",
        "coords_lonlat": [(69.44, 23.67), (69.76, 23.67)],
    },
]


DEFAULT_SITES: list[dict[str, Any]] = [
    {
        "id": "site-khavda-substation",
        "name": "Khavda Renewable Energy Substation",
        "category": "Energy Grid Hub",
        "lat": 23.595,
        "lon": 69.740,
        "importance_tier": "Critical",
    },
    {
        "id": "site-bhuj-hospital",
        "name": "Bhuj Regional Civil Hospital",
        "category": "Emergency Medical",
        "lat": 23.252,
        "lon": 69.667,
        "importance_tier": "Critical",
    },
    {
        "id": "site-bhachau-water",
        "name": "Bhachau Water & Industrial Corridor",
        "category": "Water & Lifeline",
        "lat": 23.298,
        "lon": 70.342,
        "importance_tier": "High",
    },
]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest()


def _signed_distance_and_tangent(
    line_utm: LineString, xx: np.ndarray, yy: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute signed perpendicular distance (m), absolute distance, and fault-tip taper."""
    coords = list(line_utm.coords)
    min_abs = np.full(xx.shape, np.inf, dtype=np.float32)
    signed = np.zeros(xx.shape, dtype=np.float32)
    end_excess = np.full(xx.shape, np.inf, dtype=np.float32)

    for i in range(len(coords) - 1):
        x0, y0 = coords[i]
        x1, y1 = coords[i + 1]
        dx = x1 - x0
        dy = y1 - y0
        seg_len2 = dx * dx + dy * dy
        if seg_len2 < 1e-6:
            continue
        seg_len = float(np.sqrt(seg_len2))
        ux, uy = dx / seg_len, dy / seg_len
        nx, ny = -uy, ux

        rx = xx - x0
        ry = yy - y0
        proj = rx * ux + ry * uy
        clamped = np.clip(proj, 0.0, seg_len)
        cx = x0 + clamped * ux
        cy = y0 + clamped * uy
        dist = np.hypot(xx - cx, yy - cy).astype(np.float32)
        sdist = (rx * nx + ry * ny).astype(np.float32)
        excess = np.maximum(0.0, np.maximum(-proj, proj - seg_len)).astype(np.float32)

        better = dist < min_abs
        min_abs = np.where(better, dist, min_abs)
        signed = np.where(better, sdist, signed)
        end_excess = np.where(better, excess, end_excess)

    tip_taper = np.exp(-((end_excess / 1800.0) ** 2)).astype(np.float32)
    return signed, min_abs, tip_taper


def _write_geojson(path: Path, features: list[dict[str, Any]]) -> None:
    payload = {"type": "FeatureCollection", "features": features}
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def generate_synthetic_kachchh_dataset(
    output_dir: Path,
    bbox: list[float] | None = None,
    pixel_size_m: float = DEFAULT_PIXEL_SIZE_M,
    target_crs: str = DEFAULT_TARGET_CRS,
    seed: int = 42,
) -> dict[str, Any]:
    """Create a complete multi-sensor synthetic Kachchh dataset in `output_dir`."""
    output_dir.mkdir(parents=True, exist_ok=True)
    bbox = bbox or list(DEFAULT_KACHCHH_BBOX)
    rng = np.random.default_rng(seed)

    to_utm = Transformer.from_crs("EPSG:4326", target_crs, always_xy=True)
    to_ll = Transformer.from_crs(target_crs, "EPSG:4326", always_xy=True)

    minx, miny = to_utm.transform(bbox[0], bbox[1])
    maxx, maxy = to_utm.transform(bbox[2], bbox[3])

    width = max(160, int(round((maxx - minx) / pixel_size_m)))
    height = max(120, int(round((maxy - miny) / pixel_size_m)))
    transform = from_origin(minx, maxy, pixel_size_m, pixel_size_m)

    cols = np.arange(width, dtype=np.float32)
    rows = np.arange(height, dtype=np.float32)
    cc, rr = np.meshgrid(cols, rows)
    xx = (minx + (cc + 0.5) * pixel_size_m).astype(np.float32)
    yy = (maxy - (rr + 0.5) * pixel_size_m).astype(np.float32)

    # Normalize coordinates 0..1 across AOI
    xn = (xx - minx) / max(1.0, (maxx - minx))
    yn = (yy - miny) / max(1.0, (maxy - miny))

    # 1. Regional topographic base: upland central/southern Kachchh hills grading into flat Banni & Rann north
    base_relief = (
        62.0 * np.exp(-((yn - 0.34) ** 2) / 0.085)
        + 26.0 * np.sin(xn * 5.2) * np.cos(yn * 4.4) * np.clip(1.0 - yn * 1.15, 0.0, 1.0)
        + 12.0 * np.exp(-((xn - 0.72) ** 2 + (yn - 0.52) ** 2) / 0.04)
    ).astype(np.float32)
    micro_noise = gaussian_filter(rng.normal(0.0, 4.5, size=(height, width)).astype(np.float32), sigma=1.8)
    dem = np.clip(base_relief + micro_noise + 18.0, 1.5, 420.0).astype(np.float32)

    # Flatten Great Rann salt flat in the far north (yn > 0.78) and Banni plains (0.64 < yn < 0.80)
    flat_mask = np.clip((yn - 0.64) / 0.16, 0.0, 1.0)
    dem = dem * (1.0 - 0.90 * flat_mask) + 6.0 * flat_mask

    # Initialize optical (Blue, Green, Red, NIR), SAR (VV, VH dB), cloud mask, deformation proxy
    red = (0.24 + 0.05 * np.sin(xn * 7.0 + yn * 3.0) - 0.06 * yn).astype(np.float32)
    green = (0.21 + 0.04 * np.cos(xn * 6.0 - yn * 4.0) - 0.04 * yn).astype(np.float32)
    blue = (0.16 + 0.03 * np.sin(xn * 4.5 + yn * 5.0)).astype(np.float32)
    nir = (0.31 + 0.04 * np.cos(xn * 5.0 + yn * 6.0)).astype(np.float32)

    sar_vv = (-11.5 + 1.1 * np.sin(xn * 6.0) + rng.normal(0.0, 0.35, size=(height, width))).astype(np.float32)
    sar_vh = (-17.5 + 0.9 * np.cos(yn * 5.5) + rng.normal(0.0, 0.35, size=(height, width))).astype(np.float32)

    deform_vel = rng.normal(0.0, 0.25, size=(height, width)).astype(np.float32)
    coherence = np.clip(0.84 - 0.12 * flat_mask + rng.normal(0.0, 0.04, size=(height, width)), 0.25, 0.96).astype(np.float32)

    # Cloud patch over SE Wagad (covers eastern half of SWF & parts of SE basin)
    cloud_dist2 = ((xn - 0.82) / 0.14) ** 2 + ((yn - 0.49) / 0.15) ** 2
    cloud_mask = np.clip(0.82 * np.exp(-cloud_dist2), 0.0, 0.92).astype(np.float32)

    # Dense Prosopis juliflora vegetated zone over Banni Concealed Fault (conceals optical/DEM)
    banni_veg_patch = np.exp(-(((xn - 0.41) / 0.26) ** 2 + ((yn - 0.72) / 0.095) ** 2)).astype(np.float32)
    nir += 0.26 * banni_veg_patch
    red -= 0.11 * banni_veg_patch
    coherence = np.clip(coherence - 0.24 * banni_veg_patch, 0.22, 0.96)

    # Carve N-flowing ephemeral meandering streams across KMF and KHF with fault offsets
    stream_centers_x = [0.22, 0.45, 0.67]
    stream_mask = np.zeros((height, width), dtype=np.float32)
    for idx_s, sx0 in enumerate(stream_centers_x):
        # Right-lateral step across KMF (~yn=0.45) and KHF (~yn=0.16)
        kmf_step = 0.018 * (yn > 0.44).astype(np.float32)
        khf_step = 0.013 * (yn > 0.16).astype(np.float32)
        meander = 0.025 * np.sin(yn * 22.0 + idx_s * 1.7)
        s_dist = np.abs(xn - (sx0 + kmf_step + khf_step + meander))
        ch = np.exp(-((s_dist / 0.0045) ** 2)).astype(np.float32)
        stream_mask = np.maximum(stream_mask, ch)
    dem -= 5.0 * stream_mask
    nir += 0.03 * stream_mask
    sar_vv -= 0.5 * stream_mask

    ref_features: list[dict[str, Any]] = []
    eq_features: list[dict[str, Any]] = []
    geoph_features: list[dict[str, Any]] = []
    field_features: list[dict[str, Any]] = []

    # 2. Imprint 6 ground-truth faults across DEM, Optical, SAR, Deformation, Seismicity
    for f_idx, spec in enumerate(SYNTHETIC_FAULTS):
        line_ll = LineString(spec.coords_lonlat)
        line_utm = shapely_transform(to_utm.transform, line_ll)
        sdist, abs_dist, tip_taper = _signed_distance_and_tangent(line_utm, xx, yy)

        # Smooth scarp step (tanh transition ~340m) with smooth Gaussian cross-strike & tip taper (no artificial cliff halos)
        step = 0.5 * (1.0 + np.tanh(sdist / 340.0))
        gauss_ridge = np.exp(-((abs_dist / 320.0) ** 2))
        envelope = tip_taper * np.exp(-((abs_dist / 5500.0) ** 2))

        if not spec.concealed:
            dem += (spec.scarp_m * (step - 0.5) * envelope + 0.18 * spec.scarp_m * gauss_ridge * tip_taper).astype(np.float32)
            red += (spec.optical_contrast * (step - 0.5) * envelope - 0.055 * gauss_ridge * tip_taper).astype(np.float32)
            green += (0.75 * spec.optical_contrast * (step - 0.5) * envelope - 0.045 * gauss_ridge * tip_taper).astype(np.float32)
            nir += (0.55 * spec.optical_contrast * (step - 0.5) * envelope).astype(np.float32)
        else:
            # Concealed fault: minimal surface DEM/Optical signature, strong SAR moisture/dielectric lineament
            dem += (spec.scarp_m * (step - 0.5) * tip_taper * np.exp(-((abs_dist / 3500.0) ** 2))).astype(np.float32)
            red += (spec.optical_contrast * (step - 0.5) * tip_taper * np.exp(-((abs_dist / 2500.0) ** 2))).astype(np.float32)

        # SAR sees both surface scarps AND soil-moisture / subsurface roughness under Banni vegetation & clouds
        sar_vv += (spec.sar_contrast_db * gauss_ridge * tip_taper - 0.35 * spec.sar_contrast_db * (step - 0.5) * envelope).astype(np.float32)
        sar_vh += (0.85 * spec.sar_contrast_db * gauss_ridge * tip_taper).astype(np.float32)

        # Deformation velocity step across active fault
        deform_vel += (spec.deform_mm_yr * (step - 0.5) * tip_taper * np.exp(-((abs_dist / 6000.0) ** 2))).astype(np.float32)

        # Reference fault GeoJSON
        coords_ll = list(line_ll.coords)
        ref_features.append(
            {
                "type": "Feature",
                "properties": {
                    "code": spec.code,
                    "name": spec.name,
                    "concealed": spec.concealed,
                    "activity_hint": spec.activity_hint,
                    "length_km": round(line_utm.length / 1000.0, 2),
                },
                "geometry": mapping(line_ll),
            }
        )

        # Seeded catalog earthquakes clustered along fault strike
        p0 = np.array(line_utm.coords[0])
        p_last = np.array(line_utm.coords[-1])
        strike_rad = np.arctan2(p_last[0] - p0[0], p_last[1] - p0[1])
        strike_deg = float((np.degrees(strike_rad)) % 180.0)

        for e_idx in range(spec.eq_count):
            frac = float(rng.uniform(0.05, 0.95))
            pt_on = line_utm.interpolate(frac, normalized=True)
            perp_off = float(rng.normal(0.0, 1850.0))
            nx_u, ny_u = -np.cos(strike_rad), np.sin(strike_rad)
            ex = pt_on.x + perp_off * nx_u
            ey = pt_on.y + perp_off * ny_u
            elon, elat = to_ll.transform(ex, ey)
            year = int(rng.choice(np.concatenate([np.arange(1985, 2001), np.repeat(2001, 6), np.arange(2002, 2027)])))
            month = int(rng.integers(1, 13))
            day = int(rng.integers(1, 28))
            mag = float(np.round(np.clip(rng.normal(3.6 if year != 2001 else 4.9, 0.85), 2.1, 7.6 if (f_idx == 2 and e_idx == 0) else 5.8), 1))
            eq_features.append(
                {
                    "type": "Feature",
                    "properties": {
                        "id": f"EQ-{spec.code}-{e_idx:03d}",
                        "year": year,
                        "timestamp": f"{year:04d}-{month:02d}-{day:02d}T{int(rng.integers(0,24)):02d}:15:00Z",
                        "magnitude": mag,
                        "depth_km": round(float(rng.uniform(4.0, 26.0)), 1),
                        "strike_proxy_deg": round((strike_deg + float(rng.normal(0.0, 6.0))) % 180.0, 1),
                        "source_fault": spec.code,
                    },
                    "geometry": {"type": "Point", "coordinates": [round(float(elon), 5), round(float(elat), 5)]},
                }
            )

        # Add 2 field verification points per fault
        for fp_i, t_frac in enumerate([0.28, 0.72]):
            pt_on = line_utm.interpolate(t_frac, normalized=True)
            flon, flat = to_ll.transform(pt_on.x, pt_on.y)
            field_features.append(
                {
                    "type": "Feature",
                    "properties": {
                        "id": f"FP-{spec.code}-{fp_i+1}",
                        "fault_code": spec.code,
                        "observation": "Scarp trench & slickenside strike check" if not spec.concealed else "Micro-gravimetry & borehole log",
                        "verified": True,
                    },
                    "geometry": {"type": "Point", "coordinates": [round(float(flon), 5), round(float(flat), 5)]},
                }
            )

    # Background scattered regional earthquakes
    for bg_i in range(37):
        bx = float(rng.uniform(minx + 5000.0, maxx - 5000.0))
        by = float(rng.uniform(miny + 5000.0, maxy - 5000.0))
        blon, blat = to_ll.transform(bx, by)
        year = int(rng.integers(1985, 2027))
        eq_features.append(
            {
                "type": "Feature",
                "properties": {
                    "id": f"EQ-BG-{bg_i:03d}",
                    "year": year,
                    "timestamp": f"{year:04d}-06-15T08:00:00Z",
                    "magnitude": round(float(rng.uniform(2.0, 3.7)), 1),
                    "depth_km": round(float(rng.uniform(8.0, 32.0)), 1),
                    "strike_proxy_deg": round(float(rng.uniform(0.0, 180.0)), 1),
                    "source_fault": "background",
                },
                "geometry": {"type": "Point", "coordinates": [round(float(blon), 5), round(float(blat), 5)]},
            }
        )

    # 3. Imprint 4 anthropogenic linear features (roads, canals, field grid, salt-pan dike)
    anthro_features: list[dict[str, Any]] = []
    for a_idx, aspec in enumerate(ANTHROPOGENIC_SPECS):
        aline_ll = LineString(aspec["coords_lonlat"])
        aline_utm = shapely_transform(to_utm.transform, aline_ll)
        _, abs_d, anthro_taper = _signed_distance_and_tangent(aline_utm, xx, yy)
        sharp_band = (np.exp(-((abs_d / 240.0) ** 2)) * anthro_taper).astype(np.float32)

        # Sharp optical/SAR edge + subtle embankment in DEM so the detector picks them up AND stage 7 flags them!
        if aspec["feature_type"] in ("road", "embankment"):
            red += 0.16 * sharp_band
            green += 0.15 * sharp_band
            blue += 0.14 * sharp_band
            sar_vv += 4.0 * sharp_band
            dem += 3.5 * sharp_band
        elif aspec["feature_type"] == "canal":
            blue += 0.08 * sharp_band
            nir -= 0.14 * sharp_band
            sar_vv -= 4.2 * sharp_band
            dem -= 3.0 * sharp_band
        else:
            nir += 0.13 * sharp_band
            red -= 0.06 * sharp_band
            sar_vv += 2.4 * sharp_band

        anthro_features.append(
            {
                "type": "Feature",
                "properties": {
                    "id": f"ANTH-{a_idx+1}",
                    "name": aspec["name"],
                    "feature_type": aspec["feature_type"],
                    "reason_code": aspec["reason_code"],
                },
                "geometry": mapping(aline_ll),
            }
        )

    # Geophysical survey transects crossing key structures
    geoph_specs = [
        ("GP-1 Bhuj-Banni Seismic Line", [(69.68, 23.12), (69.72, 23.62)]),
        ("GP-2 Wagad ERT Profile", [(70.18, 23.26), (70.25, 23.48)]),
        ("GP-3 Anjar GPR Transect", [(69.98, 23.15), (70.18, 23.36)]),
        ("GP-4 Vigodi Gravity Profile", [(69.42, 23.35), (69.68, 23.56)]),
    ]
    for g_name, g_coords in geoph_specs:
        geoph_features.append(
            {
                "type": "Feature",
                "properties": {"name": g_name, "method": "2D Seismic / ERT"},
                "geometry": mapping(LineString(g_coords)),
            }
        )

    # Apply cloud haze over optical bands (SAR remains completely unaffected!)
    optical_noise = rng.normal(0.0, 0.008, size=(4, height, width)).astype(np.float32)
    cloud_whiten = cloud_mask * 0.55
    red = np.clip(red * (1.0 - 0.72 * cloud_mask) + cloud_whiten + optical_noise[2], 0.02, 0.98)
    green = np.clip(green * (1.0 - 0.72 * cloud_mask) + cloud_whiten + optical_noise[1], 0.02, 0.98)
    blue = np.clip(blue * (1.0 - 0.72 * cloud_mask) + cloud_whiten + optical_noise[0], 0.02, 0.98)
    nir = np.clip(nir * (1.0 - 0.72 * cloud_mask) + cloud_whiten + optical_noise[3], 0.02, 0.98)

    # Write GeoTIFF rasters
    profile_base = {
        "driver": "GTiff",
        "height": height,
        "width": width,
        "crs": target_crs,
        "transform": transform,
        "dtype": "float32",
        "compress": "deflate",
    }

    dem_path = output_dir / "dem.tif"
    with rasterio.open(dem_path, "w", count=1, **profile_base) as dst:
        dst.write(dem, 1)

    opt_path = output_dir / "optical.tif"
    with rasterio.open(opt_path, "w", count=4, **profile_base) as dst:
        dst.write(np.stack([blue, green, red, nir], axis=0))

    sar_path = output_dir / "sar.tif"
    with rasterio.open(sar_path, "w", count=2, **profile_base) as dst:
        dst.write(np.stack([sar_vv, sar_vh], axis=0))

    cloud_path = output_dir / "cloud_mask.tif"
    with rasterio.open(cloud_path, "w", count=1, **profile_base) as dst:
        dst.write(cloud_mask, 1)

    deform_path = output_dir / "deformation_proxy.tif"
    with rasterio.open(deform_path, "w", count=2, **profile_base) as dst:
        dst.write(np.stack([deform_vel, coherence], axis=0))

    # Write GeoJSON & metadata files
    ref_path = output_dir / "reference_faults.geojson"
    _write_geojson(ref_path, ref_features)

    anthro_path = output_dir / "anthropogenic.geojson"
    _write_geojson(anthro_path, anthro_features)

    eq_path = output_dir / "earthquakes.geojson"
    _write_geojson(eq_path, eq_features)

    geoph_path = output_dir / "geophysical_lines.geojson"
    _write_geojson(geoph_path, geoph_features)

    field_path = output_dir / "field_points.geojson"
    _write_geojson(field_path, field_features)

    sites_path = output_dir / "sites.json"
    sites_path.write_text(json.dumps(DEFAULT_SITES, indent=2), encoding="utf-8")

    files = [
        dem_path,
        opt_path,
        sar_path,
        cloud_path,
        deform_path,
        ref_path,
        anthro_path,
        eq_path,
        geoph_path,
        field_path,
        sites_path,
    ]
    hashes = {p.name: _sha256_file(p) for p in files}

    return {
        "bbox": bbox,
        "target_crs": target_crs,
        "pixel_size_m": pixel_size_m,
        "width": width,
        "height": height,
        "seed": seed,
        "file_hashes": hashes,
        "sites": DEFAULT_SITES,
        "reference_fault_count": len(ref_features),
        "earthquake_count": len(eq_features),
    }
