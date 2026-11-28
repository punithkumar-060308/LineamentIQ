import React from "react";
import { motion } from "framer-motion";
import { AlertTriangle } from "lucide-react";
import { useAppStore } from "../store/useAppStore";

export const BlindSpotRadar: React.FC = () => {
  const { blindSpotRadarOn, blindSpots } = useAppStore();
  if (!blindSpotRadarOn) return null;

  return (
    <div className="pointer-events-none fixed inset-0 z-10 flex items-center justify-center overflow-hidden">
      {/* Concentric radar rings */}
      <div className="relative w-[520px] h-[520px] rounded-full border border-amber-400/25">
        <div className="absolute inset-12 rounded-full border border-amber-400/20" />
        <div className="absolute inset-28 rounded-full border border-amber-400/15" />

        {/* Rotating conic sweep */}
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ repeat: Infinity, duration: 4.5, ease: "linear" }}
          className="absolute inset-0 rounded-full"
          style={{
            background:
              "conic-gradient(from 0deg, rgba(245, 158, 11, 0.34) 0deg, rgba(245, 158, 11, 0.08) 42deg, transparent 78deg)",
          }}
        />
      </div>

      {/* Floating Blind-Spot Diagnostic HUD */}
      <div className="pointer-events-auto absolute bottom-24 left-1/2 -translate-x-1/2 glass-panel rounded-xl px-4 py-2 border-amber-500/40 flex items-center gap-3 text-xs">
        <AlertTriangle className="w-4 h-4 text-amber-400 animate-pulse shrink-0" />
        <span className="text-amber-200 font-medium">
          Blind-Spot Radar Active — {blindSpots.length} satellite insufficiency zone(s) detected:
        </span>
        <div className="flex flex-wrap gap-1.5">
          {Array.from(new Set(blindSpots.map((b) => b.reason_code))).map((rc) => (
            <span
              key={rc}
              className="rounded-md bg-amber-500/20 border border-amber-400/40 px-2 py-0.5 font-mono text-[10px] text-amber-200"
            >
              {rc.replace("_", " ")}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
};
