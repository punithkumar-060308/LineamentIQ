import React from "react";
import { motion } from "framer-motion";
import { CheckCircle2, Loader2 } from "lucide-react";
import { useAppStore } from "../store/useAppStore";

const STAGE_SHORT = [
  "1.Grid",
  "2.Terrain",
  "3.Optical",
  "4.SAR",
  "5.Extract",
  "6.Fusion",
  "7.Anthro",
  "8.Seismicity",
  "9.Deform",
  "10.DualScore",
  "11.Bootstrap",
  "12.BlindSpot",
  "13.Activity",
  "14.Validate",
  "15.Sites",
  "16.NextLook",
];

export const PipelineStepper: React.FC = () => {
  const { pipelineProgress } = useAppStore();
  if (!pipelineProgress || pipelineProgress.type === "pipeline_complete") return null;

  const current = pipelineProgress.stage_index ?? 1;
  const pct = pipelineProgress.pct ?? Math.round((current / 16) * 100);

  return (
    <motion.div
      initial={{ opacity: 0, y: -12 }}
      animate={{ opacity: 1, y: 0 }}
      className="fixed top-20 left-1/2 -translate-x-1/2 z-40 w-[min(92vw,760px)] glass-panel rounded-2xl p-4 border-teal-400/40"
    >
      <div className="flex items-center justify-between text-xs mb-2">
        <div className="flex items-center gap-2 font-semibold text-teal-300">
          <Loader2 className="w-4 h-4 animate-spin" />
          <span>{pipelineProgress.stage_label || "Executing 16-stage deterministic pipeline"}</span>
        </div>
        <span className="font-mono text-slate-300">
          Stage {current}/16 ({pct}%)
        </span>
      </div>

      {/* Animated data-flow bar */}
      <div className="h-2 w-full rounded-full bg-slate-800 overflow-hidden mb-3">
        <motion.div
          className="h-full bg-gradient-to-r from-teal-400 via-sky-400 to-amber-400"
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.25 }}
        />
      </div>

      <div className="grid grid-cols-4 sm:grid-cols-8 gap-1.5">
        {STAGE_SHORT.map((lbl, idx) => {
          const sIdx = idx + 1;
          const done = sIdx < current;
          const active = sIdx === current;
          return (
            <div
              key={lbl}
              className={`flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[10px] font-mono border ${
                done
                  ? "bg-teal-500/20 border-teal-500/40 text-teal-200"
                  : active
                  ? "bg-sky-500/25 border-sky-400 text-white animate-pulse"
                  : "bg-slate-900/60 border-slate-800 text-slate-500"
              }`}
            >
              {done && <CheckCircle2 className="w-2.5 h-2.5 text-teal-400 shrink-0" />}
              <span className="truncate">{lbl}</span>
            </div>
          );
        })}
      </div>
      {pipelineProgress.detail && (
        <div className="mt-2 text-[11px] font-mono text-slate-400">{pipelineProgress.detail}</div>
      )}
    </motion.div>
  );
};
