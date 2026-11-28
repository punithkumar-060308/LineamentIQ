import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { ChevronLeft, ChevronRight, Pause, Play, Sparkles, X } from "lucide-react";
import { useAppStore } from "../store/useAppStore";

interface DemoStep {
  title: string;
  caption: string;
  durationMs: number;
  enter: () => void;
}

export const GuidedDemoOverlay: React.FC = () => {
  const { guidedDemoActive, guidedDemoStep, setGuidedDemoStep, stopGuidedDemo } = useAppStore();
  const [paused, setPaused] = useState(false);

  const steps: DemoStep[] = [
    {
      title: "1 / 7 — Kachchh Study Area & Multi-Stream Fusion",
      caption:
        "LineamentIQ integrates DEM, Optical PCA, and cloud-penetrating Sentinel-1 SAR across Kachchh. Every detection stays labeled 'Candidate' until an ISR Senior Reviewer accepts it.",
      durationMs: 12000,
      enter: () => {
        const s = useAppStore.getState();
        s.setRasterLayer("hillshade");
        s.setBlindSpotRadarOn(false);
        s.setFaultLensOpen(false);
        s.setShow3D(false);
        s.setActiveTab("candidates");
        s.flyTo(69.85, 23.36, 9.0, 0, 0);
      },
    },
    {
      title: "2 / 7 — Evidence Constellation & Dual Scoring",
      caption:
        "Inspecting the Kachchh Mainland candidate: the Evidence Constellation shows 3/3 sensor agreement, offset streams, earthquakes, and side-by-side YAML Rule vs Random Forest ML scores.",
      durationMs: 13500,
      enter: () => {
        const s = useAppStore.getState();
        const top = s.candidates.find((c) => !c.anthropogenic_flag) ?? s.candidates[0];
        if (top) {
          s.setSelectedCandidateId(top.id);
          const mid = top.geometry.coordinates[Math.floor(top.geometry.coordinates.length / 2)];
          s.flyTo(mid[0], mid[1], 10.2, 35, 0);
        }
        s.setActiveTab("evidence");
      },
    },
    {
      title: "3 / 7 — Fault Lens (SAR Sees Through Concealment)",
      caption:
        "Fault Lens reveals Sentinel-1 SAR backscatter underneath Optical/Terrain—exposing concealed Banni structures and cloud-covered Wagad segments.",
      durationMs: 13000,
      enter: () => {
        const s = useAppStore.getState();
        s.setRasterLayer("optical_rgb");
        s.setFaultLensLayer("sar_vv");
        s.setFaultLensOpen(true);
        s.flyTo(69.78, 23.54, 10.1, 0, 0);
      },
    },
    {
      title: "4 / 7 — Blind-Spot Radar & Honest Uncertainty",
      caption:
        "Instead of pretending satellites see everything, Blind-Spot Radar highlights dense vegetation, flat salt pans, and cloud gaps where ISR cannot rely on optical/DEM alone.",
      durationMs: 13000,
      enter: () => {
        const s = useAppStore.getState();
        s.setFaultLensOpen(false);
        s.setRasterLayer("hillshade");
        s.setBlindSpotRadarOn(true);
        s.setActiveTab("validation");
        s.flyTo(69.85, 23.46, 9.3, 15, 0);
      },
    },
    {
      title: "5 / 7 — Site Shield & Seismic Time Machine",
      caption:
        "Dropping Site Shield at Khavda Substation radiates 1 / 5 / 10 km screening rings and an indicative exposure gauge, while the Time Machine animates 40 years of seismicity.",
      durationMs: 13000,
      enter: () => {
        const s = useAppStore.getState();
        s.setBlindSpotRadarOn(false);
        s.screenSiteAt(23.595, 69.74, "Khavda Renewable Energy Substation", "Energy Grid Hub");
        s.setTimelineYear(2001);
        s.setTimelinePlaying(true);
      },
    },
    {
      title: "6 / 7 — Next Best Look & 3D Terrain Fly-Through",
      caption:
        "Our active-learning engine ranks where ISR should send ERT/GPR or trenching teams next—maximizing Expected Information Gain near critical sites.",
      durationMs: 13000,
      enter: () => {
        const s = useAppStore.getState();
        s.setTimelinePlaying(false);
        s.setTimelineYear(2026);
        s.setActiveTab("next_look");
        s.triggerFlyAlong();
      },
    },
    {
      title: "7 / 7 — Tamper-Evident Ledger & Exports",
      caption:
        "Every detection and expert edit is SHA-256 hash-chained and ready for GeoJSON, Shapefile, CSV, or designed PDF export. Demo complete!",
      durationMs: 12500,
      enter: () => {
        const s = useAppStore.getState();
        s.setShow3D(false);
        s.setActiveTab("provenance");
        s.flyTo(69.90, 23.38, 9.0, 0, 0);
      },
    },
  ];

  useEffect(() => {
    if (!guidedDemoActive) return;
    steps[guidedDemoStep]?.enter();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [guidedDemoActive, guidedDemoStep]);

  useEffect(() => {
    if (!guidedDemoActive || paused) return;
    const dur = steps[guidedDemoStep]?.durationMs ?? 12000;
    const timer = window.setTimeout(() => {
      if (guidedDemoStep < steps.length - 1) {
        setGuidedDemoStep(guidedDemoStep + 1);
      } else {
        stopGuidedDemo();
      }
    }, dur);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [guidedDemoActive, guidedDemoStep, paused]);

  if (!guidedDemoActive) return null;
  const cur = steps[guidedDemoStep];
  const progressPct = Math.round(((guidedDemoStep + 1) / steps.length) * 100);

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="fixed bottom-20 left-1/2 -translate-x-1/2 z-40 w-[min(92vw,680px)] glass-panel rounded-2xl p-4 border-amber-400/50"
    >
      <div className="flex items-center justify-between gap-3 mb-2">
        <div className="flex items-center gap-2 text-xs font-semibold text-amber-300">
          <Sparkles className="w-4 h-4" />
          <span>90s Guided Demo — {cur.title}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            onClick={() => setGuidedDemoStep(Math.max(0, guidedDemoStep - 1))}
            disabled={guidedDemoStep === 0}
            className="rounded-lg bg-slate-800 p-1 text-slate-300 hover:text-white disabled:opacity-40"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>
          <button
            onClick={() => setPaused(!paused)}
            className="rounded-lg bg-amber-500/20 border border-amber-500/40 px-2 py-1 text-xs text-amber-200 flex items-center gap-1"
          >
            {paused ? <Play className="w-3.5 h-3.5" /> : <Pause className="w-3.5 h-3.5" />}
            {paused ? "Resume" : "Pause"}
          </button>
          <button
            onClick={() =>
              guidedDemoStep < steps.length - 1
                ? setGuidedDemoStep(guidedDemoStep + 1)
                : stopGuidedDemo()
            }
            className="rounded-lg bg-slate-800 p-1 text-slate-300 hover:text-white"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
          <button
            onClick={stopGuidedDemo}
            className="rounded-lg bg-slate-800 p-1 text-slate-400 hover:text-rose-300"
            title="Exit Guided Demo"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      <p className="text-xs text-slate-200 leading-relaxed">{cur.caption}</p>

      <div className="mt-3 h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
        <div
          className="h-full bg-gradient-to-r from-amber-400 to-teal-400 transition-all duration-500"
          style={{ width: `${progressPct}%` }}
        />
      </div>
    </motion.div>
  );
};
