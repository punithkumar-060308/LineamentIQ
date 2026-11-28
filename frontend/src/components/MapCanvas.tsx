import React, { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import { MapboxOverlay } from "@deck.gl/mapbox";
import { ScatterplotLayer } from "@deck.gl/layers";
import gsap from "gsap";
import { Box, Eye, Layers, Radar, Shield, SplitSquareVertical } from "lucide-react";
import { api } from "../api/client";
import { useAppStore } from "../store/useAppStore";
import { buildOfflineBaseStyle, circlePolygonGeoJson, lineBounds } from "../utils/geo";
import { FaultLens } from "./FaultLens";

export const MapCanvas: React.FC = () => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const overlayRef = useRef<MapboxOverlay | null>(null);
  const editMarkersRef = useRef<maplibregl.Marker[]>([]);
  const siteMarkersRef = useRef<maplibregl.Marker[]>([]);
  const [mapReady, setMapReady] = useState(false);
  const [pulsePhase, setPulsePhase] = useState(0);

  const {
    activeRun,
    darkMode,
    rasterLayer,
    candidates,
    blindSpots,
    sites,
    earthquakes,
    referenceFaults,
    anthropogenic,
    geophysicalLines,
    selectedCandidateId,
    setSelectedCandidateId,
    setActiveTab,
    editingCandidateId,
    splitMode,
    showReferenceFaults,
    showAnthropogenic,
    showBlindSpots,
    showEarthquakes,
    showGeophysical,
    show3D,
    setShow3D,
    flyAlongTrigger,
    disagreementMode,
    faultLensOpen,
    setFaultLensOpen,
    swipeCompareOpen,
    setSwipeCompareOpen,
    blindSpotRadarOn,
    setBlindSpotRadarOn,
    siteShieldPinMode,
    setSiteShieldPinMode,
    siteScreenResult,
    screenSiteAt,
    timelineYear,
    filteredCandidateIds,
    compareDiff,
    flyTarget,
    actorName,
    actorRole,
    loadRunDetails,
    showToast,
  } = useAppStore();

  // Initialize MapLibre + deck.gl MapboxOverlay once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const style = buildOfflineBaseStyle(
      activeRun?.id ?? null,
      activeRun?.raster_bounds ?? null,
      rasterLayer,
      darkMode
    );
    const map = new maplibregl.Map({
      container: containerRef.current,
      style,
      center: [69.90, 23.38],
      zoom: 8.9,
      pitch: 0,
      bearing: 0,
      maxPitch: 75,
    });
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "bottom-right");
    map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");

    const deckOverlay = new MapboxOverlay({ interleaved: false, layers: [] });
    map.addControl(deckOverlay as unknown as maplibregl.IControl);
    overlayRef.current = deckOverlay;

    map.on("load", () => setMapReady(true));
    mapRef.current = map;

    return () => {
      editMarkersRef.current.forEach((m) => m.remove());
      siteMarkersRef.current.forEach((m) => m.remove());
      map.remove();
      mapRef.current = null;
      overlayRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Update base raster / terrain style when run, rasterLayer, or theme changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const style = buildOfflineBaseStyle(
      activeRun?.id ?? null,
      activeRun?.raster_bounds ?? null,
      rasterLayer,
      darkMode
    );
    setMapReady(false);
    map.setStyle(style);
    map.once("styledata", () => setMapReady(true));
  }, [activeRun?.id, activeRun?.raster_bounds, rasterLayer, darkMode]);

  // 3D Terrain toggle
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    if (show3D && map.getSource("dem_terrain")) {
      map.setTerrain({ source: "dem_terrain", exaggeration: 3.0 });
      map.easeTo({ pitch: 58, bearing: -18, duration: 900 });
    } else {
      map.setTerrain(null);
      map.easeTo({ pitch: 0, bearing: 0, duration: 700 });
    }
  }, [show3D, mapReady]);

  // Camera fly-to handler
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !flyTarget) return;
    map.flyTo({
      center: [flyTarget.lon, flyTarget.lat],
      zoom: flyTarget.zoom ?? 10.5,
      pitch: flyTarget.pitch ?? (show3D ? 58 : 30),
      bearing: flyTarget.bearing ?? 0,
      duration: 1300,
    });
  }, [flyTarget, show3D]);

  // 3D Fly-along-selected-fault GSAP animation
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !flyAlongTrigger || !selectedCandidateId) return;
    const cand = candidates.find((c) => c.id === selectedCandidateId);
    if (!cand || cand.geometry.coordinates.length < 2) return;

    const coords = cand.geometry.coordinates;
    const state = { idx: 0 };
    const tl = gsap.timeline();
    for (let i = 0; i < coords.length - 1; i++) {
      const p0 = coords[i];
      const p1 = coords[i + 1];
      const bearing = (Math.atan2(p1[0] - p0[0], p1[1] - p0[1]) * 180) / Math.PI;
      tl.to(state, {
        idx: i + 1,
        duration: 1.8,
        ease: "power1.inOut",
        onStart: () => {
          map.easeTo({
            center: p1,
            zoom: 11.2,
            pitch: 62,
            bearing,
            duration: 1700,
          });
        },
      });
    }
    return () => {
      tl.kill();
    };
  }, [flyAlongTrigger, selectedCandidateId, candidates]);

  // Site Shield pin drop click handler
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.getCanvas().style.cursor = siteShieldPinMode ? "crosshair" : "";
    const onClick = (e: maplibregl.MapMouseEvent) => {
      if (!useAppStore.getState().siteShieldPinMode) return;
      screenSiteAt(e.lngLat.lat, e.lngLat.lng, "Custom Pin Location", "Proposed Critical Site");
    };
    map.on("click", onClick);
    return () => {
      map.off("click", onClick);
    };
  }, [siteShieldPinMode, screenSiteAt]);

  // Synchronize GeoJSON vector layers on MapLibre
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    const upsertGeoJson = (
      sourceId: string,
      data: GeoJSON.FeatureCollection
    ) => {
      const existing = map.getSource(sourceId) as maplibregl.GeoJSONSource | undefined;
      if (existing) {
        existing.setData(data);
      } else {
        map.addSource(sourceId, { type: "geojson", data });
      }
    };

    // 1. Blind spots
    const bsGeo: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: showBlindSpots
        ? blindSpots.map((b) => ({
            type: "Feature",
            properties: { id: b.id, reason: b.reason_code, severity: b.severity },
            geometry: b.geometry as unknown as GeoJSON.Geometry,
          }))
        : [],
    };
    upsertGeoJson("blind_spots", bsGeo);
    if (!map.getLayer("blind-spots-fill")) {
      map.addLayer({
        id: "blind-spots-fill",
        type: "fill",
        source: "blind_spots",
        paint: {
          "fill-color": "#f59e0b",
          "fill-opacity": blindSpotRadarOn ? 0.30 : 0.16,
        },
      });
      map.addLayer({
        id: "blind-spots-outline",
        type: "line",
        source: "blind_spots",
        paint: {
          "line-color": "#fbbf24",
          "line-width": 1.4,
          "line-dasharray": [3, 2],
        },
      });
    } else {
      map.setPaintProperty("blind-spots-fill", "fill-opacity", blindSpotRadarOn ? 0.30 : 0.16);
    }

    // 2. Reference faults (dashed ground truth)
    upsertGeoJson(
      "ref_faults",
      showReferenceFaults && referenceFaults
        ? (referenceFaults as unknown as GeoJSON.FeatureCollection)
        : { type: "FeatureCollection", features: [] }
    );
    if (!map.getLayer("ref-faults-line")) {
      map.addLayer({
        id: "ref-faults-line",
        type: "line",
        source: "ref_faults",
        paint: {
          "line-color": "#94a3b8",
          "line-width": 2,
          "line-dasharray": [5, 4],
          "line-opacity": 0.75,
        },
      });
    }

    // 3. Anthropogenic reference corridors
    upsertGeoJson(
      "anthro_lines",
      showAnthropogenic && anthropogenic
        ? (anthropogenic as unknown as GeoJSON.FeatureCollection)
        : { type: "FeatureCollection", features: [] }
    );
    if (!map.getLayer("anthro-line")) {
      map.addLayer({
        id: "anthro-line",
        type: "line",
        source: "anthro_lines",
        paint: {
          "line-color": "#64748b",
          "line-width": 1.6,
          "line-dasharray": [2, 3],
        },
      });
    }

    // 4. Geophysical lines
    upsertGeoJson(
      "geoph_lines",
      showGeophysical && geophysicalLines
        ? (geophysicalLines as unknown as GeoJSON.FeatureCollection)
        : { type: "FeatureCollection", features: [] }
    );
    if (!map.getLayer("geoph-line")) {
      map.addLayer({
        id: "geoph-line",
        type: "line",
        source: "geoph_lines",
        paint: {
          "line-color": "#38bdf8",
          "line-width": 2.2,
          "line-dasharray": [1, 2],
        },
      });
    }

    // 5. Run Compare removed lines
    const removedGeo: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: (compareDiff?.removedLines ?? []).map((c) => ({
        type: "Feature",
        properties: { code: c.code },
        geometry: c.geometry,
      })),
    };
    upsertGeoJson("compare_removed", removedGeo);
    if (!map.getLayer("compare-removed-line")) {
      map.addLayer({
        id: "compare-removed-line",
        type: "line",
        source: "compare_removed",
        paint: {
          "line-color": "#ef4444",
          "line-width": 3,
          "line-dasharray": [2, 2],
          "line-opacity": 0.85,
        },
      });
    }

    // 6. Site Shield rings (1, 5, 10 km)
    const ringFeatures: GeoJSON.Feature[] = [];
    if (siteScreenResult) {
      for (const rKm of [10, 5, 1]) {
        ringFeatures.push({
          type: "Feature",
          properties: { radius: rKm },
          geometry: {
            type: "Polygon",
            coordinates: [circlePolygonGeoJson(siteScreenResult.lon, siteScreenResult.lat, rKm)],
          },
        });
      }
    }
    upsertGeoJson("site_rings", { type: "FeatureCollection", features: ringFeatures });
    if (!map.getLayer("site-rings-fill")) {
      map.addLayer({
        id: "site-rings-fill",
        type: "fill",
        source: "site_rings",
        paint: {
          "fill-color": [
            "match",
            ["get", "radius"],
            1,
            "#ef4444",
            5,
            "#f59e0b",
            "#38bdf8",
          ],
          "fill-opacity": 0.10,
        },
      });
      map.addLayer({
        id: "site-rings-line",
        type: "line",
        source: "site_rings",
        paint: {
          "line-color": [
            "match",
            ["get", "radius"],
            1,
            "#ef4444",
            5,
            "#f59e0b",
            "#38bdf8",
          ],
          "line-width": 2,
        },
      });
    }

    // 7. Candidate Faults (multi-pass glow + line thickness proportional to confidence)
    const activePulseEqIds = new Set(
      earthquakes
        .filter((e) => e.properties.year >= timelineYear - 1 && e.properties.year <= timelineYear)
        .map((e) => e.properties.id)
    );
    const addedSet = new Set(compareDiff?.addedIds ?? []);
    const filterSet = filteredCandidateIds ? new Set(filteredCandidateIds) : null;

    const candGeo: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: candidates
        .filter((c) => !filterSet || filterSet.has(c.id))
        .map((c) => {
          const energized = c.earthquake_ids.some((id) => activePulseEqIds.has(id));
          return {
            type: "Feature",
            properties: {
              id: c.id,
              code: c.code,
              confidence: c.confidence,
              anthropogenic: c.anthropogenic_flag ? 1 : 0,
              status: c.review_status,
              disagreement: c.method_disagreement,
              selected: c.id === selectedCandidateId ? 1 : 0,
              energized: energized ? 1 : 0,
              added: addedSet.has(c.id) ? 1 : 0,
            },
            geometry: c.geometry,
          };
        }),
    };
    upsertGeoJson("candidates", candGeo);

    if (!map.getLayer("candidates-glow")) {
      map.addLayer({
        id: "candidates-glow",
        type: "line",
        source: "candidates",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": [
            "case",
            ["==", ["get", "selected"], 1],
            "#ffffff",
            ["==", ["get", "added"], 1],
            "#22c55e",
            ["==", ["get", "energized"], 1],
            "#f43f5e",
            disagreementMode ? ["case", [">=", ["get", "disagreement"], 0.14], "#a855f7", "#1e293b"] : "#14b8a6",
          ],
          "line-width": ["+", 5, ["*", 9, ["get", "confidence"]]],
          "line-opacity": [
            "case",
            ["==", ["get", "selected"], 1],
            0.48,
            disagreementMode ? ["case", [">=", ["get", "disagreement"], 0.14], 0.55, 0.1] : 0.25,
          ],
          "line-blur": 4,
        },
      });

      map.addLayer({
        id: "candidates-core",
        type: "line",
        source: "candidates",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": [
            "case",
            ["==", ["get", "anthropogenic"], 1],
            "#f59e0b",
            ["==", ["get", "status"], "rejected"],
            "#64748b",
            ["==", ["get", "status"], "accepted"],
            "#2dd4bf",
            disagreementMode ? ["case", [">=", ["get", "disagreement"], 0.14], "#c084fc", "#38bdf8"] : "#38bdf8",
          ],
          "line-width": [
            "case",
            ["==", ["get", "selected"], 1],
            4.8,
            ["+", 1.8, ["*", 3.2, ["get", "confidence"]]],
          ],
          "line-dasharray": ["case", ["==", ["get", "status"], "accepted"], ["literal", [1, 0]], ["literal", [3, 1.5]]],
        },
      });

      map.on("click", "candidates-core", (ev) => {
        if (useAppStore.getState().siteShieldPinMode) return;
        const feat = ev.features?.[0];
        const cid = feat?.properties?.id;
        if (cid) {
          setSelectedCandidateId(String(cid));
          setActiveTab("evidence");
        }
      });
      map.on("mouseenter", "candidates-core", () => {
        if (!useAppStore.getState().siteShieldPinMode) map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "candidates-core", () => {
        if (!useAppStore.getState().siteShieldPinMode) map.getCanvas().style.cursor = "";
      });
    } else {
      map.setPaintProperty("candidates-glow", "line-color", [
        "case",
        ["==", ["get", "selected"], 1],
        "#ffffff",
        ["==", ["get", "added"], 1],
        "#22c55e",
        ["==", ["get", "energized"], 1],
        "#f43f5e",
        disagreementMode ? ["case", [">=", ["get", "disagreement"], 0.14], "#a855f7", "#1e293b"] : "#14b8a6",
      ]);
      map.setPaintProperty(
        "candidates-core",
        "line-color",
        [
          "case",
          ["==", ["get", "anthropogenic"], 1],
          "#f59e0b",
          ["==", ["get", "status"], "rejected"],
          "#64748b",
          ["==", ["get", "status"], "accepted"],
          "#2dd4bf",
          disagreementMode ? ["case", [">=", ["get", "disagreement"], 0.14], "#c084fc", "#38bdf8"] : "#38bdf8",
        ]
      );
    }
  }, [
    mapReady,
    candidates,
    blindSpots,
    referenceFaults,
    anthropogenic,
    geophysicalLines,
    selectedCandidateId,
    showReferenceFaults,
    showAnthropogenic,
    showBlindSpots,
    showGeophysical,
    disagreementMode,
    blindSpotRadarOn,
    siteScreenResult,
    timelineYear,
    earthquakes,
    filteredCandidateIds,
    compareDiff,
    setSelectedCandidateId,
    setActiveTab,
  ]);

  // Interactive HTML markers for critical infrastructure sites
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    siteMarkersRef.current.forEach((m) => m.remove());
    siteMarkersRef.current = [];

    sites.forEach((s) => {
      const el = document.createElement("button");
      el.className =
        "group flex items-center gap-1 rounded-full bg-slate-950/90 border border-rose-400/70 px-2 py-0.5 text-[10px] font-mono text-rose-200 shadow-lg hover:scale-105 transition";
      el.innerHTML = `<span class="w-2 h-2 rounded-full bg-rose-500 inline-block"></span><span>${s.name.split(" ")[0]}</span>`;
      el.onclick = (ev) => {
        ev.stopPropagation();
        screenSiteAt(s.lat, s.lon, s.name, s.category);
      };
      const mk = new maplibregl.Marker({ element: el }).setLngLat([s.lon, s.lat]).addTo(map);
      siteMarkersRef.current.push(mk);
    });
  }, [sites, screenSiteAt]);

  // Interactive Vertex Editing & Split handles on map
  useEffect(() => {
    const map = mapRef.current;
    editMarkersRef.current.forEach((m) => m.remove());
    editMarkersRef.current = [];
    if (!map || (!editingCandidateId && !splitMode)) return;

    const targetId = editingCandidateId ?? selectedCandidateId;
    const cand = candidates.find((c) => c.id === targetId);
    if (!cand) return;

    const coords = [...cand.geometry.coordinates];
    coords.forEach((pt, idx) => {
      const el = document.createElement("div");
      el.className = splitMode
        ? "w-4 h-4 rounded-full bg-amber-400 border-2 border-white cursor-pointer shadow-lg"
        : "w-3.5 h-3.5 rounded-full bg-teal-400 border-2 border-slate-950 cursor-grab shadow-lg";
      el.title = splitMode ? `Click to split at vertex ${idx + 1}` : `Drag vertex ${idx + 1} (right-click to delete)`;

      if (splitMode && idx > 0 && idx < coords.length - 1) {
        el.onclick = async (ev) => {
          ev.stopPropagation();
          if (!activeRun) return;
          await api.reviewCandidate(cand.id, {
            action: "split",
            actor_name: actorName,
            actor_role: actorRole,
            split_vertex_index: idx,
            notes: `Split at vertex ${idx}`,
          });
          await loadRunDetails(activeRun.id);
          showToast(`Split ${cand.code} at vertex ${idx + 1}`, "success");
        };
      }

      const mk = new maplibregl.Marker({ element: el, draggable: Boolean(editingCandidateId) })
        .setLngLat(pt)
        .addTo(map);

      if (editingCandidateId) {
        mk.on("dragend", async () => {
          if (!activeRun) return;
          const pos = mk.getLngLat();
          const updated = [...coords];
          updated[idx] = [Number(pos.lng.toFixed(5)), Number(pos.lat.toFixed(5))];
          await api.reviewCandidate(cand.id, {
            action: "edit_geometry",
            actor_name: actorName,
            actor_role: actorRole,
            geometry: { type: "LineString", coordinates: updated },
            notes: `Moved vertex ${idx + 1}`,
          });
          await loadRunDetails(activeRun.id);
          showToast(`Updated ${cand.code} vertex & logged to ledger`, "success");
        });
      }
      editMarkersRef.current.push(mk);
    });
  }, [
    editingCandidateId,
    splitMode,
    selectedCandidateId,
    candidates,
    activeRun,
    actorName,
    actorRole,
    loadRunDetails,
    showToast,
  ]);

  // Smooth pulse animation timer for deck.gl Seismic Time Machine ripples
  useEffect(() => {
    if (!showEarthquakes) return;
    const id = window.setInterval(() => setPulsePhase((p) => (p + 0.08) % 1), 65);
    return () => window.clearInterval(id);
  }, [showEarthquakes]);

  // deck.gl animated earthquake ripples + Site Shield epicenter pulse
  useEffect(() => {
    const overlay = overlayRef.current;
    if (!overlay) return;

    const visibleEq = showEarthquakes
      ? earthquakes.filter((e) => e.properties.year <= timelineYear)
      : [];

    const layers: ScatterplotLayer[] = [
      new ScatterplotLayer({
        id: "seismic-ripples",
        data: visibleEq,
        pickable: true,
        opacity: 0.75,
        stroked: true,
        filled: true,
        radiusUnits: "meters",
        getPosition: (d: (typeof visibleEq)[number]) => d.geometry.coordinates,
        getRadius: (d: (typeof visibleEq)[number]) => {
          const isRecent = d.properties.year >= timelineYear - 1;
          const base = Math.pow(1.7, d.properties.magnitude) * 180;
          return isRecent ? base * (1.0 + 1.4 * pulsePhase) : base * 0.55;
        },
        getFillColor: (d: (typeof visibleEq)[number]) =>
          d.properties.year >= timelineYear - 1 ? [244, 63, 94, 150] : [56, 189, 248, 85],
        getLineColor: (d: (typeof visibleEq)[number]) =>
          d.properties.year >= timelineYear - 1 ? [251, 113, 133, 220] : [148, 163, 184, 120],
        lineWidthMinPixels: 1,
      }),
    ];

    if (siteScreenResult) {
      layers.push(
        new ScatterplotLayer({
          id: "site-shield-beacon",
          data: [siteScreenResult],
          radiusUnits: "meters",
          getPosition: (d: typeof siteScreenResult) => [d.lon, d.lat],
          getRadius: () => 900 + 2200 * pulsePhase,
          getFillColor: [239, 68, 68, 160],
          getLineColor: [255, 255, 255, 220],
          stroked: true,
          lineWidthMinPixels: 2,
        })
      );
    }

    overlay.setProps({ layers });
  }, [earthquakes, showEarthquakes, timelineYear, pulsePhase, siteScreenResult]);

  // Fit bounds when a selected candidate is double-clicked from list
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedCandidateId || !mapReady) return;
    const cand = candidates.find((c) => c.id === selectedCandidateId);
    if (cand && flyAlongTrigger === 0 && !flyTarget) {
      // Keep user viewport stable unless user clicks Fly-To; subtle fit only on initial boot
      void lineBounds(cand.geometry);
    }
  }, [selectedCandidateId, candidates, mapReady, flyAlongTrigger, flyTarget]);

  return (
    <div className="relative h-full w-full">
      <div ref={containerRef} className="h-full w-full" />

      {/* Fault Lens & Swipe Compare synchronized overlay */}
      <FaultLens mainMap={mapRef.current} />

      {/* Floating Map Quick-Tool Dock */}
      <div className="pointer-events-auto absolute top-24 left-3 z-20 flex flex-col gap-1.5">
        <button
          onClick={() => setShow3D(!show3D)}
          className={`glass-panel rounded-xl px-2.5 py-2 text-xs flex items-center gap-2 transition ${
            show3D ? "border-teal-400 text-teal-300 bg-teal-500/20" : "text-slate-200 hover:bg-slate-800/90"
          }`}
          title="Toggle 3D Exaggerated Terrain"
        >
          <Box className="w-4 h-4" />
          <span className="hidden sm:inline">3D Terrain</span>
        </button>

        <button
          onClick={() => setFaultLensOpen(!faultLensOpen)}
          className={`glass-panel rounded-xl px-2.5 py-2 text-xs flex items-center gap-2 transition ${
            faultLensOpen ? "border-sky-400 text-sky-300 bg-sky-500/20" : "text-slate-200 hover:bg-slate-800/90"
          }`}
          title="Fault Lens Magnifier (F)"
        >
          <Eye className="w-4 h-4" />
          <span className="hidden sm:inline">Fault Lens</span>
        </button>

        <button
          onClick={() => setSwipeCompareOpen(!swipeCompareOpen)}
          className={`glass-panel rounded-xl px-2.5 py-2 text-xs flex items-center gap-2 transition ${
            swipeCompareOpen ? "border-sky-400 text-sky-300 bg-sky-500/20" : "text-slate-200 hover:bg-slate-800/90"
          }`}
          title="Full-Screen Swipe Compare"
        >
          <SplitSquareVertical className="w-4 h-4" />
          <span className="hidden sm:inline">Swipe</span>
        </button>

        <button
          onClick={() => setBlindSpotRadarOn(!blindSpotRadarOn)}
          className={`glass-panel rounded-xl px-2.5 py-2 text-xs flex items-center gap-2 transition ${
            blindSpotRadarOn ? "border-amber-400 text-amber-300 bg-amber-500/20" : "text-slate-200 hover:bg-slate-800/90"
          }`}
          title="Blind-Spot Radar (B)"
        >
          <Radar className="w-4 h-4" />
          <span className="hidden sm:inline">Blind-Spot Radar</span>
        </button>

        <button
          onClick={() => setSiteShieldPinMode(!siteShieldPinMode)}
          className={`glass-panel rounded-xl px-2.5 py-2 text-xs flex items-center gap-2 transition ${
            siteShieldPinMode ? "border-rose-400 text-rose-300 bg-rose-500/25 animate-pulse" : "text-slate-200 hover:bg-slate-800/90"
          }`}
          title="Drop Site Shield Pin on Map"
        >
          <Shield className="w-4 h-4" />
          <span className="hidden sm:inline">{siteShieldPinMode ? "Click Map..." : "Site Shield Pin"}</span>
        </button>

        <button
          onClick={() => useAppStore.getState().setDisagreementMode(!disagreementMode)}
          className={`glass-panel rounded-xl px-2.5 py-2 text-xs flex items-center gap-2 transition ${
            disagreementMode ? "border-violet-400 text-violet-300 bg-violet-500/20" : "text-slate-200 hover:bg-slate-800/90"
          }`}
          title="Highlight Rule vs ML Disagreement"
        >
          <Layers className="w-4 h-4" />
          <span className="hidden sm:inline">Disagreement</span>
        </button>
      </div>
    </div>
  );
};
