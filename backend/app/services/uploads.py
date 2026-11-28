"""Data upload handler supporting GeoTIFF, GeoJSON, zipped Shapefile, and CSV points."""

from __future__ import annotations

import csv
import io
import json
import shutil
import uuid
import zipfile
from pathlib import Path
from typing import Any

import rasterio
import shapefile
from pyproj import Transformer
from sqlalchemy.orm import Session

from app.config import DATA_DIR, DEFAULT_KACHCHH_BBOX, DEFAULT_TARGET_CRS
from app.models import Dataset, InfrastructureSite
from app.synthetic.kachchh_generator import generate_synthetic_kachchh_dataset


def handle_file_upload(
    db: Session,
    *,
    filename: str,
    content: bytes,
    dataset_name: str,
    layer_role: str = "auto",
) -> dict[str, Any]:
    """Ingest GeoTIFF, GeoJSON, zipped Shapefile, or CSV points into a runnable dataset workspace."""
    ds_id = f"ds-up-{uuid.uuid4().hex[:8]}"
    ds_dir = DATA_DIR / "datasets" / ds_id
    ds_dir.mkdir(parents=True, exist_ok=True)

    # Seed baseline compatible layers so any single uploaded file can still run end-to-end
    meta = generate_synthetic_kachchh_dataset(ds_dir, seed=42)

    lower = filename.lower()
    raw_dir = ds_dir / "uploaded_raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    saved_path = raw_dir / Path(filename).name
    saved_path.write_bytes(content)

    detected_kind = "unknown"
    feature_count = 0

    if lower.endswith((".tif", ".tiff")):
        with rasterio.open(saved_path) as src:
            detected_kind = f"geotiff ({src.count} bands, {src.width}x{src.height})"
            if src.count == 1 or layer_role == "dem":
                shutil.copy2(saved_path, ds_dir / "dem.tif")
            elif src.count >= 4 or layer_role == "optical":
                shutil.copy2(saved_path, ds_dir / "optical.tif")
            elif src.count == 2 or layer_role == "sar":
                shutil.copy2(saved_path, ds_dir / "sar.tif")
            if src.crs and src.bounds:
                to_ll = Transformer.from_crs(src.crs, "EPSG:4326", always_xy=True)
                w, s = to_ll.transform(src.bounds.left, src.bounds.bottom)
                e, n = to_ll.transform(src.bounds.right, src.bounds.top)
                meta["bbox"] = [round(w, 4), round(s, 4), round(e, 4), round(n, 4)]

    elif lower.endswith((".geojson", ".json")):
        geojson = json.loads(content.decode("utf-8"))
        feats = geojson.get("features", [])
        feature_count = len(feats)
        detected_kind = f"geojson ({feature_count} features)"
        geom_type = feats[0]["geometry"]["type"] if feats else ""
        if layer_role == "earthquakes" or ("Point" in geom_type and any("magnitude" in f.get("properties", {}) for f in feats)):
            (ds_dir / "earthquakes.geojson").write_text(json.dumps(geojson, indent=2), encoding="utf-8")
        elif layer_role == "field_points" or "Point" in geom_type:
            (ds_dir / "field_points.geojson").write_text(json.dumps(geojson, indent=2), encoding="utf-8")
        else:
            (ds_dir / "reference_faults.geojson").write_text(json.dumps(geojson, indent=2), encoding="utf-8")

    elif lower.endswith(".zip"):
        extract_dir = raw_dir / "shp"
        extract_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            zf.extractall(extract_dir)
        shp_files = list(extract_dir.rglob("*.shp"))
        if not shp_files:
            raise ValueError("Uploaded zip does not contain a .shp file")
        with shapefile.Reader(str(shp_files[0])) as sf:
            geo = sf.__geo_interface__
        feats = geo.get("features", [])
        feature_count = len(feats)
        detected_kind = f"shapefile ({feature_count} features)"
        all_pts = bool(feats) and all("Point" in f["geometry"]["type"] for f in feats)
        out_name = "field_points.geojson" if all_pts else "reference_faults.geojson"
        (ds_dir / out_name).write_text(
            json.dumps({"type": "FeatureCollection", "features": feats}, indent=2),
            encoding="utf-8",
        )

    elif lower.endswith(".csv"):
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        pts: list[dict[str, Any]] = []
        for idx, row in enumerate(reader):
            lat = float(row.get("lat") or row.get("latitude") or row.get("LAT") or 0.0)
            lon = float(row.get("lon") or row.get("longitude") or row.get("lng") or row.get("LON") or 0.0)
            if not lat or not lon:
                continue
            pts.append(
                {
                    "type": "Feature",
                    "properties": {"id": row.get("id", f"CSV-{idx+1}"), **{k: v for k, v in row.items() if k not in ("lat", "lon")}},
                    "geometry": {"type": "Point", "coordinates": [lon, lat]},
                }
            )
        feature_count = len(pts)
        detected_kind = f"csv_points ({feature_count} points)"
        target_name = "earthquakes.geojson" if any("magnitude" in p["properties"] for p in pts) else "field_points.geojson"
        (ds_dir / target_name).write_text(
            json.dumps({"type": "FeatureCollection", "features": pts}, indent=2),
            encoding="utf-8",
        )
    else:
        raise ValueError(f"Unsupported upload format: {filename}")

    ds = Dataset(
        id=ds_id,
        name=dataset_name or f"Uploaded: {filename}",
        region="Custom AOI",
        source_mode="uploaded",
        fallback_reason=None,
        bbox_json=meta.get("bbox", DEFAULT_KACHCHH_BBOX),
        target_crs=DEFAULT_TARGET_CRS,
        pixel_size_m=meta.get("pixel_size_m", 250.0),
        data_dir=str(ds_dir),
        file_hashes_json=meta.get("file_hashes", {}),
        metadata_json={"uploaded_file": filename, "detected_kind": detected_kind, "feature_count": feature_count},
    )
    db.add(ds)
    for s in meta.get("sites", []):
        db.add(
            InfrastructureSite(
                id=f"{ds_id}-{s['id']}",
                dataset_id=ds_id,
                name=s["name"],
                category=s["category"],
                lat=float(s["lat"]),
                lon=float(s["lon"]),
                importance_tier=s["importance_tier"],
            )
        )
    db.commit()
    db.refresh(ds)
    return {
        "dataset_id": ds.id,
        "name": ds.name,
        "detected_kind": detected_kind,
        "feature_count": feature_count,
    }
