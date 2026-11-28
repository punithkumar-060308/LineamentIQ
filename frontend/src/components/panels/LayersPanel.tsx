import React from "react";
import { Eye, EyeOff, Layers } from "lucide-react";
import { api } from "../../api/client";
import { useAppStore } from "../../store/useAppStore";
import type { RasterLayerKey } from "../../types";

const RASTER_OPTIONS: { key: RasterLayerKey; label: string; desc: string }[] = [
  { key: "hillshade", label: "8-Azimuth Hillshade", desc: "Multi-directional DEM illumination" },
  { key: "slope_tpi", label: "Slope & TPI", desc: "Scarp gradient & topographic position" },
  { key: "optical_rgb", label: "Optical True Color", desc: "Attenuated by cloud mask" },
  { key: "optical_pca", label: "Optical SVD PCA", desc: "Lithological & tonal contrast" },
  { key: "sar_vv", label: "Sentinel-1 SAR VV", desc: "Sees through clouds & dense scrub" },
  { key: "deformation", label: "InSAR Proxy Gradient", desc: "LOS velocity gradient indicator" },
  { key: "none", label: "Base Graticule Only", desc: "Minimal vector backdrop" },
];

export const LayersPanel: React.FC = () => {
  const {
    rasterLayer,
    setRasterLayer,
    showReferenceFaults,
    showAnthropogenic,
    showBlindSpots,
    showEarthquakes,
    showGeophysical,
    toggleLayerFlag,
    activeRun,
    showToast,
  } = useAppStore();

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await api.uploadDatasetFile(file, `Uploaded: ${file.name}`);
      showToast(`Uploaded ${res.detected_kind} -> dataset ${res.dataset_id}`, "success");
      await useAppStore.getState().bootstrap();
    } catch (err) {
      showToast(`Upload failed: ${String(err)}`, "error");
    }
  };

  return (
    <div className="space-y-4 text-xs">
      <div>
        <h3 className="font-display font-semibold text-slate-100 flex items-center gap-2 mb-2">
          <Layers className="w-4 h-4 text-teal-400" />
          Raster Base Stream
        </h3>
        <div className="space-y-1.5">
          {RASTER_OPTIONS.map((opt) => (
            <button
              key={opt.key}
              onClick={() => setRasterLayer(opt.key)}
              className={`w-full text-left rounded-xl px-3 py-2 border transition ${
                rasterLayer === opt.key
                  ? "bg-teal-500/20 border-teal-400/60 text-white"
                  : "bg-slate-950/50 border-slate-800 text-slate-300 hover:border-slate-700"
              }`}
            >
              <div className="font-medium">{opt.label}</div>
              <div className="text-[10px] text-slate-400">{opt.desc}</div>
            </button>
          ))}
        </div>
      </div>

      <div>
        <h3 className="font-display font-semibold text-slate-100 mb-2">Vector Overlays</h3>
        <div className="space-y-1.5">
          {[
            { key: "showBlindSpots" as const, label: "Satellite Blind Spots (Amber)", val: showBlindSpots },
            { key: "showEarthquakes" as const, label: "Catalog Earthquakes (1985–2026)", val: showEarthquakes },
            { key: "showReferenceFaults" as const, label: "Reference Faults (Dashed)", val: showReferenceFaults },
            { key: "showAnthropogenic" as const, label: "OSM Roads / Canals / Grids", val: showAnthropogenic },
            { key: "showGeophysical" as const, label: "Geophysical Survey Lines", val: showGeophysical },
          ].map((row) => (
            <button
              key={row.key}
              onClick={() => toggleLayerFlag(row.key)}
              className="w-full flex items-center justify-between rounded-xl px-3 py-2 bg-slate-950/50 border border-slate-800 hover:border-slate-700 text-slate-200"
            >
              <span>{row.label}</span>
              {row.val ? <Eye className="w-3.5 h-3.5 text-teal-400" /> : <EyeOff className="w-3.5 h-3.5 text-slate-500" />}
            </button>
          ))}
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-3">
        <div className="font-semibold text-slate-200 mb-1">Upload Custom Layer</div>
        <p className="text-[11px] text-slate-400 mb-2">
          Supports GeoTIFF (.tif), GeoJSON, zipped Shapefile (.zip), or CSV points.
        </p>
        <input
          type="file"
          accept=".tif,.tiff,.geojson,.json,.zip,.csv"
          onChange={handleUpload}
          className="block w-full text-[11px] text-slate-300 file:mr-2 file:rounded-lg file:border-0 file:bg-teal-500/20 file:px-2.5 file:py-1 file:text-teal-300 hover:file:bg-teal-500/30 cursor-pointer"
        />
      </div>

      {activeRun && (
        <div className="rounded-xl border border-slate-800 bg-slate-950/40 p-3 text-[11px] font-mono text-slate-400">
          <div>Code v{activeRun.code_version} • Seed {activeRun.seed}</div>
          <div className="mt-1 truncate">Bounds: {activeRun.raster_bounds.map((n) => n.toFixed(2)).join(", ")}</div>
        </div>
      )}
    </div>
  );
};
