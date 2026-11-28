import React, { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import { Move, X } from "lucide-react";
import { useAppStore } from "../store/useAppStore";
import type { RasterLayerKey } from "../types";
import { buildOfflineBaseStyle } from "../utils/geo";

interface FaultLensProps {
  mainMap: maplibregl.Map | null;
}

const LENS_LAYERS: { key: RasterLayerKey; label: string }[] = [
  { key: "sar_vv", label: "SAR VV" },
  { key: "hillshade", label: "Hillshade" },
  { key: "optical_rgb", label: "Optical RGB" },
  { key: "optical_pca", label: "Optical PCA" },
  { key: "deformation", label: "InSAR Proxy" },
];

export const FaultLens: React.FC<FaultLensProps> = ({ mainMap }) => {
  const {
    faultLensOpen,
    setFaultLensOpen,
    faultLensLayer,
    setFaultLensLayer,
    swipeCompareOpen,
    setSwipeCompareOpen,
    swipeLayerRight,
    setSwipeLayerRight,
    activeRun,
    darkMode,
  } = useAppStore();

  const lensMapRef = useRef<maplibregl.Map | null>(null);
  const lensContainerRef = useRef<HTMLDivElement | null>(null);
  const [lensPos, setLensPos] = useState<{ x: number; y: number }>({ x: 460, y: 340 });
  const [swipePct, setSwipePct] = useState<number>(52);
  const draggingLensRef = useRef(false);
  const draggingSwipeRef = useRef(false);

  const activeMode = faultLensOpen || swipeCompareOpen;
  const secondaryLayer = faultLensOpen ? faultLensLayer : swipeLayerRight;

  useEffect(() => {
    if (!activeMode || !lensContainerRef.current || !mainMap) return;
    const style = buildOfflineBaseStyle(
      activeRun?.id ?? null,
      activeRun?.raster_bounds ?? null,
      secondaryLayer,
      darkMode
    );
    const lensMap = new maplibregl.Map({
      container: lensContainerRef.current,
      style,
      center: mainMap.getCenter(),
      zoom: mainMap.getZoom(),
      pitch: mainMap.getPitch(),
      bearing: mainMap.getBearing(),
      interactive: false,
    });
    lensMapRef.current = lensMap;

    const sync = () => {
      if (!lensMapRef.current) return;
      lensMapRef.current.jumpTo({
        center: mainMap.getCenter(),
        zoom: mainMap.getZoom(),
        pitch: mainMap.getPitch(),
        bearing: mainMap.getBearing(),
      });
    };
    mainMap.on("move", sync);

    return () => {
      mainMap.off("move", sync);
      lensMap.remove();
      lensMapRef.current = null;
    };
  }, [activeMode, mainMap, activeRun?.id, activeRun?.raster_bounds, secondaryLayer, darkMode]);

  useEffect(() => {
    const onMove = (e: PointerEvent) => {
      if (draggingLensRef.current) {
        setLensPos({ x: e.clientX, y: e.clientY });
      } else if (draggingSwipeRef.current) {
        const pct = Math.max(8, Math.min(92, (e.clientX / window.innerWidth) * 100));
        setSwipePct(pct);
      }
    };
    const onUp = () => {
      draggingLensRef.current = false;
      draggingSwipeRef.current = false;
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    return () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
    };
  }, []);

  if (!activeMode) return null;

  const radius = 118;
  const clipStyle: React.CSSProperties = faultLensOpen
    ? { clipPath: `circle(${radius}px at ${lensPos.x}px ${lensPos.y}px)` }
    : { clipPath: `inset(0 0 0 ${swipePct}%)` };

  return (
    <>
      {/* Synchronized secondary MapLibre layer */}
      <div
        ref={lensContainerRef}
        style={clipStyle}
        className="pointer-events-none fixed inset-0 z-10"
      />

      {/* Circular Fault Lens Bezel + Controls */}
      {faultLensOpen && (
        <div
          style={{
            left: lensPos.x - radius,
            top: lensPos.y - radius,
            width: radius * 2,
            height: radius * 2,
          }}
          onPointerDown={() => {
            draggingLensRef.current = true;
          }}
          className="fixed z-20 rounded-full border-2 border-teal-400 shadow-[0_0_35px_rgba(20,184,166,0.45)] cursor-grab active:cursor-grabbing select-none"
        >
          <div className="absolute -top-9 left-1/2 -translate-x-1/2 glass-panel rounded-full px-3 py-1 flex items-center gap-2 text-[11px] whitespace-nowrap">
            <Move className="w-3 h-3 text-teal-400" />
            <span className="font-semibold text-teal-300">Fault Lens:</span>
            <select
              value={faultLensLayer}
              onClick={(e) => e.stopPropagation()}
              onPointerDown={(e) => e.stopPropagation()}
              onChange={(e) => setFaultLensLayer(e.target.value as RasterLayerKey)}
              className="bg-transparent text-slate-100 focus:outline-none cursor-pointer"
            >
              {LENS_LAYERS.map((l) => (
                <option key={l.key} value={l.key} className="bg-slate-900">
                  {l.label}
                </option>
              ))}
            </select>
            <button
              onClick={(e) => {
                e.stopPropagation();
                setFaultLensOpen(false);
              }}
              className="text-slate-400 hover:text-white"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* Full-Screen Swipe Compare Handle */}
      {swipeCompareOpen && (
        <div
          style={{ left: `${swipePct}%` }}
          onPointerDown={() => {
            draggingSwipeRef.current = true;
          }}
          className="fixed inset-y-0 z-20 w-0.5 bg-teal-400 cursor-ew-resize shadow-[0_0_14px_rgba(20,184,166,0.9)]"
        >
          <div className="absolute top-28 -translate-x-1/2 glass-panel rounded-full px-3 py-1 flex items-center gap-2 text-[11px] whitespace-nowrap">
            <span className="text-slate-300">Right:</span>
            <select
              value={swipeLayerRight}
              onPointerDown={(e) => e.stopPropagation()}
              onChange={(e) => setSwipeLayerRight(e.target.value as RasterLayerKey)}
              className="bg-transparent text-teal-300 font-semibold focus:outline-none"
            >
              {LENS_LAYERS.map((l) => (
                <option key={l.key} value={l.key} className="bg-slate-900">
                  {l.label}
                </option>
              ))}
            </select>
            <button
              onClick={() => setSwipeCompareOpen(false)}
              className="text-slate-400 hover:text-white"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}
    </>
  );
};
