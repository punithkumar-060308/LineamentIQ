import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Play, Compass, ShieldAlert, Activity, Layers, Radar } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useAppStore } from "../store/useAppStore";

function AnimatedCounter({ target, decimals = 0, suffix = "" }: { target: number; decimals?: number; suffix?: string }) {
  const [val, setVal] = useState(0);
  useEffect(() => {
    let raf = 0;
    const start = performance.now();
    const dur = 850;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / dur);
      const eased = 1 - Math.pow(1 - t, 3);
      setVal(target * eased);
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target]);
  return (
    <span className="font-mono font-bold">
      {val.toFixed(decimals)}
      {suffix}
    </span>
  );
}

export const LandingHero: React.FC = () => {
  const { t } = useTranslation();
  const { activeRun, activeDataset, setShowLanding, startGuidedDemo } = useAppStore();

  const candCount = activeRun?.summary?.candidate_count ?? 8;
  const bsArea = activeRun?.summary?.blind_spot_area_km2 ?? 1240;
  const valF1 = activeRun?.validation?.f1 ?? 0.84;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-abyss atlas-grid-bg overflow-y-auto p-6">
      {/* Animated SVG Fault Tracing Backdrop */}
      <svg
        viewBox="0 0 1200 700"
        className="pointer-events-none absolute inset-0 h-full w-full opacity-35"
        preserveAspectRatio="xMidYMid slice"
      >
        <defs>
          <radialGradient id="glow-teal" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#14b8a6" stopOpacity="0.45" />
            <stop offset="100%" stopColor="#14b8a6" stopOpacity="0" />
          </radialGradient>
        </defs>
        <circle cx="520" cy="360" r="220" fill="url(#glow-teal)" />
        <motion.path
          d="M 140 280 L 440 315 L 770 350 L 1060 390"
          fill="none"
          stroke="#14b8a6"
          strokeWidth="3"
          strokeLinecap="round"
          strokeDasharray="1000"
          initial={{ strokeDashoffset: 1000, opacity: 0.2 }}
          animate={{ strokeDashoffset: 0, opacity: 0.9 }}
          transition={{ duration: 2.1, ease: "easeInOut" }}
        />
        <motion.path
          d="M 210 470 L 530 480 L 880 495"
          fill="none"
          stroke="#38bdf8"
          strokeWidth="2.2"
          strokeDasharray="8 6"
          initial={{ opacity: 0 }}
          animate={{ opacity: 0.85 }}
          transition={{ duration: 1.8, delay: 0.3 }}
        />
        <motion.path
          d="M 410 175 L 690 192 L 960 212"
          fill="none"
          stroke="#f59e0b"
          strokeWidth="2"
          strokeDasharray="4 6"
          initial={{ opacity: 0 }}
          animate={{ opacity: 0.85 }}
          transition={{ duration: 1.6, delay: 0.55 }}
        />
      </svg>

      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="relative z-10 max-w-4xl w-full glass-panel rounded-3xl p-8 md:p-12 border-teal-500/30"
      >
        <div className="inline-flex items-center gap-2 rounded-full border border-teal-400/40 bg-teal-500/10 px-3.5 py-1 text-xs font-mono uppercase tracking-wider text-teal-300 mb-5">
          <Radar className="w-3.5 h-3.5 animate-pulse" />
          {t("hero.badge")}
        </div>

        <h1 className="font-display text-3xl sm:text-5xl font-bold tracking-tight text-white leading-tight">
          Lineament<span className="text-teal-400">IQ</span>
        </h1>
        <p className="mt-3 font-display text-xl sm:text-2xl text-slate-200">{t("hero.headline")}</p>
        <p className="mt-3 text-sm sm:text-base text-slate-300 max-w-2xl leading-relaxed">
          {t("hero.subhead")}
        </p>

        {/* Live Telemetry Strip */}
        <div className="mt-8 grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="rounded-2xl bg-slate-950/70 border border-slate-800 p-4">
            <div className="flex items-center gap-2 text-xs text-slate-400 uppercase tracking-wider">
              <Layers className="w-4 h-4 text-teal-400" />
              {t("hero.statCandidates")}
            </div>
            <div className="mt-1.5 text-2xl text-white">
              <AnimatedCounter target={candCount} />
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5">
              Optical + Terrain + SAR ({activeDataset?.region ?? "Kachchh, Gujarat"})
            </div>
          </div>

          <div className="rounded-2xl bg-slate-950/70 border border-slate-800 p-4">
            <div className="flex items-center gap-2 text-xs text-slate-400 uppercase tracking-wider">
              <ShieldAlert className="w-4 h-4 text-amber-400" />
              {t("hero.statBlindSpot")}
            </div>
            <div className="mt-1.5 text-2xl text-amber-300">
              <AnimatedCounter target={bsArea} decimals={0} suffix=" km²" />
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5">Vegetation, low relief &amp; cloud gaps flagged</div>
          </div>

          <div className="rounded-2xl bg-slate-950/70 border border-slate-800 p-4">
            <div className="flex items-center gap-2 text-xs text-slate-400 uppercase tracking-wider">
              <Activity className="w-4 h-4 text-sky-400" />
              {t("hero.statF1")}
            </div>
            <div className="mt-1.5 text-2xl text-sky-300">
              <AnimatedCounter target={valF1} decimals={2} />
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5">Seeded synthetic benchmark @ 1.5 km buffer</div>
          </div>
        </div>

        {/* Primary CTA */}
        <div className="mt-8 flex flex-wrap items-center gap-4">
          <button
            onClick={startGuidedDemo}
            className="inline-flex items-center gap-2.5 rounded-xl bg-teal-500 hover:bg-teal-400 text-slate-950 font-semibold px-6 py-3.5 text-sm shadow-lg shadow-teal-500/25 transition"
          >
            <Play className="w-4 h-4 fill-current" />
            {t("hero.launchDemo")}
          </button>

          <button
            onClick={() => setShowLanding(false)}
            className="inline-flex items-center gap-2.5 rounded-xl border border-slate-600 bg-slate-800/70 hover:bg-slate-700 text-white font-semibold px-6 py-3.5 text-sm transition"
          >
            <Compass className="w-4 h-4 text-teal-400" />
            {t("hero.startNew")}
          </button>
        </div>

        {/* Scientific Ethics & Uncertainty Banner */}
        <div className="mt-6 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200 flex items-start gap-2.5">
          <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
          <span>{t("disclaimerShort")}</span>
        </div>
      </motion.div>
    </div>
  );
};
