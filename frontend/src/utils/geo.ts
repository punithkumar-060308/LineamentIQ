import type { GeoJsonLineString } from "../types";

export function circlePolygonGeoJson(
  lon: number,
  lat: number,
  radiusKm: number,
  steps = 64
): [number, number][] {
  const coords: [number, number][] = [];
  const latRad = (lat * Math.PI) / 180;
  const dLat = radiusKm / 111.32;
  const dLon = radiusKm / (111.32 * Math.max(0.2, Math.cos(latRad)));
  for (let i = 0; i <= steps; i++) {
    const a = (i / steps) * 2 * Math.PI;
    coords.push([lon + dLon * Math.cos(a), lat + dLat * Math.sin(a)]);
  }
  return coords;
}

export function lineMidpoint(geom: GeoJsonLineString): [number, number] {
  const pts = geom.coordinates;
  if (!pts.length) return [69.8, 23.35];
  if (pts.length === 1) return pts[0];
  const midIdx = Math.floor(pts.length / 2);
  return pts[midIdx];
}

export function lineBounds(geom: GeoJsonLineString): [[number, number], [number, number]] {
  const xs = geom.coordinates.map((p) => p[0]);
  const ys = geom.coordinates.map((p) => p[1]);
  return [
    [Math.min(...xs) - 0.06, Math.min(...ys) - 0.06],
    [Math.max(...xs) + 0.06, Math.max(...ys) + 0.06],
  ];
}

export function buildOfflineBaseStyle(
  runId: string | null,
  bounds: [number, number, number, number] | null,
  rasterLayer: string,
  darkMode: boolean
): maplibregl.StyleSpecification {
  const bgColor = darkMode ? "#060b16" : "#f1f5f9";
  const gridColor = darkMode ? "rgba(148, 163, 184, 0.10)" : "rgba(71, 85, 105, 0.14)";
  const kachchhFill = darkMode ? "#0d1a30" : "#e2e8f0";

  // Build lightweight graticule GeoJSON offline so map always renders rich cartographic context without network
  const gridFeatures: GeoJSON.Feature[] = [];
  for (let lon = 69.0; lon <= 71.0; lon += 0.2) {
    gridFeatures.push({
      type: "Feature",
      properties: {},
      geometry: {
        type: "LineString",
        coordinates: [
          [lon, 22.7],
          [lon, 24.1],
        ],
      },
    });
  }
  for (let lat = 22.8; lat <= 24.0; lat += 0.2) {
    gridFeatures.push({
      type: "Feature",
      properties: {},
      geometry: {
        type: "LineString",
        coordinates: [
          [69.0, lat],
          [71.0, lat],
        ],
      },
    });
  }

  const sources: Record<string, maplibregl.SourceSpecification> = {
    graticule: {
      type: "geojson",
      data: { type: "FeatureCollection", features: gridFeatures },
    },
    basin_frame: {
      type: "geojson",
      data: {
        type: "FeatureCollection",
        features: [
          {
            type: "Feature",
            properties: {},
            geometry: {
              type: "Polygon",
              coordinates: [
                [
                  [69.35, 23.05],
                  [70.45, 23.05],
                  [70.45, 23.75],
                  [69.35, 23.75],
                  [69.35, 23.05],
                ],
              ],
            },
          },
        ],
      },
    },
  };

  const layers: maplibregl.LayerSpecification[] = [
    {
      id: "bg",
      type: "background",
      paint: { "background-color": bgColor },
    },
    {
      id: "basin-bg",
      type: "fill",
      source: "basin_frame",
      paint: { "fill-color": kachchhFill, "fill-opacity": 0.9 },
    },
    {
      id: "graticule-lines",
      type: "line",
      source: "graticule",
      paint: { "line-color": gridColor, "line-width": 1 },
    },
  ];

  if (runId) {
    sources.dem_terrain = {
      type: "raster-dem",
      tiles: [`/api/rasters/${runId}/terrain-rgb/{z}/{x}/{y}.png`],
      tileSize: 256,
      encoding: "mapbox",
      minzoom: 6,
      maxzoom: 13,
    };

    if (bounds && bounds.length === 4 && rasterLayer !== "none") {
      const [w, s, e, n] = bounds;
      sources.active_raster = {
        type: "image",
        url: `/api/rasters/${runId}/overlay/${rasterLayer}.png`,
        coordinates: [
          [w, n],
          [e, n],
          [e, s],
          [w, s],
        ],
      };
      layers.push({
        id: "active-raster-layer",
        type: "raster",
        source: "active_raster",
        paint: { "raster-opacity": 0.88, "raster-fade-duration": 200 },
      });
    }
  }

  return {
    version: 8,
    sources,
    layers,
  };
}
